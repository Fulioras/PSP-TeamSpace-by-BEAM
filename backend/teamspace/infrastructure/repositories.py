from collections.abc import Iterable
from datetime import datetime

from django.db import transaction
from django.db.models import Case, Count, IntegerField, Q, Value, When
from django.db.models.functions import Lower

from ..domain.entities import (
    Channel,
    Invite,
    Member,
    Membership,
    Message,
    MessageView,
    StoredToken,
    Task,
    Team,
    TeamSummary,
    User,
    UserRef,
)
from ..domain.enums import (
    Availability,
    ChannelType,
    DateFormat,
    MessageType,
    Role,
    TaskStatus,
    TimeFormat,
)
from ..domain.ports import SortKey
from .persistence import models as m

ROLE_ORDER = Case(When(role="OWNER", then=Value(0)), When(role="ADMIN", then=Value(1)), default=Value(2),
                  output_field=IntegerField())


def _ref(user: m.User | None) -> UserRef | None:
    return UserRef(user.id, user.tag, user.display_name) if user else None


def _user(row: m.User) -> User:
    return User(
        id=row.id, email=row.email, tag=row.tag, display_name=row.display_name, password_hash=row.password_hash,
        created_at=row.created_at, email_verified_at=row.email_verified_at, last_seen_at=row.last_seen_at,
        availability=Availability(row.availability) if row.availability else None,
        date_format=DateFormat(row.date_format), time_format=TimeFormat(row.time_format), time_zone=row.time_zone,
    )


def _team(row: m.Team) -> Team:
    return Team(row.id, row.name, row.owner_id, row.created_at, row.updated_at)


def _membership(row: m.TeamMember) -> Membership:
    return Membership(row.team_id, row.user_id, Role(row.role), row.joined_at)


def _invite(row: m.Invite) -> Invite:
    return Invite(row.id, row.team_id, row.code, _ref(row.created_by), row.created_at, row.expires_at, row.revoked_at)


def _task(row: m.Task) -> Task:
    return Task(
        id=row.id, team_id=row.team_id, title=row.title, description=row.description, status=TaskStatus(row.status),
        created_by=_ref(row.created_by), created_at=row.created_at, updated_at=row.updated_at,
        assignee=_ref(row.assignee), due_date=row.due_date, review_comment=row.review_comment,
        completed_at=row.completed_at,
    )


def _channel(row: m.Channel) -> Channel:
    return Channel(row.id, row.team_id, row.name, ChannelType(row.type), row.is_default, row.created_at,
                   row.created_by_id)


def _message(row: m.Message) -> Message:
    return Message(
        id=row.id, channel_id=row.channel_id, type=MessageType(row.type), author=_ref(row.author),
        content=row.content, created_at=row.created_at, client_message_id=row.client_message_id,
        parent_id=row.parent_id, edit_count=row.edit_count, edited_at=row.edited_at, deleted_at=row.deleted_at,
        pinned_at=row.pinned_at, pinned_by=_ref(row.pinned_by),
    )


def _messages_qs():
    return m.Message.objects.select_related("author", "pinned_by")


class DjangoUnitOfWork:
    def atomic(self):
        return transaction.atomic()

    def after_commit(self, callback) -> None:
        transaction.on_commit(callback)


class DjangoUserRepository:
    def get(self, user_id: int) -> User | None:
        row = m.User.objects.filter(pk=user_id).first()
        return _user(row) if row else None

    def get_by_email(self, email: str) -> User | None:
        row = m.User.objects.annotate(lower_email=Lower("email")).filter(lower_email=email.lower()).first()
        return _user(row) if row else None

    def email_exists(self, email: str) -> bool:
        return m.User.objects.annotate(lower_email=Lower("email")).filter(lower_email=email.lower()).exists()

    def tag_exists(self, tag: str) -> bool:
        return m.User.objects.filter(tag=tag).exists()

    def add(self, user: User) -> User:
        row = m.User.objects.create(
            email=user.email, tag=user.tag, display_name=user.display_name, password_hash=user.password_hash,
            created_at=user.created_at,
        )
        user.id = row.id
        return user

    def save(self, user: User) -> None:
        m.User.objects.filter(pk=user.id).update(
            display_name=user.display_name, password_hash=user.password_hash,
            email_verified_at=user.email_verified_at, last_seen_at=user.last_seen_at,
            availability=user.availability, date_format=user.date_format, time_format=user.time_format,
            time_zone=user.time_zone,
        )

    def refs(self, user_ids: Iterable[int]) -> dict[int, UserRef]:
        return {row.id: _ref(row) for row in m.User.objects.filter(pk__in=list(user_ids))}


