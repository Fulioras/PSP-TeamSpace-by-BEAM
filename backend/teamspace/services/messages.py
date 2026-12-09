from __future__ import annotations

from datetime import datetime

from ..domain import errors
from ..domain.entities import Message, MessageView, Page
from ..domain.enums import MessageType
from ..domain.ports import (
    Clock,
    EventPublisher,
    MessageRepository,
    RateLimiter,
    SortKey,
    UnitOfWork,
    UserRepository,
)
from ..domain.rules.cursor import decode_cursor, encode_cursor
from .permissions import PermissionService

MAX_EDITS = 5
MAX_LENGTH = 4000
SEND_LIMIT = (10, 10)
OLDER, NEWER = "b", "a"


def sort_key(message: Message) -> SortKey:
    return message.created_at, message.id


def clean_content(content: str) -> str:
    text = content.strip()
    if not 1 <= len(text) <= MAX_LENGTH:
        raise errors.ValidationFailed("content", f"Must be 1-{MAX_LENGTH} characters.")
    return text


class MessageService:
    def __init__(self, messages: MessageRepository, permissions: PermissionService, users: UserRepository,
                 events: EventPublisher, limiter: RateLimiter, uow: UnitOfWork, clock: Clock) -> None:
        self._messages = messages
        self._permissions = permissions
        self._users = users
        self._events = events
        self._limiter = limiter
        self._uow = uow
        self._clock = clock

    def history(self, user_id: int, channel_id: int, around: int | None, cursor: str | None,
                limit: int) -> Page[MessageView]:
        channel, _ = self._permissions.viewable_channel(channel_id, user_id)
        if around is not None and cursor:
            raise errors.ValidationFailed("around", "Cannot be combined with cursor.")
        if around is not None:
            page = self._around(channel.id, around, limit)
        elif cursor:
            page = self._from_cursor(channel.id, cursor, limit)
        else:
            older = self._messages.before(channel.id, None, limit + 1)
            items = older[:limit][::-1]
            page = Page(items, None, self._cursor(OLDER, items[0]) if len(older) > limit else None)
        return Page(self._messages.views(page.items, user_id), page.next_cursor, page.prev_cursor)

    def get(self, user_id: int, message_id: int) -> MessageView:
        message, _, _ = self._permissions.viewable_message(message_id, user_id)
        return self._messages.views([message], user_id)[0]

    def send(self, user_id: int, channel_id: int, content: str, client_message_id: str) -> tuple[MessageView, bool]:
        channel, _ = self._permissions.viewable_channel(channel_id, user_id)
        existing = self._messages.find_by_client_id(user_id, client_message_id)
        if existing is not None:
            return self._messages.views([existing], user_id)[0], False
        text = clean_content(content)
        key = f"send:{user_id}"
        if (retry := self._limiter.retry_after(key, *SEND_LIMIT)) is not None:
            raise errors.TooManyRequests(retry_after=retry)
        self._limiter.hit(key, SEND_LIMIT[1])
        with self._uow.atomic():
            message = self._messages.add(Message(
                id=None, channel_id=channel.id, type=MessageType.USER, author=self._users.get(user_id).ref,
                content=text, created_at=self._clock.now(), client_message_id=client_message_id,
            ))
            self._events.event(channel.group, "message.created", {
                "channelId": channel.id, "message": self._messages.views([message], None)[0],
                "clientMessageId": client_message_id,
            })
        return self._messages.views([message], user_id)[0], True

    def edit(self, user_id: int, message_id: int, content: str) -> MessageView:
        with self._uow.atomic():
            message, channel, membership = self._permissions.viewable_message(message_id, user_id, lock=True)
            if message.type is MessageType.SYSTEM or message.author.id != user_id:
                raise errors.Forbidden()
            if message.is_deleted:
                raise errors.MessageDeleted()
            text = clean_content(content)
            if text == message.content:
                return self._messages.views([message], user_id)[0]
            if message.edit_count >= MAX_EDITS:
                raise errors.EditLimitReached()
            message.content, message.edit_count, message.edited_at = text, message.edit_count + 1, self._clock.now()
            self._messages.save(message)
            self._events.event(channel.group, "message.updated", {
                "channelId": channel.id, "message": self._messages.views([message], None)[0],
            })
            return self._messages.views([message], user_id)[0]

    def delete(self, user_id: int, message_id: int) -> MessageView:
        with self._uow.atomic():
            message, channel, membership = self._permissions.viewable_message(message_id, user_id, lock=True)
            if message.type is MessageType.SYSTEM:
                raise errors.Forbidden()
            if message.author.id != user_id and not membership.role.is_manager:
                raise errors.Forbidden()
            if message.is_deleted:
                return self._messages.views([message], user_id)[0]
            message.content, message.edited_at, message.deleted_at = None, None, self._clock.now()
            self._messages.save(message)
            self._events.event(channel.group, "message.deleted", {
                "channelId": channel.id, "message": self._messages.views([message], None)[0],
            })
            return self._messages.views([message], user_id)[0]

    def _around(self, channel_id: int, target_id: int, limit: int) -> Page[Message]:
        target = self._messages.get(target_id)
        if target is None or target.channel_id != channel_id:
            raise errors.MessageNotFound()
        older = self._messages.before(channel_id, sort_key(target), limit)
        newer = self._messages.after(channel_id, sort_key(target), limit)
        want_older = (limit - 1) // 2
        want_newer = limit - 1 - want_older
        want_newer += max(0, want_older - len(older))
        want_older += max(0, want_newer - len(newer))
        take_older, take_newer = older[:want_older][::-1], newer[:want_newer]
        items = [*take_older, target, *take_newer]
        return Page(
            items,
            self._cursor(NEWER, items[-1]) if len(newer) > len(take_newer) else None,
            self._cursor(OLDER, items[0]) if len(older) > len(take_older) else None,
        )

    def _from_cursor(self, channel_id: int, cursor: str, limit: int) -> Page[Message]:
        direction, created_at, message_id = decode_cursor(cursor, kinds=(str, datetime, int))
        key = (created_at, message_id)
        if direction == OLDER:
            rows = self._messages.before(channel_id, key, limit + 1)
            items = rows[:limit][::-1]
            return Page(items, self._cursor(NEWER, items[-1]) if items else None,
                        self._cursor(OLDER, items[0]) if len(rows) > limit else None)
        if direction == NEWER:
            rows = self._messages.after(channel_id, key, limit + 1)
            items = rows[:limit]
            return Page(items, self._cursor(NEWER, items[-1]) if len(rows) > limit else None,
                        self._cursor(OLDER, items[0]) if items else None)
        raise errors.InvalidCursor()

    @staticmethod
    def _cursor(direction: str, message: Message) -> str:
        return encode_cursor(direction, message.created_at, message.id)
