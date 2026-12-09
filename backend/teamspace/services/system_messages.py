from __future__ import annotations

from ..domain.entities import Message, MessageView
from ..domain.enums import MessageType
from ..domain.groups import channel_group
from ..domain.ports import ChannelRepository, Clock, EventPublisher, MessageRepository


class SystemMessageService:
    def __init__(self, channels: ChannelRepository, messages: MessageRepository, events: EventPublisher,
                 clock: Clock) -> None:
        self._channels = channels
        self._messages = messages
        self._events = events
        self._clock = clock

    def post(self, team_id: int, text: str) -> Message:
        general = self._channels.general(team_id)
        message = self._messages.add(Message(
            id=None, channel_id=general.id, type=MessageType.SYSTEM, author=None, content=text,
            created_at=self._clock.now(),
        ))
        self._events.event(channel_group(general.id), "message.created", {
            "channelId": general.id, "message": MessageView(message), "clientMessageId": None,
        })
        return message
