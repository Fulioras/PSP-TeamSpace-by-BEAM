from __future__ import annotations

from ..domain import errors
from ..domain.entities import Channel, Membership, Message
from ..domain.enums import ChannelType, Role
from ..domain.ports import ChannelRepository, MessageRepository, TeamRepository


class PermissionService:
    def __init__(self, teams: TeamRepository, channels: ChannelRepository, messages: MessageRepository) -> None:
        self._teams = teams
        self._channels = channels
        self._messages = messages

    def membership(self, team_id: int, user_id: int) -> Membership:
        membership = self._teams.membership(team_id, user_id)
        if membership is None:
            raise errors.TeamNotFound()
        return membership

    def manager(self, team_id: int, user_id: int) -> Membership:
        membership = self.membership(team_id, user_id)
        if not membership.role.is_manager:
            raise errors.Forbidden()
        return membership

    def owner(self, team_id: int, user_id: int) -> Membership:
        membership = self.membership(team_id, user_id)
        if membership.role is not Role.OWNER:
            raise errors.Forbidden()
        return membership

    def can_view(self, channel: Channel, user_id: int) -> bool:
        if channel.type is ChannelType.PRIVATE:
            return self._channels.is_member(channel.id, user_id)
        return self._teams.membership(channel.team_id, user_id) is not None

    def viewer_ids(self, channel: Channel) -> list[int]:
        if channel.type is ChannelType.PRIVATE:
            return self._channels.private_member_ids(channel.id)
        return self._teams.member_ids(channel.team_id)

    def viewable_channel(self, channel_id: int, user_id: int, *, lock: bool = False) -> tuple[Channel, Membership]:
        channel = self._channels.lock(channel_id) if lock else self._channels.get(channel_id)
        if channel is None:
            raise errors.ChannelNotFound()
        membership = self.membership(channel.team_id, user_id)
        if not self.can_view(channel, user_id):
            raise errors.ChannelNotFound()
        return channel, membership

    def manageable_channel(self, channel_id: int, user_id: int) -> tuple[Channel, Membership]:
        channel = self._channels.get(channel_id)
        if channel is None:
            raise errors.ChannelNotFound()
        membership = self.membership(channel.team_id, user_id)
        if membership.role.is_manager:
            return channel, membership
        if self.can_view(channel, user_id):
            raise errors.Forbidden()
        raise errors.ChannelNotFound()

    def viewable_message(self, message_id: int, user_id: int, *, lock: bool = False) -> tuple[Message, Channel, Membership]:
        message = self._messages.lock(message_id) if lock else self._messages.get(message_id)
        if message is None:
            raise errors.MessageNotFound()
        try:
            channel, membership = self.viewable_channel(message.channel_id, user_id)
        except (errors.ChannelNotFound, errors.TeamNotFound) as exc:
            raise errors.MessageNotFound() from exc
        return message, channel, membership
