from __future__ import annotations

from ..domain import errors
from ..domain.entities import Channel, Page, UserRef
from ..domain.enums import ChannelType
from ..domain.groups import team_group, user_group
from ..domain.ports import (
    ChannelRepository,
    Clock,
    EventPublisher,
    MessageRepository,
    ReadStateRepository,
    TeamRepository,
    UnitOfWork,
)
from ..domain.rules.cursor import decode_cursor, encode_cursor
from .permissions import PermissionService


def _sort_key(channel: Channel) -> tuple[bool, str]:
    return not channel.is_default, channel.name.casefold()


class ChannelService:
    def __init__(self, channels: ChannelRepository, teams: TeamRepository, messages: MessageRepository,
                 read_states: ReadStateRepository, permissions: PermissionService, events: EventPublisher,
                 uow: UnitOfWork, clock: Clock) -> None:
        self._channels = channels
        self._teams = teams
        self._messages = messages
        self._read_states = read_states
        self._permissions = permissions
        self._events = events
        self._uow = uow
        self._clock = clock

    def list(self, user_id: int, team_id: int, include_private: bool) -> list[Channel]:
        membership = self._permissions.membership(team_id, user_id)
        channels = self._channels.viewable(team_id, user_id)
        if include_private:
            if not membership.role.is_manager:
                raise errors.Forbidden()
            for channel in channels:
                channel.is_member = True
            channels += self._channels.private_not_member(team_id, user_id)
        return sorted(channels, key=_sort_key)

    def get(self, user_id: int, channel_id: int) -> Channel:
        return self._permissions.viewable_channel(channel_id, user_id)[0]

    def create(self, user_id: int, team_id: int, name: str, kind: ChannelType, member_ids: list[int]) -> Channel:
        now = self._clock.now()
        with self._uow.atomic():
            self._permissions.manager(team_id, user_id)
            if member_ids and kind is ChannelType.PUBLIC:
                raise errors.ValidationFailed("memberIds", "Only private channels have members.")
            team_members = set(self._teams.member_ids(team_id))
            if not set(member_ids) <= team_members:
                raise errors.ValidationFailed("memberIds", "Every member must belong to the team.")
            if self._channels.name_taken(team_id, name):
                raise errors.ChannelNameTaken()
            channel = self._channels.add(Channel(
                id=None, team_id=team_id, name=name, type=kind, is_default=False, created_at=now, created_by_id=user_id,
            ))
            if kind is ChannelType.PRIVATE:
                viewers = list(dict.fromkeys([user_id, *member_ids]))
                self._channels.add_members(channel.id, viewers, now)
            else:
                viewers = list(team_members)
            self._read_states.ensure(viewers, channel.id, None, now)
            for viewer in viewers:
                self._events.join(viewer, [channel.group])
            if kind is ChannelType.PUBLIC:
                self._events.event(team_group(team_id), "channel.created", {"channel": channel})
            else:
                for viewer in viewers:
                    self._events.event(user_group(viewer), "channel.created", {"channel": channel})
            return channel

    def rename(self, user_id: int, channel_id: int, name: str) -> Channel:
        with self._uow.atomic():
            channel, _ = self._permissions.manageable_channel(channel_id, user_id)
            if channel.is_default:
                raise errors.ChannelProtected()
            if self._channels.name_taken(channel.team_id, name, exclude_id=channel.id):
                raise errors.ChannelNameTaken()
            channel.name = name
            self._channels.save(channel)
            self._events.event(channel.group, "channel.updated", {"channel": channel})
            if channel.type is ChannelType.PUBLIC:
                self._events.event(team_group(channel.team_id), "channel.updated", {"channel": channel})
            return channel

    def delete(self, user_id: int, channel_id: int) -> None:
        with self._uow.atomic():
            channel, _ = self._permissions.manageable_channel(channel_id, user_id)
            if channel.is_default:
                raise errors.ChannelProtected()
            payload = {"channelId": channel.id, "teamId": channel.team_id}
            self._events.event(channel.group, "channel.deleted", payload)
            if channel.type is ChannelType.PRIVATE:
                # Managers see private channels they are not in (team settings), but other members must not learn of them.
                for member in self._teams.members(channel.team_id):
                    if member.role.is_manager:
                        self._events.event(user_group(member.user.id), "channel.deleted", payload)
            self._events.drop(channel.group)
            self._channels.delete(channel.id)

    def members(self, user_id: int, channel_id: int, cursor: str | None, limit: int) -> Page[UserRef]:
        channel = self._private_for_listing(user_id, channel_id)
        after = decode_cursor(cursor, kinds=(int,))[0] if cursor else None
        rows = self._channels.member_refs(channel.id, after, limit + 1)
        items = rows[:limit]
        return Page(items, encode_cursor(items[-1].id) if len(rows) > limit else None)

    def add_member(self, user_id: int, channel_id: int, target_id: int) -> UserRef:
        now = self._clock.now()
        with self._uow.atomic():
            channel = self._private_for_management(user_id, channel_id)
            if self._teams.membership(channel.team_id, target_id) is None:
                raise errors.MemberNotFound()
            if self._channels.is_member(channel.id, target_id):
                raise errors.AlreadyChannelMember()
            self._channels.add_members(channel.id, [target_id], now)
            self._read_states.ensure([target_id], channel.id, self._messages.newest(channel.id), now)
            self._events.join(target_id, [channel.group])
            self._events.event(user_group(target_id), "channel.joined", {"channel": channel})
            return self._channels.member_refs(channel.id, target_id - 1, 1)[0]

    def remove_member(self, user_id: int, channel_id: int, target_id: int) -> None:
        with self._uow.atomic():
            channel = self._private_for_management(user_id, channel_id)
            if not self._channels.remove_member(channel.id, target_id):
                raise errors.MemberNotFound()
            self._detach(channel, target_id)

    def leave(self, user_id: int, channel_id: int) -> None:
        with self._uow.atomic():
            channel, _ = self._permissions.viewable_channel(channel_id, user_id)
            if channel.type is not ChannelType.PRIVATE:
                raise errors.ChannelNotPrivate()
            self._channels.remove_member(channel.id, user_id)
            self._detach(channel, user_id)

    def _detach(self, channel: Channel, user_id: int) -> None:
        self._read_states.delete(user_id, [channel.id])
        self._events.leave(user_id, [channel.group])
        self._events.event(user_group(user_id), "channel.left", {"channelId": channel.id, "teamId": channel.team_id})

    def _private_for_management(self, user_id: int, channel_id: int) -> Channel:
        channel, _ = self._permissions.manageable_channel(channel_id, user_id)
        if channel.type is not ChannelType.PRIVATE:
            raise errors.ChannelNotPrivate()
        return channel

    def _private_for_listing(self, user_id: int, channel_id: int) -> Channel:
        channel = self._channels.get(channel_id)
        if channel is None:
            raise errors.ChannelNotFound()
        membership = self._permissions.membership(channel.team_id, user_id)
        if not (membership.role.is_manager or self._permissions.can_view(channel, user_id)):
            raise errors.ChannelNotFound()
        if channel.type is not ChannelType.PRIVATE:
            raise errors.ChannelNotPrivate()
        return channel
