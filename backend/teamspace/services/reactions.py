from __future__ import annotations

from ..domain import errors
from ..domain.entities import Page, ReactionSummary, UserRef
from ..domain.ports import Clock, EventPublisher, MessageRepository, ReactionRepository, UnitOfWork, UserRepository
from ..domain.rules.cursor import decode_cursor, encode_cursor
from ..domain.rules.emoji import normalize_emoji
from .permissions import PermissionService

MAX_DISTINCT_EMOJI = 20


class ReactionService:
    def __init__(self, reactions: ReactionRepository, messages: MessageRepository, users: UserRepository,
                 permissions: PermissionService, events: EventPublisher, uow: UnitOfWork, clock: Clock) -> None:
        self._reactions = reactions
        self._messages = messages
        self._users = users
        self._permissions = permissions
        self._events = events
        self._uow = uow
        self._clock = clock

    def add(self, user_id: int, message_id: int, raw_emoji: str) -> list[ReactionSummary]:
        emoji = normalize_emoji(raw_emoji)
        with self._uow.atomic():
            message, channel, _ = self._permissions.viewable_message(message_id, user_id, lock=True)
            if message.is_deleted:
                raise errors.MessageDeleted()
            used = self._reactions.distinct_emoji(message.id)
            if emoji not in used and len(used) >= MAX_DISTINCT_EMOJI:
                raise errors.ReactionLimitReached()
            if not self._reactions.add(message.id, user_id, emoji, self._clock.now()):
                raise errors.AlreadyReacted()
            self._publish("reaction.added", channel.group, channel.id, message.id, emoji, user_id)
            return self._messages.views([message], user_id)[0].reactions

    def remove(self, user_id: int, message_id: int, raw_emoji: str) -> list[ReactionSummary]:
        emoji = normalize_emoji(raw_emoji)
        with self._uow.atomic():
            message, channel, _ = self._permissions.viewable_message(message_id, user_id, lock=True)
            if message.is_deleted:
                raise errors.MessageDeleted()
            if not self._reactions.remove(message.id, user_id, emoji):
                raise errors.ReactionNotFound()
            self._publish("reaction.removed", channel.group, channel.id, message.id, emoji, user_id)
            return self._messages.views([message], user_id)[0].reactions

    def users(self, user_id: int, message_id: int, raw_emoji: str, cursor: str | None, limit: int) -> Page[UserRef]:
        emoji = normalize_emoji(raw_emoji)
        message, _, _ = self._permissions.viewable_message(message_id, user_id)
        if message.is_deleted:
            return Page([], None)
        after = decode_cursor(cursor, kinds=(int,))[0] if cursor else None
        rows = self._reactions.users(message.id, emoji, after, limit + 1)
        items = rows[:limit]
        return Page([ref for _, ref in items], encode_cursor(items[-1][0]) if len(rows) > limit else None)

    def _publish(self, name: str, group: str, channel_id: int, message_id: int, emoji: str, user_id: int) -> None:
        self._events.event(group, name, {
            "channelId": channel_id, "messageId": message_id, "emoji": emoji,
            "user": self._users.get(user_id).ref, "count": self._reactions.count(message_id, emoji),
        })
