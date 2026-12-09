from typing import Annotated
from urllib.parse import quote

from fastapi import Query, Response, status
from fastapi.responses import JSONResponse

from ...contracts.schemas import (
    NotificationOut,
    NotificationReadOut,
    PinOut,
    ReactionsResultOut,
    ReadPositionOut,
    UnreadChannelOut,
    UserRefOut,
    pin_list_item_out,
    search_result_out,
    user_ref_out,
)
from ...contracts.serialize import to_jsonable
from ...domain import errors
from .. import requests as rq
from ..deps import AppContainer, CurrentUser, Cursor, Limit
from ..params import ChannelId, Emoji, MessageId, NotificationId, TeamId
from ..routing import router

api = router("Replies, reactions, pins, notifications, search")


@api.post("/messages/{messageId}/reactions", status_code=status.HTTP_201_CREATED, response_model=ReactionsResultOut)
def add_reaction(message_id: MessageId, body: rq.EmojiIn, user: CurrentUser, c: AppContainer) -> JSONResponse:
    reactions = c.reactions.add(user.id, message_id, body.emoji)
    result = ReactionsResultOut(message_id=message_id, reactions=reactions)
    emoji = quote(body.emoji)
    return JSONResponse(to_jsonable(result), status_code=status.HTTP_201_CREATED,
                        headers={"Location": f"/api/v1/messages/{message_id}/reactions/{emoji}"})


@api.delete("/messages/{messageId}/reactions/{emoji}", response_model=ReactionsResultOut)
def remove_reaction(message_id: MessageId, emoji: Emoji, user: CurrentUser, c: AppContainer) -> ReactionsResultOut:
    return ReactionsResultOut(message_id=message_id, reactions=c.reactions.remove(user.id, message_id, emoji))


@api.get("/messages/{messageId}/reactions/{emoji}/users")
def reaction_users(message_id: MessageId, emoji: Emoji, user: CurrentUser, c: AppContainer, limit: Limit = 20,
                   cursor: Cursor = None) -> dict:
    page = c.reactions.users(user.id, message_id, emoji, cursor, limit)
    return {"items": [UserRefOut.model_validate(ref) for ref in page.items], "nextCursor": page.next_cursor}


@api.get("/channels/{channelId}/pins")
def list_pins(channel_id: ChannelId, user: CurrentUser, c: AppContainer, limit: Limit = 20,
              cursor: Cursor = None) -> dict:
    page, count = c.pins.list(user.id, channel_id, cursor, limit)
    return {"items": [pin_list_item_out(p) for p in page.items], "nextCursor": page.next_cursor, "pinnedCount": count}


@api.post("/channels/{channelId}/pins", status_code=status.HTTP_201_CREATED, response_model=PinOut)
def pin_message(channel_id: ChannelId, body: rq.PinIn, user: CurrentUser, response: Response,
                c: AppContainer) -> PinOut:
    pin = c.pins.pin(user.id, channel_id, body.message_id)
    response.headers["Location"] = f"/api/v1/channels/{channel_id}/pins/{body.message_id}"
    return PinOut(message_id=pin.message.id, channel_id=pin.channel_id, pinned_by=user_ref_out(pin.pinned_by),
                  pinned_at=pin.pinned_at)


@api.delete("/channels/{channelId}/pins/{messageId}", status_code=status.HTTP_204_NO_CONTENT)
def unpin_message(channel_id: ChannelId, message_id: MessageId, user: CurrentUser, c: AppContainer) -> None:
    c.pins.unpin(user.id, channel_id, message_id)


@api.get("/channels/{channelId}/mention-suggestions")
def mention_suggestions(channel_id: ChannelId, q: Annotated[str, Query(min_length=3, max_length=32)],
                        user: CurrentUser, c: AppContainer) -> dict:
    refs, can_mention_channel = c.mentions.suggestions(user.id, channel_id, q)
    return {"items": [UserRefOut.model_validate(r) for r in refs], "canMentionChannel": can_mention_channel}


@api.get("/teams/{teamId}/notifications")
def list_notifications(team_id: TeamId, user: CurrentUser, c: AppContainer,
                       unread_only: Annotated[bool, Query(alias="unreadOnly")] = False, limit: Limit = 20,
                       cursor: Cursor = None) -> dict:
    page, unread = c.notifications.list(user.id, team_id, unread_only, cursor, limit)
    return {"items": [NotificationOut.model_validate(n) for n in page.items], "nextCursor": page.next_cursor,
            "unreadCount": unread}


@api.patch("/notifications/{notificationId}", response_model=NotificationReadOut)
def read_notification(notification_id: NotificationId, body: rq.NotificationReadIn, user: CurrentUser,
                      c: AppContainer) -> NotificationReadOut:
    if not body.is_read:
        raise errors.ValidationFailed("isRead", "Only true is allowed.")
    item = c.notifications.mark_read(user.id, notification_id)
    return NotificationReadOut(id=item.id, is_read=item.is_read, read_at=item.read_at)


@api.post("/teams/{teamId}/notifications/read-all")
def read_all_notifications(team_id: TeamId, user: CurrentUser, c: AppContainer) -> dict[str, int]:
    return {"updatedCount": c.notifications.mark_all_read(user.id, team_id)}


@api.get("/teams/{teamId}/unread")
def unread(team_id: TeamId, user: CurrentUser, c: AppContainer) -> dict[str, list[UnreadChannelOut]]:
    return {"channels": [UnreadChannelOut.model_validate(u) for u in c.read_states.unread(user.id, team_id)]}


@api.patch("/channels/{channelId}/read-state", response_model=ReadPositionOut)
def move_read_state(channel_id: ChannelId, body: rq.ReadStateIn, user: CurrentUser, c: AppContainer) -> ReadPositionOut:
    return ReadPositionOut.model_validate(c.read_states.move(user.id, channel_id, body.last_read_message_id))


@api.get("/teams/{teamId}/messages/search")
def search(team_id: TeamId, q: Annotated[str, Query(min_length=2, max_length=100)], user: CurrentUser,
           c: AppContainer, channel_id: Annotated[int | None, Query(alias="channelId")] = None, limit: Limit = 20,
           cursor: Cursor = None) -> dict:
    page = c.search.search(user.id, team_id, q, channel_id, cursor, limit)
    return {"items": [search_result_out(hit) for hit in page.items], "nextCursor": page.next_cursor}
