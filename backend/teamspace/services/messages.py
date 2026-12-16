from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from ..domain import errors
from ..domain.entities import Channel, Membership, Message, MessageView, NewNotification, Page, Pin, PinnedSummary
from ..domain.enums import MentionType, MessageType, NotificationType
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
from ..domain.rules.mentions import parse_mentions
from ..domain.rules.text import preview
from .notifications import NotificationService
from .permissions import PermissionService

MAX_EDITS = 5
MAX_LENGTH = 4000
SEND_LIMIT = (10, 10)
OLDER, NEWER = "b", "a"


def sort_key(message: Message) -> SortKey:
    return message.created_at, message.id


def pinned_summary(message: Message) -> PinnedSummary:
    return PinnedSummary(message.id, message.author, preview(message.content) or "", message.created_at)


def clean_content(content: str) -> str:
    text = content.strip()
    if not 1 <= len(text) <= MAX_LENGTH:
        raise errors.ValidationFailed("content", f"Must be 1-{MAX_LENGTH} characters.")
    return text


@dataclass(slots=True)
class MentionResult:
    user_ids: set[int] = field(default_factory=set)
    channel: bool = False


class MentionService:
    def __init__(self, messages: MessageRepository, users: UserRepository, permissions: PermissionService,
                 clock: Clock) -> None:
        self._messages = messages
        self._users = users
        self._permissions = permissions
        self._clock = clock

    def apply(self, message: Message, channel: Channel, membership: Membership, viewers: set[int]) -> MentionResult:
        parsed = parse_mentions(message.content or "")
        refs = self._users.refs_by_tags(parsed.tags)
        rows: list = [
            (MentionType.USER, refs[tag].id, ranges)
            for tag, ranges in parsed.tags.items() if tag in refs and refs[tag].id in viewers
        ]
        channel_mention = bool(parsed.channel) and membership.role.is_manager
        if channel_mention:
            rows.append((MentionType.CHANNEL, None, parsed.channel))
        self._messages.replace_mentions(message.id, rows, self._clock.now())
        return MentionResult({user_id for _, user_id, _ in rows if user_id}, channel_mention)

    def suggestions(self, user_id: int, channel_id: int, query: str) -> tuple[list, bool]:
        channel, membership = self._permissions.viewable_channel(channel_id, user_id)
        refs = self._users.tag_prefix(self._permissions.viewer_ids(channel), query.lower(), 8)
        return refs, membership.role.is_manager


class MessageService:
    def __init__(self, messages: MessageRepository, permissions: PermissionService, mentions: MentionService,
                 notifications: NotificationService, users: UserRepository, events: EventPublisher,
                 limiter: RateLimiter, uow: UnitOfWork, clock: Clock) -> None:
        self._messages = messages
        self._permissions = permissions
        self._mentions = mentions
        self._notifications = notifications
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

    def send(self, user_id: int, channel_id: int, content: str, client_message_id: str,
             parent_id: int | None) -> tuple[MessageView, bool]:
        channel, membership = self._permissions.viewable_channel(channel_id, user_id)
        existing = self._messages.find_by_client_id(user_id, client_message_id)
        if existing is not None:
            return self._messages.views([existing], user_id)[0], False
        text = clean_content(content)
        parent = self._parent(channel.id, parent_id) if parent_id is not None else None
        key = f"send:{user_id}"
        if (retry := self._limiter.retry_after(key, *SEND_LIMIT)) is not None:
            raise errors.TooManyRequests(retry_after=retry)
        self._limiter.hit(key, SEND_LIMIT[1])
        try:
            with self._uow.atomic():
                message = self._messages.add(Message(
                    id=None, channel_id=channel.id, type=MessageType.USER, author=self._users.get(user_id).ref,
                    content=text, created_at=self._clock.now(), client_message_id=client_message_id,
                    parent_id=parent.id if parent else None,
                ))
                pending = self._after_write(message, channel, membership, parent, set())
                self._events.event(channel.group, "message.created", {
                    "channelId": channel.id, "message": self._messages.views([message], None)[0],
                    "clientMessageId": client_message_id,
                })
                self._notifications.notify(pending)
        except errors.DuplicateClientMessage:
            existing = self._messages.find_by_client_id(user_id, client_message_id)
            return self._messages.views([existing], user_id)[0], False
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
            pending = self._after_write(message, channel, membership, None, self._notifications.notified_user_ids(message.id))
            self._events.event(channel.group, "message.updated", {
                "channelId": channel.id, "message": self._messages.views([message], None)[0],
            })
            self._notifications.notify(pending)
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
            was_pinned = message.pinned_at is not None
            message.content, message.edited_at, message.deleted_at = None, None, self._clock.now()
            message.pinned_at = message.pinned_by = None
            self._messages.save(message)
            self._events.event(channel.group, "message.deleted", {
                "channelId": channel.id, "message": self._messages.views([message], None)[0],
            })
            if was_pinned:
                self._events.event(channel.group, "message.unpinned", unpinned_payload(
                    self._messages, channel.id, message.id, None))
            return self._messages.views([message], user_id)[0]

    def _after_write(self, message: Message, channel: Channel, membership: Membership, parent: Message | None,
                     already_notified: set[int]) -> list[NewNotification]:
        viewers = set(self._permissions.viewer_ids(channel))
        mentions = self._mentions.apply(message, channel, membership, viewers)
        targets: dict[int, NotificationType] = dict.fromkeys(mentions.user_ids, NotificationType.MENTION)
        if mentions.channel:
            for viewer in viewers:
                targets.setdefault(viewer, NotificationType.CHANNEL_MENTION)
        if parent and parent.author and parent.author.id in viewers:
            targets.setdefault(parent.author.id, NotificationType.REPLY)
        now = self._clock.now()
        return [
            NewNotification(user_id=target, team_id=channel.team_id, type=kind, actor_id=message.author.id,
                            created_at=now, channel_id=channel.id, message_id=message.id)
            for target, kind in targets.items() if target != message.author.id and target not in already_notified
        ]

    def _parent(self, channel_id: int, parent_id: int) -> Message:
        parent = self._messages.get(parent_id)
        if parent is None or parent.channel_id != channel_id:
            raise errors.MessageNotFound()
        if parent.is_deleted:
            raise errors.ParentMessageDeleted()
        return parent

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


