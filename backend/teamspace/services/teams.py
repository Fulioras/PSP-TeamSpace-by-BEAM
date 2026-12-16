from __future__ import annotations

from datetime import timedelta

from ..domain import errors
from ..domain.entities import Channel, Invite, Member, Membership, Team, TeamSummary
from ..domain.enums import ChannelType, Role
from ..domain.groups import channel_group, team_group, user_group
from ..domain.ports import (
    ChannelRepository,
    Clock,
    EmailSender,
    EventPublisher,
    InviteRepository,
    PresenceTracker,
    RateLimiter,
    ReadStateRepository,
    TeamRepository,
    UnitOfWork,
    UserRepository,
)
from ..domain.rules.invites import generate_code, normalize_code
from .access import TeamAccessService
from .permissions import PermissionService
from .system_messages import SystemMessageService

GENERAL_CHANNEL = "general"
INVITE_TTL = timedelta(days=7)
INVITE_RETENTION = timedelta(days=7)
OWNER_INACTIVE_AFTER = timedelta(days=30)
FAILED_JOIN_LIMIT = (10, 600)


class TeamService:
    def __init__(self, teams: TeamRepository, channels: ChannelRepository, read_states: ReadStateRepository,
                 permissions: PermissionService, events: EventPublisher, uow: UnitOfWork, clock: Clock) -> None:
        self._teams = teams
        self._channels = channels
        self._read_states = read_states
        self._permissions = permissions
        self._events = events
        self._uow = uow
        self._clock = clock

    def create(self, user_id: int, name: str) -> TeamSummary:
        now = self._clock.now()
        with self._uow.atomic():
            team = self._teams.add(Team(id=None, name=name, owner_id=user_id, created_at=now, updated_at=now))
            self._teams.add_member(Membership(team.id, user_id, Role.OWNER, now))
            general = self._channels.add(Channel(
                id=None, team_id=team.id, name=GENERAL_CHANNEL, type=ChannelType.PUBLIC, is_default=True,
                created_at=now, created_by_id=user_id,
            ))
            self._read_states.ensure([user_id], general.id, None, now)
            self._events.join(user_id, [team_group(team.id), channel_group(general.id)])
        return TeamSummary(team, Role.OWNER, 1, general.id)

    def list(self, user_id: int) -> list[TeamSummary]:
        return self._teams.summaries_for_user(user_id)

    def get(self, user_id: int, team_id: int) -> TeamSummary:
        summary = self._teams.summary(team_id, user_id)
        if summary is None:
            raise errors.TeamNotFound()
        return summary

    def rename(self, user_id: int, team_id: int, name: str) -> TeamSummary:
        with self._uow.atomic():
            self._permissions.manager(team_id, user_id)
            team = self._teams.lock(team_id)
            team.name, team.updated_at = name, self._clock.now()
            self._teams.save(team)
            self._events.event(team_group(team_id), "team.updated", {"teamId": team_id, "name": name})
        return self.get(user_id, team_id)

    def delete(self, user_id: int, team_id: int) -> None:
        with self._uow.atomic():
            self._permissions.owner(team_id, user_id)
            channel_ids = self._channels.all_ids(team_id)
            self._events.event(team_group(team_id), "team.deleted", {"teamId": team_id})
            for group in [team_group(team_id), *map(channel_group, channel_ids)]:
                self._events.drop(group)
            self._teams.delete(team_id)


