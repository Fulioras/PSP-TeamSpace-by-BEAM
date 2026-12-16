import re
from collections import defaultdict
from dataclasses import dataclass, field

from ..entities import TextRange
from .text import utf16_range

MENTION_TOKEN = re.compile(r"(?<!\S)@([A-Za-z0-9_.]+)")
CHANNEL_TAG = "channel"


@dataclass(slots=True)
class ParsedMentions:
    tags: dict[str, list[TextRange]] = field(default_factory=dict)
    channel: list[TextRange] = field(default_factory=list)


def parse_mentions(content: str) -> ParsedMentions:
    found: dict[str, list[TextRange]] = defaultdict(list)
    for match in MENTION_TOKEN.finditer(content):
        tag = match.group(1).rstrip(".")
        if not 3 <= len(tag) <= 32:
            continue
        found[tag.lower()].append(utf16_range(content, match.start(), match.start(1) + len(tag)))
    channel = found.pop(CHANNEL_TAG, [])
    return ParsedMentions(tags=dict(found), channel=channel)
