from __future__ import annotations

from typing import Any
from zoneinfo import available_timezones

from ..domain.entities import User
from ..domain.errors import ValidationFailed
from ..domain.ports import (
    UnitOfWork,
    UserRepository,
)
from ..domain.rules.names import NameFilter, clean_display_name

PREFERENCE_FIELDS = ("date_format", "time_format", "time_zone")


class ProfileService:
    def __init__(self, users: UserRepository, uow: UnitOfWork, names: NameFilter) -> None:
        self._users = users
        self._uow = uow
        self._names = names

    def update(self, user: User, changes: dict[str, Any]) -> User:
        with self._uow.atomic():
            if "display_name" in changes and changes["display_name"] is not None:
                name = clean_display_name(changes["display_name"], self._names)
                if name != user.display_name:
                    user.display_name = name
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
