from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, PlainSerializer
from pydantic.alias_generators import to_camel

from ..domain import entities as e
from ..domain.enums import (
    Availability,
    ChannelType,
    DateFormat,
    DevicePlatform,
    MentionType,
    MessageType,
    NotificationType,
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


class ChannelOut(ApiModel):
    id: int
    team_id: int
    name: str
    type: ChannelType
    is_default: bool
    created_at: Timestamp
    created_by_id: int
    is_member: bool | None = None


class RangeOut(ApiModel):
    start: int
    length: int


class MentionOut(ApiModel):
    type: MentionType
    user_id: int | None
    tag: str | None
    display_name: str | None
    ranges: list[RangeOut]


class ReactionSummaryOut(ApiModel):
    emoji: str
    count: int
    reacted_by_me: bool


class ParentOut(ApiModel):
    id: int
    author: UserRefOut | None
    preview: str | None
    is_deleted: bool


class MessageOut(ApiModel):
    id: int
    channel_id: int
    type: MessageType
    author: UserRefOut | None
    content: str | None
    created_at: Timestamp
    edited_at: Timestamp | None
    edit_count: int
    is_deleted: bool
    deleted_at: Timestamp | None
    parent_id: int | None
    parent: ParentOut | None
    reactions: list[ReactionSummaryOut]
    is_pinned: bool
    mentions: list[MentionOut]


class ReactionsResultOut(ApiModel):
    message_id: int
    reactions: list[ReactionSummaryOut]


class PinnedSummaryOut(ApiModel):
    id: int
    author: UserRefOut | None
    preview: str
    created_at: Timestamp


class PinOut(ApiModel):
    message_id: int
    channel_id: int
    pinned_by: UserRefOut | None
    pinned_at: Timestamp


class PinListItemOut(ApiModel):
    message: PinnedSummaryOut
    pinned_by: UserRefOut | None
    pinned_at: Timestamp


class NotificationOut(ApiModel):
    id: int
    type: NotificationType
    actor: UserRefOut | None
    channel_id: int | None
    message_id: int | None
    task_id: int | None
    task_status: TaskStatus | None
    preview: str | None
    is_read: bool
    created_at: Timestamp


class DeviceOut(ApiModel):
    id: int
    platform: DevicePlatform
    created_at: Timestamp


class NotificationReadOut(ApiModel):
    id: int
    is_read: bool
    read_at: Timestamp | None


class UnreadChannelOut(ApiModel):
    channel_id: int
    unread_count: int
    last_read_message_id: int | None
    last_read_at: Timestamp
    first_unread_message_id: int | None


class ReadPositionOut(ApiModel):
    channel_id: int
    last_read_message_id: int | None
    last_read_at: Timestamp
    unread_count: int


class SearchChannelOut(ApiModel):
    id: int
    name: str
    type: ChannelType


class SearchResultOut(ApiModel):
    message_id: int
    channel: SearchChannelOut
    author: UserRefOut | None
    content: str
    highlights: list[RangeOut]
    created_at: Timestamp


class PresenceOut(ApiModel):
    id: int
    tag: str
    display_name: str
    status: Literal["ONLINE"] = "ONLINE"
    availability: Availability | None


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


def message_out(view: e.MessageView) -> MessageOut:
    msg = view.message
    return MessageOut(
        id=msg.id, channel_id=msg.channel_id, type=msg.type, author=user_ref_out(msg.author), content=msg.content,
        created_at=msg.created_at, edited_at=msg.edited_at, edit_count=msg.edit_count, is_deleted=msg.is_deleted,
        deleted_at=msg.deleted_at, parent_id=msg.parent_id,
        parent=ParentOut.model_validate(view.parent) if view.parent else None,
        reactions=[ReactionSummaryOut.model_validate(r) for r in view.reactions], is_pinned=msg.pinned_at is not None,
        mentions=[
            MentionOut(type=mention.type, user_id=mention.user.id if mention.user else None,
                       tag=mention.user.tag if mention.user else None,
                       display_name=mention.user.display_name if mention.user else None,
                       ranges=[RangeOut.model_validate(r) for r in mention.ranges])
            for mention in view.mentions
        ],
    )


def pin_list_item_out(pin: e.Pin) -> PinListItemOut:
    return PinListItemOut(message=PinnedSummaryOut.model_validate(pin.message), pinned_by=user_ref_out(pin.pinned_by),
                          pinned_at=pin.pinned_at)


def search_result_out(hit: e.SearchHit) -> SearchResultOut:
    return SearchResultOut(
        message_id=hit.message.id, channel=SearchChannelOut.model_validate(hit.channel),
        author=user_ref_out(hit.message.author), content=hit.message.content,
        highlights=[RangeOut.model_validate(r) for r in hit.highlights], created_at=hit.message.created_at,
    )


def presence_out(entry: e.PresenceEntry) -> PresenceOut:
    return PresenceOut(id=entry.user.id, tag=entry.user.tag, display_name=entry.user.display_name,
                       availability=entry.availability)
