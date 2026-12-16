import re
import unicodedata
from typing import Protocol

from ..errors import ValidationFailed

TAG_PATTERN = re.compile(r"^(?!\.)(?!.*\.\.)[a-z0-9_.]{3,32}(?<!\.)$")
RESERVED_TAGS = frozenset({"channel", "here", "everyone", "admin", "system"})
FORBIDDEN_CATEGORIES = frozenset({"Cc", "Zl", "Zp"})


class NameFilter(Protocol):
    def is_allowed(self, name: str) -> bool: ...


def normalize_tag(tag: str) -> str:
    return tag.strip().lower()


def is_valid_tag_format(tag: str) -> bool:
    return bool(TAG_PATTERN.fullmatch(tag))


def check_tag(tag: str, names: NameFilter) -> None:
    if not is_valid_tag_format(tag):
        raise ValidationFailed("tag", "Use 3-32 characters: a-z, 0-9, _ and . (no period at the start or end, no two in a row).")
    if tag in RESERVED_TAGS:
        raise ValidationFailed("tag", "This tag is reserved.")
    if not names.is_allowed(tag):
        raise ValidationFailed("tag", "Name is not allowed")


def clean_display_name(display_name: str, names: NameFilter) -> str:
    value = display_name.strip()
    if not 1 <= len(value) <= 32:
        raise ValidationFailed("displayName", "Must be 1-32 characters.")
    if any(unicodedata.category(char) in FORBIDDEN_CATEGORIES for char in value):
        raise ValidationFailed("displayName", "Line breaks and control characters are not allowed.")
    if not names.is_allowed(value):
        raise ValidationFailed("displayName", "Name is not allowed")
    return value