class DjangoAuthTokenRepository:
    def add_verification(self, user_id: int, token_hash: str, expires_at: datetime, created_at: datetime) -> None:
        m.EmailVerificationToken.objects.create(user_id=user_id, token_hash=token_hash, expires_at=expires_at,
                                                created_at=created_at)

    def find_verification(self, token_hash: str) -> StoredToken | None:
        row = m.EmailVerificationToken.objects.select_for_update().filter(token_hash=token_hash).first()
        return StoredToken(row.id, row.user_id, row.expires_at, row.used_at) if row else None

    def use_verification(self, token_id: int, moment: datetime) -> None:
        m.EmailVerificationToken.objects.filter(pk=token_id).update(used_at=moment)

    def invalidate_verifications(self, user_id: int, moment: datetime) -> None:
        m.EmailVerificationToken.objects.filter(user_id=user_id, used_at__isnull=True).update(used_at=moment)

    def add_refresh(self, user_id: int, token_hash: str, expires_at: datetime, created_at: datetime) -> None:
        m.RefreshToken.objects.create(user_id=user_id, token_hash=token_hash, expires_at=expires_at,
                                      created_at=created_at)

    def find_refresh(self, token_hash: str) -> StoredToken | None:
        row = m.RefreshToken.objects.select_for_update().filter(token_hash=token_hash).first()
        return StoredToken(row.id, row.user_id, row.expires_at, row.revoked_at) if row else None

    def revoke_refresh(self, token_id: int, moment: datetime) -> None:
        m.RefreshToken.objects.filter(pk=token_id).update(revoked_at=moment)

    def revoke_all_refresh(self, user_id: int, moment: datetime) -> None:
        m.RefreshToken.objects.filter(user_id=user_id, revoked_at__isnull=True).update(revoked_at=moment)


