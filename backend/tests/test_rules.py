import pytest

from teamspace.domain.errors import ValidationFailed
from teamspace.domain.rules.emoji import normalize_emoji
from teamspace.domain.rules.invites import ALPHABET, generate_code, normalize_code
from teamspace.domain.rules.mentions import parse_mentions
from teamspace.domain.rules.names import check_tag
from teamspace.domain.rules.text import highlights, preview
from teamspace.infrastructure.adapters import ProfanityNameFilter


def test_invite_codes_use_31_symbols():
    assert len(ALPHABET) == 31 and not set("01OIL") & set(ALPHABET)
    assert len(generate_code()) == 8
    assert normalize_code(" k7q2-m9xa ") == "K7Q2M9XA"


@pytest.mark.parametrize("tag", ["ab", ".abc", "abc.", "a..b", "Abc", "a-b"])
def test_invalid_tags(tag):
    with pytest.raises(ValidationFailed):
        check_tag(tag, ProfanityNameFilter([]))


def test_reserved_and_blocked_names():
    with pytest.raises(ValidationFailed):
        check_tag("channel", ProfanityNameFilter([]))
    names = ProfanityNameFilter(["badword"])
    assert not names.is_allowed("xx_b4dw0rd_xx")
    assert names.is_allowed("pijus_c")


def test_mentions_use_utf16_ranges():
    parsed = parse_mentions("😀 @rokas. hi @Pijus_c and @channel, not a@b")
    assert parsed.tags["rokas"][0].start == 3 and parsed.tags["rokas"][0].length == 6
    assert parsed.tags["pijus_c"][0].length == 8
    assert parsed.channel[0].length == 8
    assert "b" not in parsed.tags


def test_emoji_normalization():
    assert normalize_emoji("❤") == normalize_emoji("❤️")
    assert normalize_emoji("👍") == "👍"
    with pytest.raises(ValidationFailed):
        normalize_emoji("👍👍")
    with pytest.raises(ValidationFailed):
        normalize_emoji("a")


def test_preview_and_highlights():
    assert preview("a\nb") == "a b"
    assert len(preview("x" * 150)) == 100
    assert [(h.start, h.length) for h in highlights("ąb AB ab", "ab")] == [(3, 2), (6, 2)]
