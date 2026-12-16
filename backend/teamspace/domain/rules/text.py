import re

import regex

from ..entities import TextRange

PREVIEW_LENGTH = 100


def utf16_length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def utf16_range(text: str, start: int, end: int) -> TextRange:
    return TextRange(utf16_length(text[:start]), utf16_length(text[start:end]))


def preview(content: str | None, limit: int = PREVIEW_LENGTH) -> str | None:
    if content is None:
        return None
    flat = re.sub(r"[\r\n]+", " ", content)
    result = ""
    for cluster in regex.findall(r"\X", flat):
        if len(result) + len(cluster) > limit:
            break
        result += cluster
    return result


def highlights(content: str, query: str) -> list[TextRange]:
    return [utf16_range(content, m.start(), m.end()) for m in re.finditer(re.escape(query), content, re.IGNORECASE)]