def unpinned_payload(messages: MessageRepository, channel_id: int, message_id: int, unpinned_by: object) -> dict:
    latest = messages.pins(channel_id, None, 1)
    return {
        "channelId": channel_id, "messageId": message_id, "unpinnedBy": unpinned_by,
        "latestPin": latest[0] if latest else None, "pinnedCount": messages.pin_count(channel_id),
    }


class PinService:
    MAX_PINS = 50

    def __init__(self, messages: MessageRepository, permissions: PermissionService, users: UserRepository,
                 events: EventPublisher, uow: UnitOfWork, clock: Clock) -> None:
        self._messages = messages
        self._permissions = permissions
        self._users = users
        self._events = events
        self._uow = uow
        self._clock = clock

    def list(self, user_id: int, channel_id: int, cursor: str | None, limit: int) -> tuple[Page[Pin], int]:
        channel, _ = self._permissions.viewable_channel(channel_id, user_id)
        after = decode_cursor(cursor, kinds=(datetime, int)) if cursor else None
        rows = self._messages.pins(channel.id, after, limit + 1)
        items = rows[:limit]
        next_cursor = encode_cursor(items[-1].pinned_at, items[-1].message.id) if len(rows) > limit else None
        return Page(items, next_cursor), self._messages.pin_count(channel.id)

    def pin(self, user_id: int, channel_id: int, message_id: int) -> Pin:
        with self._uow.atomic():
            channel, membership = self._permissions.viewable_channel(channel_id, user_id, lock=True)
            if not membership.role.is_manager:
                raise errors.Forbidden()
            message = self._messages.lock(message_id)
            if message is None or message.channel_id != channel.id:
                raise errors.MessageNotFound()
            if message.is_deleted:
                raise errors.MessageDeleted()
            if message.pinned_at is not None:
                raise errors.AlreadyPinned()
            if self._messages.pin_count(channel.id) >= self.MAX_PINS:
                raise errors.PinLimitReached()
            actor = self._users.get(user_id).ref
            message.pinned_at, message.pinned_by = self._clock.now(), actor
            self._messages.save(message)
            pin = Pin(pinned_summary(message), channel.id, actor, message.pinned_at)
            self._events.event(channel.group, "message.pinned", {
                "channelId": channel.id, "message": pin.message, "pinnedBy": actor, "pinnedAt": pin.pinned_at,
                "pinnedCount": self._messages.pin_count(channel.id),
            })
            return pin

    def unpin(self, user_id: int, channel_id: int, message_id: int) -> None:
        with self._uow.atomic():
            channel, membership = self._permissions.viewable_channel(channel_id, user_id, lock=True)
            if not membership.role.is_manager:
                raise errors.Forbidden()
            message = self._messages.lock(message_id)
            if message is None or message.channel_id != channel.id or message.pinned_at is None:
                raise errors.PinNotFound()
            message.pinned_at = message.pinned_by = None
            self._messages.save(message)
            self._events.event(channel.group, "message.unpinned", unpinned_payload(
                self._messages, channel.id, message.id, self._users.get(user_id).ref))