class DjangoTeamRepository:
    def add(self, team: Team) -> Team:
        row = m.Team.objects.create(name=team.name, owner_id=team.owner_id, created_at=team.created_at,
                                    updated_at=team.updated_at)
        team.id = row.id
        return team

    def get(self, team_id: int) -> Team | None:
        row = m.Team.objects.filter(pk=team_id).first()
        return _team(row) if row else None

    def lock(self, team_id: int) -> Team | None:
        row = m.Team.objects.select_for_update().filter(pk=team_id).first()
        return _team(row) if row else None

    def save(self, team: Team) -> None:
        m.Team.objects.filter(pk=team.id).update(name=team.name, owner_id=team.owner_id, updated_at=team.updated_at)

    def delete(self, team_id: int) -> None:
        m.Team.objects.filter(pk=team_id).delete()

    def _summaries(self, user_id: int, team_ids: list[int] | None = None) -> list[TeamSummary]:
        rows = m.TeamMember.objects.filter(user_id=user_id).select_related("team")
        if team_ids is not None:
            rows = rows.filter(team_id__in=team_ids)
        rows = list(rows.order_by(Lower("team__name"), "team_id"))
        ids = [row.team_id for row in rows]
        counts = dict(m.TeamMember.objects.filter(team_id__in=ids).values_list("team_id").annotate(n=Count("id")))
        generals = dict(m.Channel.objects.filter(team_id__in=ids, is_default=True).values_list("team_id", "id"))
        return [TeamSummary(_team(row.team), Role(row.role), counts[row.team_id], generals[row.team_id]) for row in rows]

    def summaries_for_user(self, user_id: int) -> list[TeamSummary]:
        return self._summaries(user_id)

    def summary(self, team_id: int, user_id: int) -> TeamSummary | None:
        return next(iter(self._summaries(user_id, [team_id])), None)

    def membership(self, team_id: int, user_id: int) -> Membership | None:
        row = m.TeamMember.objects.filter(team_id=team_id, user_id=user_id).first()
        return _membership(row) if row else None

    def members(self, team_id: int) -> list[Member]:
        rows = (m.TeamMember.objects.filter(team_id=team_id).select_related("user")
                .order_by(ROLE_ORDER, Lower("user__display_name"), "user_id"))
        return [
            Member(_ref(row.user), Role(row.role), row.joined_at,
                   Availability(row.user.availability) if row.user.availability else None)
            for row in rows
        ]

    def member_ids(self, team_id: int) -> list[int]:
        return list(m.TeamMember.objects.filter(team_id=team_id).values_list("user_id", flat=True))

    def team_ids_for_user(self, user_id: int) -> list[int]:
        return list(m.TeamMember.objects.filter(user_id=user_id).values_list("team_id", flat=True))

    def add_member(self, membership: Membership) -> None:
        m.TeamMember.objects.create(team_id=membership.team_id, user_id=membership.user_id, role=membership.role,
                                    joined_at=membership.joined_at)

    def set_role(self, team_id: int, user_id: int, role: Role) -> None:
        m.TeamMember.objects.filter(team_id=team_id, user_id=user_id).update(role=role)

    def remove_member(self, team_id: int, user_id: int) -> None:
        m.TeamMember.objects.filter(team_id=team_id, user_id=user_id).delete()

    def oldest_member_with_role(self, team_id: int, role: Role) -> Membership | None:
        row = m.TeamMember.objects.filter(team_id=team_id, role=role).order_by("joined_at", "id").first()
        return _membership(row) if row else None


class DjangoInviteRepository:
    def _qs(self):
        return m.Invite.objects.select_related("created_by")

    def add(self, invite: Invite) -> Invite:
        row = m.Invite.objects.create(team_id=invite.team_id, code=invite.code, created_by_id=invite.created_by.id,
                                      created_at=invite.created_at, expires_at=invite.expires_at)
        invite.id = row.id
        return invite

    def code_exists(self, code: str) -> bool:
        return m.Invite.objects.filter(code=code).exists()

    def get(self, team_id: int, invite_id: int) -> Invite | None:
        row = self._qs().filter(pk=invite_id, team_id=team_id).first()
        return _invite(row) if row else None

    def find_by_code(self, code: str) -> Invite | None:
        row = self._qs().filter(code=code).first()
        return _invite(row) if row else None

    def active(self, team_id: int, moment: datetime) -> list[Invite]:
        rows = self._qs().filter(team_id=team_id, revoked_at__isnull=True, expires_at__gt=moment)
        return [_invite(row) for row in rows.order_by("-created_at", "-id")]

    def revoke(self, invite_id: int, moment: datetime) -> None:
        m.Invite.objects.filter(pk=invite_id).update(revoked_at=moment)


