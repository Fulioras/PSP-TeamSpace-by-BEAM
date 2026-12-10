from enum import StrEnum


class Role(StrEnum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    MEMBER = "MEMBER"

    @property
    def is_manager(self) -> bool:
        return self in (Role.OWNER, Role.ADMIN)


class TaskStatus(StrEnum):
    OPEN = "OPEN"
    IN_PROGRESS = "IN_PROGRESS"
    PENDING_REVIEW = "PENDING_REVIEW"
    DONE = "DONE"


class ChannelType(StrEnum):
    PUBLIC = "PUBLIC"
    PRIVATE = "PRIVATE"


class MessageType(StrEnum):
    USER = "USER"
    SYSTEM = "SYSTEM"


class MentionType(StrEnum):
    USER = "USER"
    CHANNEL = "CHANNEL"


class NotificationType(StrEnum):
    MENTION = "MENTION"
    CHANNEL_MENTION = "CHANNEL_MENTION"
    REPLY = "REPLY"
    TASK_ASSIGNED = "TASK_ASSIGNED"
    TASK_STATUS_CHANGED = "TASK_STATUS_CHANGED"


class Availability(StrEnum):
    AVAILABLE = "AVAILABLE"
    BUSY = "BUSY"
    DO_NOT_DISTURB = "DO_NOT_DISTURB"


class DateFormat(StrEnum):
    AUTO = "AUTO"
    DMY = "DMY"
    MDY = "MDY"
    YMD = "YMD"


class TimeFormat(StrEnum):
    AUTO = "AUTO"
    H24 = "H24"
    H12 = "H12"


class TaskChange(StrEnum):
    CREATED = "CREATED"
    EDITED = "EDITED"
    ASSIGNED = "ASSIGNED"
    STATUS_CHANGED = "STATUS_CHANGED"


class DevicePlatform(StrEnum):
    ANDROID = "ANDROID"
    IOS = "IOS"
