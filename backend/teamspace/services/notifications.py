from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

from ..domain import errors
from ..domain.entities import NewNotification, NotificationItem, Page
from ..domain.groups import user_group
from ..domain.ports import ChannelRepository, Clock, EventPublisher, NotificationRepository, UnitOfWork
from ..domain.rules.cursor import decode_cursor, encode_cursor
from .permissions import PermissionService

if TYPE_CHECKING:
    from .push import PushNotificationService


class NotificationService:
    def __init__(self, notifications: NotificationRepository, channels: ChannelRepository,
                 permissions: PermissionService, events: EventPublisher, uow: UnitOfWork, clock: Clock,
                 push: PushNotificationService | None = None) -> None:
        self._notifications = notifications
        self._channels = channels
        self._permissions = permissions
        self._events = events
        self._uow = uow
        self._clock = clock
        self._push = push

    def notify(self, notifications: list[NewNotification]) -> None:
        created = self._notifications.add_many(notifications)
        for item in created:
            unread = self._notifications.unread_count(item.user_id, item.team_id, self._visible(item.team_id, item.user_id))
            self._events.event(user_group(item.user_id), "notification.created", {
                "notification": item, "teamId": item.team_id, "unreadCount": unread,
            })
        if self._push is not None:
            self._push.push(created)

    def notified_user_ids(self, message_id: int) -> set[int]:
        return self._notifications.notified_user_ids(message_id)

    def list(self, user_id: int, team_id: int, unread_only: bool, cursor: str | None,
             limit: int) -> tuple[Page[NotificationItem], int]:
        self._permissions.membership(team_id, user_id)
        after = decode_cursor(cursor, kinds=(datetime, int)) if cursor else None
        visible = self._visible(team_id, user_id)
        rows = self._notifications.page(user_id, team_id, visible, unread_only, after, limit + 1)
        items = rows[:limit]
        next_cursor = encode_cursor(items[-1].created_at, items[-1].id) if len(rows) > limit else None
        return Page(items, next_cursor), self._notifications.unread_count(user_id, team_id, visible)

    def mark_read(self, user_id: int, notification_id: int) -> NotificationItem:
        with self._uow.atomic():
            item = self._notifications.get(notification_id)
            if item is None or item.user_id != user_id or not self._is_visible(item):
                raise errors.NotificationNotFound()
            if item.is_read:
                return item
            now = self._clock.now()
            self._notifications.mark_read(item.id, now)
            item.is_read, item.read_at = True, now
            self._publish_read(user_id, item.team_id, [item.id], all_read=False)
            return item

    def mark_all_read(self, user_id: int, team_id: int) -> int:
        self._permissions.membership(team_id, user_id)
        with self._uow.atomic():
            ids = self._notifications.mark_all_read(user_id, team_id, self._visible(team_id, user_id), self._clock.now())
            if ids:
                self._publish_read(user_id, team_id, [], all_read=True)
            return len(ids)

    def _publish_read(self, user_id: int, team_id: int, ids: list[int], *, all_read: bool) -> None:
        unread = self._notifications.unread_count(user_id, team_id, self._visible(team_id, user_id))
        self._events.event(user_group(user_id), "notification.read", {
            "teamId": team_id, "notificationIds": ids, "allRead": all_read, "unreadCount": unread,
        })

    def _visible(self, team_id: int, user_id: int) -> list[int]:
        return [channel.id for channel in self._channels.viewable(team_id, user_id)]

    def _is_visible(self, item: NotificationItem) -> bool:
        try:
            self._permissions.membership(item.team_id, item.user_id)
        except errors.TeamNotFound:
            return False
        return item.channel_id is None or item.channel_id in self._visible(item.team_id, item.user_id)
