import unicodedata

import regex

from ..errors import ValidationFailed

VARIATION_SELECTOR = "️"
KEYCAP = "⃣"
EMOJI_START = regex.compile(r"^(?:\p{Extended_Pictographic}|\p{Regional_Indicator}|[0-9#*]️?⃣)")
TEXT_DEFAULT = regex.compile(r"^\P{Emoji_Presentation}$")


def normalize_emoji(raw: str) -> str:
    value = unicodedata.normalize("NFC", raw.strip())
    if value.endswith(KEYCAP) and not value.endswith(VARIATION_SELECTOR + KEYCAP):
        value = value[:-1] + VARIATION_SELECTOR + KEYCAP
    if TEXT_DEFAULT.match(value):
        value += VARIATION_SELECTOR
    if len(value) > 32 or len(regex.findall(r"\X", value)) != 1 or not EMOJI_START.match(value):
        raise ValidationFailed("emoji", "Must be exactly one emoji.")
    return value