class DjangoTaskRepository:
    def _qs(self):
        return m.Task.objects.select_related("created_by", "assignee")

    def add(self, task: Task) -> Task:
        row = m.Task.objects.create(
            team_id=task.team_id, title=task.title, description=task.description, status=task.status,
            created_by_id=task.created_by.id, assignee_id=task.assignee.id if task.assignee else None,
            due_date=task.due_date, created_at=task.created_at, updated_at=task.updated_at,
        )
        task.id = row.id
        return task

    def get(self, task_id: int) -> Task | None:
        row = self._qs().filter(pk=task_id).first()
        return _task(row) if row else None

    def get_for_update(self, task_id: int) -> Task | None:
        locked = m.Task.objects.select_for_update().filter(pk=task_id).exists()
        return self.get(task_id) if locked else None

    def save(self, task: Task) -> None:
        m.Task.objects.filter(pk=task.id).update(
            title=task.title, description=task.description, status=task.status,
            assignee_id=task.assignee.id if task.assignee else None, due_date=task.due_date,
            review_comment=task.review_comment, updated_at=task.updated_at, completed_at=task.completed_at,
        )

    def delete(self, task_id: int) -> None:
        m.Task.objects.filter(pk=task_id).delete()

    def page(self, team_id: int, status: TaskStatus | None, assignee_id: int | None, after: SortKey | None,
             limit: int) -> list[Task]:
        rows = self._qs().filter(team_id=team_id)
        if status:
            rows = rows.filter(status=status)
        if assignee_id is not None:
            rows = rows.filter(assignee_id=assignee_id)
        if after:
            rows = rows.filter(Q(updated_at__lt=after[0]) | Q(updated_at=after[0], id__lt=after[1]))
        return [_task(row) for row in rows.order_by("-updated_at", "-id")[:limit]]

    def unfinished_assigned_to(self, team_id: int, user_id: int) -> list[Task]:
        rows = self._qs().filter(team_id=team_id, assignee_id=user_id).exclude(status=TaskStatus.DONE)
        return [_task(row) for row in rows]


class DjangoChannelRepository:
    def add(self, channel: Channel) -> Channel:
        row = m.Channel.objects.create(team_id=channel.team_id, name=channel.name, type=channel.type,
                                       is_default=channel.is_default, created_at=channel.created_at,
                                       created_by_id=channel.created_by_id)
        channel.id = row.id
        return channel

    def get(self, channel_id: int) -> Channel | None:
        row = m.Channel.objects.filter(pk=channel_id).first()
        return _channel(row) if row else None

    def lock(self, channel_id: int) -> Channel | None:
        row = m.Channel.objects.select_for_update().filter(pk=channel_id).first()
        return _channel(row) if row else None

    def save(self, channel: Channel) -> None:
        m.Channel.objects.filter(pk=channel.id).update(name=channel.name)

    def delete(self, channel_id: int) -> None:
        m.Channel.objects.filter(pk=channel_id).delete()

    def general(self, team_id: int) -> Channel:
        return _channel(m.Channel.objects.get(team_id=team_id, is_default=True))

    def name_taken(self, team_id: int, name: str, exclude_id: int | None = None) -> bool:
        return m.Channel.objects.filter(team_id=team_id, name__iexact=name).exclude(pk=exclude_id).exists()

    def _viewable_q(self, user_id: int) -> Q:
        member_of = m.ChannelMember.objects.filter(user_id=user_id).values("channel_id")
        return Q(type=ChannelType.PUBLIC) | Q(pk__in=member_of)

    def viewable(self, team_id: int, user_id: int) -> list[Channel]:
        rows = m.Channel.objects.filter(self._viewable_q(user_id), team_id=team_id)
        return [_channel(row) for row in rows.order_by("-is_default", Lower("name"))]

    def private_not_member(self, team_id: int, user_id: int) -> list[Channel]:
        rows = m.Channel.objects.filter(team_id=team_id, type=ChannelType.PRIVATE).exclude(self._viewable_q(user_id))
        channels = [_channel(row) for row in rows]
        for channel in channels:
            channel.is_member = False
        return channels

    def viewable_ids_all_teams(self, user_id: int) -> list[int]:
        teams = m.TeamMember.objects.filter(user_id=user_id).values("team_id")
        return list(m.Channel.objects.filter(self._viewable_q(user_id), team_id__in=teams).values_list("id", flat=True))

    def public_ids(self, team_id: int) -> list[int]:
        return list(m.Channel.objects.filter(team_id=team_id, type=ChannelType.PUBLIC).values_list("id", flat=True))

    def all_ids(self, team_id: int) -> list[int]:
        return list(m.Channel.objects.filter(team_id=team_id).values_list("id", flat=True))

    def is_member(self, channel_id: int, user_id: int) -> bool:
        return m.ChannelMember.objects.filter(channel_id=channel_id, user_id=user_id).exists()

    def add_members(self, channel_id: int, user_ids: Iterable[int], moment: datetime) -> None:
        m.ChannelMember.objects.bulk_create(
            [m.ChannelMember(channel_id=channel_id, user_id=uid, created_at=moment) for uid in user_ids],
            ignore_conflicts=True,
        )

    def remove_member(self, channel_id: int, user_id: int) -> bool:
        return m.ChannelMember.objects.filter(channel_id=channel_id, user_id=user_id).delete()[0] > 0

    def member_refs(self, channel_id: int, after_id: int | None, limit: int) -> list[UserRef]:
        rows = m.User.objects.filter(pk__in=m.ChannelMember.objects.filter(channel_id=channel_id).values("user_id"))
        if after_id is not None:
            rows = rows.filter(pk__gt=after_id)
        return [_ref(row) for row in rows.order_by("id")[:limit]]

    def private_member_ids(self, channel_id: int) -> list[int]:
        return list(m.ChannelMember.objects.filter(channel_id=channel_id).values_list("user_id", flat=True))

    def remove_user_from_team_channels(self, team_id: int, user_id: int) -> list[int]:
        rows = m.ChannelMember.objects.filter(channel__team_id=team_id, user_id=user_id)
        ids = list(rows.values_list("channel_id", flat=True))
        rows.delete()
        return ids


