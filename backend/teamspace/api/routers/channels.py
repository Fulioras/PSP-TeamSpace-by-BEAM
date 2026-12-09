from typing import Annotated

from fastapi import Query, Response, status
from fastapi.responses import JSONResponse

from ...contracts.schemas import ChannelOut, MessageOut, UserRefOut, message_out
from ...contracts.serialize import to_jsonable
from .. import requests as rq
from ..deps import AppContainer, CurrentUser, Cursor
from ..params import ChannelId, MessageId, TeamId, UserId
from ..routing import router

api = router("Channels and messages")


@api.get("/teams/{teamId}/channels")
def list_channels(team_id: TeamId, user: CurrentUser, c: AppContainer,
                  include_private: Annotated[bool, Query(alias="includePrivate")] = False) -> dict[str, list[ChannelOut]]:
    return {"items": [ChannelOut.model_validate(ch) for ch in c.channels.list(user.id, team_id, include_private)]}


@api.post("/teams/{teamId}/channels", status_code=status.HTTP_201_CREATED, response_model=ChannelOut)
def create_channel(team_id: TeamId, body: rq.ChannelCreateIn, user: CurrentUser, response: Response,
                   c: AppContainer) -> ChannelOut:
    channel = c.channels.create(user.id, team_id, body.name, body.type, body.member_ids)
    response.headers["Location"] = f"/api/v1/channels/{channel.id}"
    return ChannelOut.model_validate(channel)


@api.get("/channels/{channelId}", response_model=ChannelOut)
def get_channel(channel_id: ChannelId, user: CurrentUser, c: AppContainer) -> ChannelOut:
    return ChannelOut.model_validate(c.channels.get(user.id, channel_id))


@api.patch("/channels/{channelId}", response_model=ChannelOut)
def rename_channel(channel_id: ChannelId, body: rq.ChannelRenameIn, user: CurrentUser, c: AppContainer) -> ChannelOut:
    return ChannelOut.model_validate(c.channels.rename(user.id, channel_id, body.name))


@api.delete("/channels/{channelId}", status_code=status.HTTP_204_NO_CONTENT)
def delete_channel(channel_id: ChannelId, user: CurrentUser, c: AppContainer) -> None:
    c.channels.delete(user.id, channel_id)


@api.get("/channels/{channelId}/members")
def channel_members(channel_id: ChannelId, user: CurrentUser, c: AppContainer,
                    limit: Annotated[int, Query(ge=1, le=50)] = 20, cursor: Cursor = None) -> dict:
    page = c.channels.members(user.id, channel_id, cursor, limit)
    return {"items": [UserRefOut.model_validate(ref) for ref in page.items], "nextCursor": page.next_cursor}


@api.post("/channels/{channelId}/members", status_code=status.HTTP_201_CREATED, response_model=UserRefOut)
def add_channel_member(channel_id: ChannelId, body: rq.UserIdIn, user: CurrentUser, response: Response,
                       c: AppContainer) -> UserRefOut:
    ref = c.channels.add_member(user.id, channel_id, body.user_id)
    response.headers["Location"] = f"/api/v1/channels/{channel_id}/members/{ref.id}"
    return UserRefOut.model_validate(ref)


@api.delete("/channels/{channelId}/members/{userId}", status_code=status.HTTP_204_NO_CONTENT)
def remove_channel_member(channel_id: ChannelId, member_id: UserId, user: CurrentUser, c: AppContainer) -> None:
    c.channels.remove_member(user.id, channel_id, member_id)


@api.post("/channels/{channelId}/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_channel(channel_id: ChannelId, user: CurrentUser, c: AppContainer) -> None:
    c.channels.leave(user.id, channel_id)


@api.get("/channels/{channelId}/messages")
def history(channel_id: ChannelId, user: CurrentUser, c: AppContainer,
            around: Annotated[int | None, Query()] = None, limit: Annotated[int, Query(ge=1, le=50)] = 30,
            cursor: Cursor = None) -> dict:
    page = c.messages.history(user.id, channel_id, around, cursor, limit)
    return {"items": [message_out(v) for v in page.items], "prevCursor": page.prev_cursor,
            "nextCursor": page.next_cursor}


@api.post("/channels/{channelId}/messages", status_code=status.HTTP_201_CREATED, response_model=MessageOut)
def send_message(channel_id: ChannelId, body: rq.MessageIn, user: CurrentUser, c: AppContainer) -> JSONResponse:
    view, created = c.messages.send(user.id, channel_id, body.content, body.client_message_id, body.parent_id)
    return JSONResponse(
        to_jsonable(message_out(view)),
        status_code=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        headers={"Location": f"/api/v1/messages/{view.message.id}"} if created else None,
    )


@api.get("/messages/{messageId}", response_model=MessageOut)
def get_message(message_id: MessageId, user: CurrentUser, c: AppContainer) -> MessageOut:
    return message_out(c.messages.get(user.id, message_id))


@api.patch("/messages/{messageId}", response_model=MessageOut)
def edit_message(message_id: MessageId, body: rq.MessageEditIn, user: CurrentUser, c: AppContainer) -> MessageOut:
    return message_out(c.messages.edit(user.id, message_id, body.content))


@api.delete("/messages/{messageId}", response_model=MessageOut)
def delete_message(message_id: MessageId, user: CurrentUser, c: AppContainer) -> MessageOut:
    return message_out(c.messages.delete(user.id, message_id))
