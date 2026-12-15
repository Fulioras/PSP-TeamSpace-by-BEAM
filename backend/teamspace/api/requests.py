import unicodedata
from datetime import date
from typing import Annotated, Literal

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, Field, StringConstraints

from ..contracts.schemas import ApiModel
from ..domain.enums import Availability, ChannelType, DateFormat, DevicePlatform, TaskStatus, TimeFormat
from ..domain.rules.names import FORBIDDEN_CATEGORIES


def _single_line(value: str) -> str:
    """Names and titles are shown on one line in lists, headers, system messages and pushes."""
    if any(unicodedata.category(char) in FORBIDDEN_CATEGORIES for char in value):
        raise ValueError("Line breaks and control characters are not allowed.")
    return value


def _channel_name(value: str) -> str:
    """Clients show channels as #name, so a typed "#design" is stored as "design" and not shown as ##design."""
    value = value.lstrip("#").strip()
    if not value:
        raise ValueError("Must be 1-50 characters.")
    return _single_line(value)


TeamName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64),
                     AfterValidator(_single_line)]
ChannelName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50),
                        AfterValidator(_channel_name)]
TaskTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120),
                      AfterValidator(_single_line)]


def _valid_email(value: str) -> str:
    """Validates like EmailStr but keeps the address as entered (spec 5.2), only trimmed."""
    value = value.strip()
    try:
        validate_email(value, check_deliverability=False)
    except EmailNotValidError as exc:
        raise ValueError("value is not a valid email address") from exc
    return value


Email = Annotated[str, Field(max_length=254), AfterValidator(_valid_email)]
# Inputs that are only looked up get an upper bound too, so a client cannot make the server hash, normalize or
# store (as a rate-limit key) a string of any size.
LookupEmail = Annotated[str, Field(max_length=254)]
Password = Annotated[str, Field(max_length=128)]
Secret = Annotated[str, Field(max_length=256)]


class RegisterIn(ApiModel):
    email: Email
    tag: Annotated[str, Field(min_length=3, max_length=32)]
    display_name: str | None = Field(default=None, max_length=64)
    password: Annotated[str, Field(min_length=8, max_length=128)]


class TokenIn(ApiModel):
    token: Secret


class EmailIn(ApiModel):
    email: LookupEmail


class LoginIn(ApiModel):
    email: LookupEmail
    password: Password


class RefreshIn(ApiModel):
    refresh_token: Secret | None = None


class LogoutIn(RefreshIn):
    device_id: int | None = None


class DeviceIn(ApiModel):
    platform: DevicePlatform
    token: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]


class ProfileIn(ApiModel):
    display_name: str | None = Field(default=None, max_length=64)
    availability: Availability | None = None


class PreferencesIn(ApiModel):
    date_format: DateFormat | None = None
    time_format: TimeFormat | None = None
    time_zone: Annotated[str | None, Field(max_length=64)] = None


class TeamIn(ApiModel):
    name: TeamName


class RoleIn(ApiModel):
    role: Literal["ADMIN", "MEMBER"]  # promote / demote only; ownership moves through transfer or claim


class UserIdIn(ApiModel):
    user_id: Annotated[int, Field(gt=0)]


class JoinIn(ApiModel):
    code: Annotated[str, Field(max_length=32)]


class TaskCreateIn(ApiModel):
    title: TaskTitle
    description: Annotated[str, Field(max_length=2000)] = ""
    due_date: date | None = None
    assignee_id: int | None = None


class TaskEditIn(ApiModel):
    title: TaskTitle | None = None
    description: Annotated[str | None, Field(max_length=2000)] = None
    due_date: date | None = None


class AssigneeIn(ApiModel):
    assignee_id: int | None


class StatusIn(ApiModel):
    status: TaskStatus
    comment: Annotated[str | None, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)] = None


class ChannelCreateIn(ApiModel):
    name: ChannelName
    type: ChannelType
    member_ids: Annotated[list[int], Field(max_length=1000)] = []


class ChannelRenameIn(ApiModel):
    name: ChannelName


# The 1-4000 character rule is checked after trimming (spec 5.2); this only caps the raw input.
MessageContent = Annotated[str, Field(max_length=8000)]


class MessageIn(ApiModel):
    content: MessageContent
    client_message_id: Annotated[str, Field(min_length=1, max_length=64)]
    parent_id: int | None = None


class MessageEditIn(ApiModel):
    content: MessageContent


class EmojiIn(ApiModel):
    emoji: Annotated[str, Field(max_length=32)]


class PinIn(ApiModel):
    message_id: Annotated[int, Field(gt=0)]


class NotificationReadIn(ApiModel):
    is_read: bool


class ReadStateIn(ApiModel):
    last_read_message_id: Annotated[int, Field(gt=0)]
