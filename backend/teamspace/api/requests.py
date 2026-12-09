from typing import Annotated

from pydantic import EmailStr, Field, StringConstraints

from ..contracts.schemas import ApiModel
from ..domain.enums import DateFormat, Role, TimeFormat

TeamName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class RegisterIn(ApiModel):
    email: Annotated[EmailStr, Field(max_length=254)]
    tag: Annotated[str, Field(min_length=3, max_length=32)]
    display_name: str | None = Field(default=None, max_length=64)
    password: Annotated[str, Field(min_length=8, max_length=128)]


class TokenIn(ApiModel):
    token: str


class EmailIn(ApiModel):
    email: str


class LoginIn(ApiModel):
    email: str
    password: str


class RefreshIn(ApiModel):
    refresh_token: str | None = None


class LogoutIn(RefreshIn):
    device_id: int | None = None


class ProfileIn(ApiModel):
    display_name: str | None = Field(default=None, max_length=64)


class PreferencesIn(ApiModel):
    date_format: DateFormat | None = None
    time_format: TimeFormat | None = None
    time_zone: Annotated[str | None, Field(max_length=64)] = None


class TeamIn(ApiModel):
    name: TeamName


class RoleIn(ApiModel):
    role: Role


class UserIdIn(ApiModel):
    user_id: Annotated[int, Field(gt=0)]


class JoinIn(ApiModel):
    code: str
