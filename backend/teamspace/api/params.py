from typing import Annotated

from fastapi import Path

TeamId = Annotated[int, Path(alias="teamId", gt=0)]
UserId = Annotated[int, Path(alias="userId", gt=0)]
InviteId = Annotated[int, Path(alias="inviteId", gt=0)]
TaskId = Annotated[int, Path(alias="taskId", gt=0)]
ChannelId = Annotated[int, Path(alias="channelId", gt=0)]
MessageId = Annotated[int, Path(alias="messageId", gt=0)]
NotificationId = Annotated[int, Path(alias="notificationId", gt=0)]
Emoji = Annotated[str, Path(alias="emoji")]
DeviceId = Annotated[int, Path(alias="deviceId", gt=0)]
