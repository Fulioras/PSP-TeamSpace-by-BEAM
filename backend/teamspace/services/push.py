"""Mobile push devices and push notifications (spec 2.13).

A push is sent only for a Notification row and only to a user with no open WebSocket connection, so the bell
and the push always show the same events and a user with the web client open is not pushed.
"""
from __future__ import annotations

from collections.abc import Callable

from ..domain import errors
from ..domain.entities import Device, NotificationItem, PushMessage
from ..domain.enums import DevicePlatform, NotificationType
from ..domain.ports import (
    ChannelRepository,
    Clock,
    DeviceRepository,
    PresenceTracker,
    PushSender,
    TeamRepository,
    UnitOfWork,
)

MESSAGE_TYPES = {NotificationType.MENTION, NotificationType.CHANNEL_MENTION, NotificationType.REPLY}
Background = Callable[[Callable[[], None]], None]


class DeviceService:
    def __init__(self, devices: DeviceRepository, uow: UnitOfWork, clock: Clock) -> None:
        self._devices = devices
        self._uow = uow
        self._clock = clock

    def register(self, user_id: int, platform: DevicePlatform, token: str) -> tuple[Device, bool]:
        token = token.strip()
        if not token:
            raise errors.ValidationFailed("token", "Token is required")
        with self._uow.atomic():
            return self._devices.upsert(user_id, platform, token, self._clock.now())

    def delete(self, user_id: int, device_id: int) -> None:
        with self._uow.atomic():
            device = self._devices.get(device_id)
            if device is None or device.user_id != user_id:
                raise errors.DeviceNotFound()
            self._devices.delete(device_id)

    def forget(self, user_id: int, device_id: int | None) -> None:
        """Logout: deletes the device's push token if it belongs to the user; never fails."""
        if device_id is None:
            return
        try:
            self.delete(user_id, device_id)
        except errors.DeviceNotFound:
            pass


class PushNotificationService:
    def __init__(self, devices: DeviceRepository, teams: TeamRepository, channels: ChannelRepository,
                 presence: PresenceTracker, sender: PushSender, uow: UnitOfWork, background: Background) -> None:
        self._devices = devices
        self._teams = teams
        self._channels = channels
        self._presence = presence
        self._sender = sender
        self._uow = uow
        self._background = background

    def push(self, items: list[NotificationItem]) -> None:
        """Queues pushes for new notifications; they are sent after the transaction commits."""
        if not items:
            return
        online = self._presence.online_ids({item.user_id for item in items})
        offline = [item for item in items if item.user_id not in online]
        devices: dict[int, list[Device]] = {}
        for device in self._devices.for_users({item.user_id for item in offline}):
            devices.setdefault(device.user_id, []).append(device)
        batch = [(devices[item.user_id], self.message(item)) for item in offline if item.user_id in devices]
        if batch:
            self._uow.after_commit(lambda: self._background(lambda: self._deliver(batch)))

    def message(self, item: NotificationItem) -> PushMessage:
        team = self._teams.get(item.team_id)
        team_name = team.name if team else "TeamSpace"
        title = team_name
        data: dict[str, int | str] = {"type": item.type.value, "teamId": item.team_id, "notificationId": item.id}
        if item.type in MESSAGE_TYPES and item.channel_id is not None:
            channel = self._channels.get(item.channel_id)
            if channel is not None:
                title = f"{team_name} · #{channel.name}"
            data["channelId"] = item.channel_id
            if item.message_id is not None:
                data["messageId"] = item.message_id
        if item.task_id is not None:
            data["taskId"] = item.task_id
        return PushMessage(title=title, body=item.preview or "Message deleted", data=data)

    def _deliver(self, batch: list[tuple[list[Device], PushMessage]]) -> None:
        for devices, message in batch:
            for token in self._sender.send(devices, message):
                self._devices.delete_token(token)
