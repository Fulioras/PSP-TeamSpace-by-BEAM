from dataclasses import dataclass
from datetime import datetime

from .enums import (
    Availability,
    DateFormat,
    TimeFormat,
)


@dataclass(slots=True)
class UserRef:
    id: int
    tag: str
    display_name: str


@dataclass(slots=True)
class User:
    id: int | None
    email: str
    tag: str
    display_name: str
    password_hash: str
    created_at: datetime
    email_verified_at: datetime | None = None
    last_seen_at: datetime | None = None
    availability: Availability | None = None
    date_format: DateFormat = DateFormat.AUTO
    time_format: TimeFormat = TimeFormat.AUTO
    time_zone: str | None = None

    @property
    def ref(self) -> UserRef:
        assert self.id is not None
        return UserRef(self.id, self.tag, self.display_name)


@dataclass(slots=True)
class StoredToken:
    id: int
    user_id: int
    expires_at: datetime
    used_or_revoked_at: datetime | None


@dataclass(slots=True)
class Page[T]:
    items: list[T]
    next_cursor: str | None = None
    prev_cursor: str | None = None
