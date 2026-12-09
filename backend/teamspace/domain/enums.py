from enum import StrEnum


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
