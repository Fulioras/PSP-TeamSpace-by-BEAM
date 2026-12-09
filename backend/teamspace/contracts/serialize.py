from collections.abc import Callable
from dataclasses import fields, is_dataclass
from datetime import date, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel
from pydantic.alias_generators import to_camel

from ..domain import entities as e
from . import schemas as s

CONVERTERS: dict[type, Callable[[Any], BaseModel]] = {
    e.MessageView: s.message_out,
    e.Task: s.TaskOut.model_validate,
    e.Channel: s.ChannelOut.model_validate,
    e.UserRef: s.UserRefOut.model_validate,
    e.Pin: s.pin_list_item_out,
    e.PinnedSummary: s.PinnedSummaryOut.model_validate,
    e.NotificationItem: s.NotificationOut.model_validate,
    e.Member: s.member_out,
}


def to_jsonable(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return value.model_dump(mode="json", by_alias=True)
    if type(value) in CONVERTERS:
        return CONVERTERS[type(value)](value).model_dump(mode="json", by_alias=True)
    if isinstance(value, dict):
        return {key: to_jsonable(item) for key, item in value.items()}
    if isinstance(value, list | tuple | set):
        return [to_jsonable(item) for item in value]
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return s.iso_ms(value)
    if isinstance(value, date):
        return value.isoformat()
    if is_dataclass(value):
        return {to_camel(f.name): to_jsonable(getattr(value, f.name)) for f in fields(value)}
    return value
