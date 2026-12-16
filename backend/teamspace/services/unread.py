from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from ..domain import errors
from ..domain.entities import Page, SearchHit, UnreadChannel
from ..domain.groups import user_group
from ..domain.ports import (
    ChannelRepository,
    Clock,
    EventPublisher,
    MessageRepository,
    ReadStateRepository,
    UnitOfWork,
)
from ..domain.rules.cursor import decode_cursor, encode_cursor
from ..domain.rules.text import highlights
from .permissions import PermissionService


@dataclass(slots=True)
class ReadPosition:
    channel_id: int
    last_read_message_id: int | None
    last_read_at: datetime
    unread_count: int


class ReadStateService:
    def __init__(self, read_states: ReadStateRepository, channels: ChannelRepository, messages: MessageRepository,
                 permissions: PermissionService, events: EventPublisher, uow: UnitOfWork, clock: Clock) -> None:
        self._read_states = read_states
        self._channels = channels
        self._messages = messages
        self._permissions = permissions
        self._events = events
        self._uow = uow
        self._clock = clock

    def unread(self, user_id: int, team_id: int) -> list[UnreadChannel]:
        self._permissions.membership(team_id, user_id)
        channel_ids = [channel.id for channel in self._channels.viewable(team_id, user_id)]
        for channel_id in channel_ids:
            if self._read_states.get(user_id, channel_id) is None:
                self._read_states.ensure([user_id], channel_id, self._messages.newest(channel_id), self._clock.now())
        return self._read_states.unread(user_id, channel_ids)

    def move(self, user_id: int, channel_id: int, message_id: int) -> ReadPosition:
        with self._uow.atomic():
            channel, _ = self._permissions.viewable_channel(channel_id, user_id)
            message = self._messages.get(message_id)
            if message is None or message.channel_id != channel.id:
                raise errors.MessageNotFound()
            state = self._read_states.lock(user_id, channel.id)
            if state is None:
                self._read_states.ensure([user_id], channel.id, None, self._clock.now())
                state = self._read_states.lock(user_id, channel.id)
            if state.last_read_message_id is None:
                moved = message.created_at > state.last_read_at
            else:
                moved = (message.created_at, message.id) > (state.last_read_at, state.last_read_message_id)
            if moved:
                state.last_read_message_id, state.last_read_at = message.id, message.created_at
                self._read_states.save(state, self._clock.now())
            count = self._read_states.unread(user_id, [channel.id])[0].unread_count
            position = ReadPosition(channel.id, state.last_read_message_id, state.last_read_at, count)
            if moved:
                self._events.event(user_group(user_id), "readstate.updated", {
                    "channelId": channel.id, "lastReadMessageId": position.last_read_message_id,
                    "lastReadAt": position.last_read_at, "unreadCount": count,
                })
            return position


class SearchService:
    def __init__(self, messages: MessageRepository, channels: ChannelRepository,
                 permissions: PermissionService) -> None:
        self._messages = messages
        self._channels = channels
        self._permissions = permissions

    def search(self, user_id: int, team_id: int, query: str, channel_id: int | None, cursor: str | None,
               limit: int) -> Page[SearchHit]:
        self._permissions.membership(team_id, user_id)
        channels = {channel.id: channel for channel in self._channels.viewable(team_id, user_id)}
        if channel_id is not None:
            if channel_id not in channels:
                raise errors.ChannelNotFound()
            channels = {channel_id: channels[channel_id]}
        after = decode_cursor(cursor, kinds=(datetime, int)) if cursor else None
        rows = self._messages.search(list(channels), query, after, limit + 1)
        items = rows[:limit]
        hits = [SearchHit(m, channels[m.channel_id], highlights(m.content, query)) for m in items]
        next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if len(rows) > limit else None
        return Page(hits, next_cursor)
