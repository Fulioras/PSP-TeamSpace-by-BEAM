from datetime import UTC, date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, PlainSerializer
from pydantic.alias_generators import to_camel

from ..domain import entities as e
from ..domain.enums import (
    Availability,
    DateFormat,
    Role,
    TaskStatus,
    TimeFormat,
)


def iso_ms(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


Timestamp = Annotated[datetime, PlainSerializer(iso_ms, return_type=str)]


class ApiModel(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


class UserRefOut(ApiModel):
    id: int
    tag: str
    display_name: str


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


class TeamListItemOut(ApiModel):
    id: int
    name: str
    my_role: Role
    member_count: int


class TeamOut(TeamListItemOut):
    created_at: Timestamp


class CreatedTeamOut(ApiModel):
    id: int
    name: str
    my_role: Role
    general_channel_id: int
    created_at: Timestamp


class JoinedTeam(ApiModel):
    id: int
    name: str
    my_role: Role
    general_channel_id: int


class JoinedOut(ApiModel):
    team: JoinedTeam


class MemberOut(ApiModel):
    id: int
    tag: str
    display_name: str
    role: Role
    joined_at: Timestamp


class OwnershipOut(ApiModel):
    team_id: int
    owner_id: int


class InviteOut(ApiModel):
    id: int
    team_id: int
    code: str
    created_by: UserRefOut
    created_at: Timestamp
    expires_at: Timestamp
    revoked_at: Timestamp | None


class TaskOut(ApiModel):
    id: int
    team_id: int
    title: str
    description: str
    status: TaskStatus
    created_by: UserRefOut
    assignee: UserRefOut | None
    due_date: date | None
    review_comment: str | None
    created_at: Timestamp
    updated_at: Timestamp
    completed_at: Timestamp | None


def user_ref_out(ref: e.UserRef | None) -> UserRefOut | None:
    return UserRefOut.model_validate(ref) if ref else None


def me_out(user: e.User) -> MeOut:
    return MeOut.model_validate(user)


def registered_out(user: e.User) -> RegisteredUserOut:
    return RegisteredUserOut(id=user.id, email=user.email, tag=user.tag, display_name=user.display_name,
                             email_verified=user.email_verified_at is not None)


def team_out(summary: e.TeamSummary) -> TeamOut:
    team = summary.team
    return TeamOut(id=team.id, name=team.name, my_role=summary.my_role, member_count=summary.member_count,
                   created_at=team.created_at)


def member_out(member: e.Member) -> MemberOut:
    return MemberOut(id=member.user.id, tag=member.user.tag, display_name=member.user.display_name,
                     role=member.role, joined_at=member.joined_at)
