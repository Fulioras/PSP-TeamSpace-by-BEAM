import pytest

from teamspace.domain.errors import ValidationFailed
from teamspace.domain.rules.names import check_tag
from teamspace.infrastructure.adapters import ProfanityNameFilter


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
