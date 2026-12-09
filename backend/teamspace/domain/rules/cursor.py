import base64
import json
from datetime import datetime
from typing import Any

from ..errors import InvalidCursor


def encode_cursor(*parts: Any) -> str:
    payload = [p.isoformat() if isinstance(p, datetime) else p for p in parts]
    return base64.urlsafe_b64encode(json.dumps(payload).encode()).decode().rstrip("=")


def decode_cursor(cursor: str, *, kinds: tuple[type, ...]) -> tuple[Any, ...]:
    try:
        raw = json.loads(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4)))
        if len(raw) != len(kinds):
            raise ValueError
        return tuple(datetime.fromisoformat(v) if kind is datetime else kind(v) for v, kind in zip(raw, kinds, strict=True))
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise InvalidCursor() from exc