class DjangoMessageRepository:
    def add(self, message: Message) -> Message:
        row = m.Message.objects.create(
            channel_id=message.channel_id, type=message.type, author_id=message.author.id if message.author else None,
            content=message.content, client_message_id=message.client_message_id, parent_id=message.parent_id,
            created_at=message.created_at,
        )
        message.id = row.id
        return message

    def get(self, message_id: int) -> Message | None:
        row = _messages_qs().filter(pk=message_id).first()
        return _message(row) if row else None

    def lock(self, message_id: int) -> Message | None:
        locked = m.Message.objects.select_for_update().filter(pk=message_id).exists()
        return self.get(message_id) if locked else None

    def find_by_client_id(self, author_id: int, client_message_id: str) -> Message | None:
        row = _messages_qs().filter(author_id=author_id, client_message_id=client_message_id).first()
        return _message(row) if row else None

    def save(self, message: Message) -> None:
        m.Message.objects.filter(pk=message.id).update(
            content=message.content, edit_count=message.edit_count, edited_at=message.edited_at,
            deleted_at=message.deleted_at, pinned_at=message.pinned_at,
            pinned_by_id=message.pinned_by.id if message.pinned_by else None,
        )

    def newest(self, channel_id: int) -> Message | None:
        row = _messages_qs().filter(channel_id=channel_id).order_by("-created_at", "-id").first()
        return _message(row) if row else None

    def before(self, channel_id: int, key: SortKey | None, limit: int) -> list[Message]:
        rows = _messages_qs().filter(channel_id=channel_id)
        if key:
            rows = rows.filter(Q(created_at__lt=key[0]) | Q(created_at=key[0], id__lt=key[1]))
        return [_message(row) for row in rows.order_by("-created_at", "-id")[:limit]]

    def after(self, channel_id: int, key: SortKey, limit: int) -> list[Message]:
        rows = _messages_qs().filter(Q(created_at__gt=key[0]) | Q(created_at=key[0], id__gt=key[1]),
                                     channel_id=channel_id)
        return [_message(row) for row in rows.order_by("created_at", "id")[:limit]]

    def views(self, messages: list[Message], viewer_id: int | None) -> list[MessageView]:
        return [MessageView(msg) for msg in messages]


class DjangoReadStateRepository:
    def ensure(self, user_ids: Iterable[int], channel_id: int, newest: Message | None, moment: datetime) -> None:
        m.ReadState.objects.bulk_create([
            m.ReadState(user_id=uid, channel_id=channel_id, last_read_message_id=newest.id if newest else None,
                        last_read_at=newest.created_at if newest else moment, updated_at=moment)
            for uid in user_ids
        ], ignore_conflicts=True)

    def delete(self, user_id: int, channel_ids: Iterable[int]) -> None:
        m.ReadState.objects.filter(user_id=user_id, channel_id__in=list(channel_ids)).delete()