class MemberService:
    def __init__(self, teams: TeamRepository, users: UserRepository, access: TeamAccessService,
                 permissions: PermissionService, system: SystemMessageService, events: EventPublisher,
                 email: EmailSender, uow: UnitOfWork, clock: Clock) -> None:
        self._teams = teams
        self._users = users
        self._access = access
        self._permissions = permissions
        self._system = system
        self._events = events
        self._email = email
        self._uow = uow
        self._clock = clock

    def list(self, user_id: int, team_id: int) -> list[Member]:
        self._permissions.membership(team_id, user_id)
        return self._teams.members(team_id)

    def change_role(self, actor_id: int, team_id: int, user_id: int, role: Role) -> Member:
        with self._uow.atomic():
            self._teams.lock(team_id)
            self._permissions.owner(team_id, actor_id)
            target = self._target(team_id, user_id)
            if target.role is Role.OWNER:
                raise errors.OwnerCannotLeave()
            if target.role is not role:
                self._teams.set_role(team_id, user_id, role)
                tag = self._users.get(user_id).tag
                verb = "promoted to Admin" if role is Role.ADMIN else "demoted to Member"
                self._system.post(team_id, f"@{tag} was {verb}")
                self._role_changed(team_id, user_id, role, target.role, actor_id)
            return self._member(team_id, user_id)

    def remove(self, actor_id: int, team_id: int, user_id: int) -> None:
        with self._uow.atomic():
            team = self._teams.lock(team_id)
            self._permissions.owner(team_id, actor_id)
            if user_id == actor_id:
                raise errors.OwnerCannotLeave()
            self._target(team_id, user_id)
            released = self._access.revoke(team_id, user_id, actor_id)
            self._events.event(user_group(user_id), "member.removed", {"teamId": team_id, "teamName": team.name})
            self._events.event(team_group(team_id), "member.removed",
                               {"teamId": team_id, "userId": user_id, "removedBy": actor_id})
            self._system.post(team_id, f"@{self._users.get(user_id).tag} was removed from the team")
            self._access.announce_released(team_id, released, actor_id, self._users.get(actor_id).tag)

    def leave(self, user_id: int, team_id: int) -> None:
        with self._uow.atomic():
            self._teams.lock(team_id)
            if self._permissions.membership(team_id, user_id).role is Role.OWNER:
                raise errors.OwnerCannotLeave()
            released = self._access.revoke(team_id, user_id, user_id)
            self._events.event(team_group(team_id), "member.left",
                               {"teamId": team_id, "userId": user_id, "removedBy": None})
            tag = self._users.get(user_id).tag
            self._system.post(team_id, f"@{tag} left the team")
            self._access.announce_released(team_id, released, user_id, tag)

    def transfer(self, actor_id: int, team_id: int, user_id: int) -> Team:
        with self._uow.atomic():
            team = self._teams.lock(team_id)
            self._permissions.owner(team_id, actor_id)
            if self._target(team_id, user_id).role is not Role.ADMIN:
                raise errors.TargetNotAdmin()
            return self._swap_owner(team, user_id, actor_id)

    def claim(self, user_id: int, team_id: int) -> Team:
        with self._uow.atomic():
            team = self._teams.lock(team_id)
            membership = self._permissions.membership(team_id, user_id)
            candidate = (self._teams.oldest_member_with_role(team_id, Role.ADMIN)
                         or self._teams.oldest_member_with_role(team_id, Role.MEMBER))
            if membership.role is Role.OWNER or candidate is None or candidate.user_id != user_id:
                raise errors.Forbidden()
            owner = self._users.get(team.owner_id)
            if owner.last_seen_at and owner.last_seen_at > self._clock.now() - OWNER_INACTIVE_AFTER:
                raise errors.OwnerActive()
            result = self._swap_owner(team, user_id, user_id)
            body = f"Hi {owner.display_name},\n\nYou were inactive for 30 days, so ownership of {team.name} moved to another member.\n"
            self._uow.after_commit(lambda: self._email.send(owner.email, f"Ownership of {team.name} changed", body))
            return result

    def _swap_owner(self, team: Team, new_owner_id: int, changed_by: int) -> Team:
        old_owner_id = team.owner_id
        previous_role = self._teams.membership(team.id, new_owner_id).role
        self._teams.set_role(team.id, old_owner_id, Role.ADMIN)
        self._teams.set_role(team.id, new_owner_id, Role.OWNER)
        team.owner_id, team.updated_at = new_owner_id, self._clock.now()
        self._teams.save(team)
        self._system.post(team.id, f"@{self._users.get(new_owner_id).tag} is now the Owner of the team")
        self._role_changed(team.id, old_owner_id, Role.ADMIN, Role.OWNER, changed_by)
        self._role_changed(team.id, new_owner_id, Role.OWNER, previous_role, changed_by)
        return team

    def _role_changed(self, team_id: int, user_id: int, role: Role, previous: Role, changed_by: int) -> None:
        self._events.event(team_group(team_id), "member.role_changed", {
            "teamId": team_id, "userId": user_id, "role": role, "previousRole": previous, "changedBy": changed_by,
        })

    def _target(self, team_id: int, user_id: int) -> Membership:
        target = self._teams.membership(team_id, user_id)
        if target is None:
            raise errors.MemberNotFound()
        return target

    def _member(self, team_id: int, user_id: int) -> Member:
        return next(member for member in self._teams.members(team_id) if member.user.id == user_id)


