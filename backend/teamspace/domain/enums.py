from enum import StrEnum


class Role(StrEnum):
    OWNER = "OWNER"
    ADMIN = "ADMIN"
    MEMBER = "MEMBER"

    @property
    def is_manager(self) -> bool:
        return self in (Role.OWNER, Role.ADMIN)


class ChannelType(StrEnum):
    PUBLIC = "PUBLIC"
    PRIVATE = "PRIVATE"


class MessageType(StrEnum):
    USER = "USER"
    SYSTEM = "SYSTEM"


class MentionType(StrEnum):
    USER = "USER"
    CHANNEL = "CHANNEL"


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
