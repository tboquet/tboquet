import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from check_svg import check

GOOD = (Path(__file__).parent / "good-mosaic.svg").read_text(encoding="utf-8")
FIRST_RECT = re.search(r"<rect [^>]*>", GOOD)
FIRST_TEXT = re.search(r"<text [^>]*>[^<]*</text>", GOOD)
assert FIRST_RECT and FIRST_TEXT


def test_the_sites_drawing_passes() -> None:
    check(GOOD)


@pytest.mark.parametrize(
    "bad",
    [
        pytest.param(GOOD.replace("<svg ", '<svg onload="alert(1)" ', 1), id="event handler"),
        pytest.param('<?xml version="1.0"?>' + GOOD, id="prolog"),
        pytest.param(GOOD.replace("</title>", "</title><!DOCTYPE x>", 1), id="doctype"),
        pytest.param(GOOD.replace("Less", "&lt;b&gt;", 1), id="entity"),
        pytest.param(GOOD.replace(".t{fill:#57606a}", ".t{fill:url(https://e.x/a)}", 1), id="other stylesheet"),
        pytest.param(GOOD.replace(">Less<", ">Send 1 BTC now<", 1), id="free text"),
        pytest.param(GOOD.replace('font-size="10"', 'font-size="80"', 1), id="big text"),
        pytest.param(GOOD.replace(FIRST_RECT.group(), FIRST_RECT.group().replace('class="l', 'fill-opacity="0" class="l')), id="hidden cell"),
        pytest.param(GOOD.replace(FIRST_RECT.group(), FIRST_RECT.group().replace("<rect ", '<rect style="fill:red" ')), id="style attribute"),
        pytest.param(GOOD.replace("</svg>", '<image href="https://e.x/a.png"/></svg>'), id="image"),
        pytest.param(GOOD.replace("</svg>", '<svg width="1" height="1"/></svg>'), id="nested svg"),
        pytest.param(re.sub(r'height="(\d+)"', 'height="99999"', GOOD, count=1), id="huge"),
        pytest.param(GOOD.replace("GitHub and GitLab</title>", "GitHub and GitLab, call 555</title>", 1), id="caption"),
        pytest.param(GOOD[:-200], id="truncated"),
        pytest.param(GOOD.replace('width="769" height="137" viewBox="0 0 769 137"', 'width="0" height="137" viewBox="0 0 0 137"', 1), id="zero width"),
        pytest.param(GOOD.replace('width="769" height="137" viewBox="0 0 769 137"', 'width="٧٦٩" height="137" viewBox="0 0 ٧٦٩ 137"', 1), id="non-ASCII digits"),
        pytest.param(re.sub(r'<rect [^>]*><title>[^<]*</title></rect>', "", GOOD), id="no days"),
        pytest.param(GOOD.replace(FIRST_RECT.group(), FIRST_RECT.group().replace('width="11" ', "")), id="missing width"),
        pytest.param(GOOD.replace(FIRST_TEXT.group(), FIRST_TEXT.group().replace(' font-size="10"', "")), id="missing font size"),
        pytest.param(GOOD.replace(FIRST_RECT.group(), FIRST_RECT.group().replace('x="', 'x="1', 1)), id="off grid"),
    ],
)
def test_anything_else_is_refused(bad: str) -> None:
    with pytest.raises((ValueError, ET.ParseError)):
        check(bad)
