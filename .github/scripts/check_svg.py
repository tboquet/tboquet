"""Accept a downloaded mosaic only if it uses exactly the vocabulary of the site's auto-theme drawing."""

import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Final

SVG: Final[str] = "{http://www.w3.org/2000/svg}"
MAX_SIDE: Final[int] = 2000
INT: Final[re.Pattern[str]] = re.compile(r"\d{1,4}")
CAPTION: Final[re.Pattern[str]] = re.compile(r"[\d,]{1,9} contributions in the last year · GitHub and GitLab")
DAY_TITLE: Final[re.Pattern[str]] = re.compile(r"\d{4}-\d{2}-\d{2}: \d{1,6} GitHub, \d{1,6} GitLab")
LABELS: Final[frozenset[str]] = frozenset(
    "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec Mon Wed Fri Less More".split()
)
FONT: Final[str] = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
# The site's stylesheet, character for character: GitHub's greens, light then dark.
STYLE: Final[str] = (
    ".l0{fill:#ebedf0}.l1{fill:#9be9a8}.l2{fill:#40c463}.l3{fill:#30a14e}.l4{fill:#216e39}"
    ".t{fill:#57606a}"
    "@media (prefers-color-scheme: dark){"
    ".l0{fill:#161b22}.l1{fill:#0e4429}.l2{fill:#006d32}.l3{fill:#26a641}.l4{fill:#39d353}"
    ".t{fill:#8b949e}}"
)
TEXT_ATTRS: Final[dict[str, re.Pattern[str]]] = {
    "x": INT,
    "y": INT,
    "class": re.compile("t"),
    "font-family": re.compile(re.escape(FONT)),
    "font-size": re.compile("10"),
}
RECT_ATTRS: Final[dict[str, re.Pattern[str]]] = {
    "x": INT,
    "y": INT,
    "width": re.compile("11"),
    "height": re.compile("11"),
    "rx": re.compile("2"),
    "class": re.compile("l[0-4]"),
}


def check(raw: str) -> None:
    """Raise ValueError (or ET.ParseError) unless `raw` is a drawing the site could have made."""
    # ElementTree hides prologs, DOCTYPEs, CDATA and entities, so refuse them in the raw text.
    if not raw.startswith("<svg ") or "<?" in raw or "<!" in raw or "&" in raw:
        raise ValueError("only a bare <svg> document is accepted")
    root = ET.fromstring(raw)
    if root.tag != f"{SVG}svg":
        raise ValueError("root is not <svg>")
    _check_root(root)
    children = list(root)
    if [el.tag for el in children[:2]] != [f"{SVG}title", f"{SVG}style"]:
        raise ValueError("expected <title> then <style> first")
    _text_is(children[0], CAPTION)
    if children[1].attrib or list(children[1]) or children[1].text != STYLE:
        raise ValueError("only the site's own stylesheet is accepted")
    for el in children[2:]:
        if el.tag == f"{SVG}text":
            _attrs(el, TEXT_ATTRS)
            if el.text not in LABELS or list(el):
                raise ValueError(f"unexpected label {el.text!r}")
        elif el.tag == f"{SVG}rect":
            _attrs(el, RECT_ATTRS)
            _check_rect_children(el)
        else:
            raise ValueError(f"element {el.tag} is not allowed")
    if any(el.tail and el.tail.strip() for el in root.iter()):
        raise ValueError("unexpected text between elements")


def _check_root(root: ET.Element) -> None:
    if set(root.attrib) != {"width", "height", "viewBox", "role", "aria-label"} or root.get("role") != "img":
        raise ValueError("unexpected attributes on <svg>")
    width, height = root.get("width", ""), root.get("height", "")
    if not (INT.fullmatch(width) and INT.fullmatch(height)):
        raise ValueError("width and height must be whole numbers")
    if int(width) > MAX_SIDE or int(height) > MAX_SIDE or root.get("viewBox") != f"0 0 {width} {height}":
        raise ValueError("unexpected size or viewBox")
    if not CAPTION.fullmatch(root.get("aria-label", "")):
        raise ValueError("unexpected aria-label")
    if root.text and root.text.strip():
        raise ValueError("unexpected text in <svg>")


def _check_rect_children(rect: ET.Element) -> None:
    if rect.text and rect.text.strip():
        raise ValueError("unexpected text in <rect>")
    kids = list(rect)
    if not kids:
        return
    if len(kids) != 1 or kids[0].tag != f"{SVG}title":
        raise ValueError("a <rect> may hold only its day's <title>")
    _text_is(kids[0], DAY_TITLE)


def _text_is(el: ET.Element, pattern: re.Pattern[str]) -> None:
    if el.attrib or list(el) or not pattern.fullmatch(el.text or ""):
        raise ValueError(f"unexpected <{el.tag.removeprefix(SVG)}> text")


def _attrs(el: ET.Element, rules: dict[str, re.Pattern[str]]) -> None:
    for attr, value in el.attrib.items():
        rule = rules.get(attr)
        if rule is None or not rule.fullmatch(value):
            raise ValueError(f"<{el.tag.removeprefix(SVG)} {attr}={value!r}> is not allowed")


if __name__ == "__main__":
    try:
        check(Path(sys.argv[1]).read_text(encoding="utf-8"))
    except (ET.ParseError, ValueError) as exc:
        print(f"::error::mosaic rejected: {exc}")  # a GitHub Actions annotation, read from stdout
        sys.exit(1)
