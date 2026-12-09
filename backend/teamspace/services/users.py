from __future__ import annotations

from typing import Any
from zoneinfo import available_timezones

from ..domain.entities import PresenceEntry, User, UserRef
from ..domain.enums import Availability
from ..domain.errors import ValidationFailed
from ..domain.groups import channel_group, team_group, user_group
from ..domain.ports import (
    ChannelRepository,
    Clock,
    EventPublisher,
    PresenceTracker,
    TeamRepository,
    UnitOfWork,
    UserRepository,
)
from ..domain.rules.names import NameFilter, clean_display_name
from .permissions import PermissionService

PREFERENCE_FIELDS = ("date_format", "time_format", "time_zone")


class ProfileService:
    def __init__(self, users: UserRepository, teams: TeamRepository, presence: PresenceService,
                 events: EventPublisher, uow: UnitOfWork, names: NameFilter) -> None:
        self._users = users
        self._teams = teams
        self._presence = presence
        self._events = events
        self._uow = uow
        self._names = names

    def update(self, user: User, changes: dict[str, Any]) -> User:
        with self._uow.atomic():
            if "display_name" in changes and changes["display_name"] is not None:
                name = clean_display_name(changes["display_name"], self._names)
                if name != user.display_name:
                    user.display_name = name
                    for team_id in self._teams.team_ids_for_user(user.id):
                        self._events.event(team_group(team_id), "user.updated", {"user": user.ref})
            if "availability" in changes and changes["availability"] != user.availability:
                user.availability = changes["availability"]
                self._presence.publish(user.id, user.availability)
            self._users.save(user)
        return user

    def update_preferences(self, user: User, changes: dict[str, Any]) -> User:
        if changes.get("time_zone") and changes["time_zone"] not in available_timezones():
            raise ValidationFailed("timeZone", "Unknown IANA time zone.")
        for name in PREFERENCE_FIELDS:
            if name in changes:
                setattr(user, name, changes[name])
        self._users.save(user)
        return user


class PresenceService:
    def __init__(self, tracker: PresenceTracker, teams: TeamRepository, users: UserRepository,
                 permissions: PermissionService, events: EventPublisher) -> None:
        self._tracker = tracker
        self._teams = teams
        self._users = users
        self._permissions = permissions
        self._events = events

    def team(self, user_id: int, team_id: int) -> list[PresenceEntry]:
        self._permissions.membership(team_id, user_id)
        members = self._teams.members(team_id)
        online = self._tracker.online_ids(member.user.id for member in members)
        return [PresenceEntry(m.user, m.availability) for m in members if m.user.id in online]

    def publish(self, user_id: int, availability: Availability | None) -> None:
        status = "ONLINE" if self._tracker.online_ids([user_id]) else "OFFLINE"
        for team_id in self._teams.team_ids_for_user(user_id):
            self._events.event(team_group(team_id), "presence.changed", {
                "teamId": team_id, "userId": user_id, "status": status, "availability": availability,
            })

    def publish_status(self, user_id: int) -> None:
        user = self._users.get(user_id)
        if user is not None:
            self.publish(user_id, user.availability)


class RealtimeService:
    def __init__(self, users: UserRepository, teams: TeamRepository, channels: ChannelRepository,
                 permissions: PermissionService, clock: Clock) -> None:
        self._users = users
        self._teams = teams
        self._channels = channels
        self._permissions = permissions
        self._clock = clock

    def connect(self, user_id: int) -> list[str]:
        user = self._users.get(user_id)
        user.last_seen_at = self._clock.now()
        self._users.save(user)
        return [
            user_group(user_id),
            *map(team_group, self._teams.team_ids_for_user(user_id)),
            *map(channel_group, self._channels.viewable_ids_all_teams(user_id)),
        ]

    def typing_user(self, user_id: int, channel_id: int) -> UserRef:
        self._permissions.viewable_channel(channel_id, user_id)
        return self._users.get(user_id).ref
