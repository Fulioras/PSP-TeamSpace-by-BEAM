from dataclasses import dataclass


@dataclass(slots=True)
class Page[T]:
    items: list[T]
    next_cursor: str | None = None
    prev_cursor: str | None = None
