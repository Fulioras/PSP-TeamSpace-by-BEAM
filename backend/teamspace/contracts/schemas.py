from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer
from pydantic.alias_generators import to_camel

from ..domain import entities as e
from ..domain.enums import (
    Availability,
    DateFormat,
    TimeFormat,
)


def iso_ms(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


Timestamp = Annotated[datetime, PlainSerializer(iso_ms, return_type=str)]


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class MeOut(ApiModel):
    id: int
    email: str
    tag: str
    display_name: str
    availability: Availability | None
    date_format: DateFormat
    time_format: TimeFormat
    time_zone: str | None
    created_at: Timestamp


class RegisteredUserOut(ApiModel):
    id: int
    email: str
    tag: str
    display_name: str
    email_verified: bool


class RegisteredOut(ApiModel):
    user: RegisteredUserOut


class AuthTokensOut(ApiModel):
    access_token: str
    refresh_token: str
    access_token_expires_at: Timestamp


class LoginResultOut(AuthTokensOut):
    user: MeOut


class TagAvailableOut(ApiModel):
    available: bool


def me_out(user: e.User) -> MeOut:
    return MeOut.model_validate(user)


def registered_out(user: e.User) -> RegisteredUserOut:
    return RegisteredUserOut(id=user.id, email=user.email, tag=user.tag, display_name=user.display_name,
                             email_verified=user.email_verified_at is not None)