class InviteService:
    def __init__(self, teams: TeamRepository, invites: InviteRepository, users: UserRepository,
                 channels: ChannelRepository, access: TeamAccessService, permissions: PermissionService,
                 system: SystemMessageService, presence: PresenceTracker, events: EventPublisher,
                 limiter: RateLimiter, uow: UnitOfWork, clock: Clock) -> None:
        self._teams = teams
        self._invites = invites
        self._users = users
        self._channels = channels
        self._access = access
        self._permissions = permissions
        self._system = system
        self._presence = presence
        self._events = events
        self._limiter = limiter
        self._uow = uow
        self._clock = clock

    def list(self, user_id: int, team_id: int) -> list[Invite]:
        self._permissions.manager(team_id, user_id)
        return self._invites.active(team_id, self._clock.now())

    def create(self, user_id: int, team_id: int) -> Invite:
        self._permissions.manager(team_id, user_id)
        now = self._clock.now()
        code = generate_code()
        while self._invites.code_exists(code):
            code = generate_code()
        creator = self._users.get(user_id).ref
        return self._invites.add(Invite(
            id=None, team_id=team_id, code=code, created_by=creator, created_at=now, expires_at=now + INVITE_TTL,
        ))

    def revoke(self, user_id: int, team_id: int, invite_id: int) -> None:
        self._permissions.manager(team_id, user_id)
        invite = self._invites.get(team_id, invite_id)
        if invite is None:
            raise errors.InviteNotFound()
        if invite.revoked_at is None:
            self._invites.revoke(invite_id, self._clock.now())

    def join(self, user_id: int, raw_code: str) -> TeamSummary:
        key = f"join:{user_id}"
        if (retry := self._limiter.retry_after(key, *FAILED_JOIN_LIMIT)) is not None:
            raise errors.TooManyRequests(retry_after=retry)
        now = self._clock.now()
        with self._uow.atomic():
            invite = self._invites.find_by_code(normalize_code(raw_code))
            if invite is None or invite.revoked_at is not None:
                self._limiter.hit(key, FAILED_JOIN_LIMIT[1])
                raise errors.InviteNotFound()
            if invite.expires_at <= now:
                self._limiter.hit(key, FAILED_JOIN_LIMIT[1])
                raise errors.InviteExpired()
            self._teams.lock(invite.team_id)
            if self._teams.membership(invite.team_id, user_id) is not None:
                raise errors.AlreadyMember(extra={"teamId": invite.team_id})
            self._teams.add_member(Membership(invite.team_id, user_id, Role.MEMBER, now))
            self._access.grant(invite.team_id, user_id)
            user = self._users.get(user_id)
            self._system.post(invite.team_id, f"@{user.tag} joined the team")
            status = "ONLINE" if self._presence.online_ids([user_id]) else "OFFLINE"
            self._events.event(team_group(invite.team_id), "member.joined", {
                "teamId": invite.team_id,
                "member": {"id": user.id, "tag": user.tag, "displayName": user.display_name, "role": Role.MEMBER,
                           "status": status, "joinedAt": now},
            })
            return self._teams.summary(invite.team_id, user_id)

    def delete_stale(self) -> int:
        return self._invites.delete_stale(self._clock.now() - INVITE_RETENTION)
