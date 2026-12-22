"""Accept the downloaded mosaic only if it is exactly the kind of drawing the site produces.

The whole document must parse, and every element, attribute and value must be on the allowlist:
an <svg> root holding <title>, <rect> and <text>, with numeric geometry and colour fills. The
auto-theme drawing may also hold one <style> element, which must be exactly the stylesheet the
site writes, and its cells and labels pick colours from it by class.
"""

import re
import sys
import xml.etree.ElementTree as ET

SVG = "{http://www.w3.org/2000/svg}"
NUMBER = re.compile(r"^\d+(\.\d+)?$")
COLOUR = re.compile(r"^(rgb\(\d{1,3}, ?\d{1,3}, ?\d{1,3}\)|#[0-9a-f]{6})$")
SAFE_TEXT = re.compile(r"^[\w ,.:·\-]*$")
FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"
# The only stylesheet accepted: GitHub's contribution greens, light and dark.
STYLE = (
    ".l0{fill:#ebedf0}.l1{fill:#9be9a8}.l2{fill:#40c463}.l3{fill:#30a14e}.l4{fill:#216e39}"
    ".t{fill:#57606a}"
    "@media (prefers-color-scheme: dark){"
    ".l0{fill:#161b22}.l1{fill:#0e4429}.l2{fill:#006d32}.l3{fill:#26a641}.l4{fill:#39d353}"
    ".t{fill:#8b949e}}"
)

ALLOWED = {
    "svg": {"width": NUMBER, "height": NUMBER, "viewBox": re.compile(r"^0 0 \d+ \d+$"),
            "role": re.compile(r"^img$"), "aria-label": SAFE_TEXT},
    "title": {},
    "style": {},
    "rect": {"x": NUMBER, "y": NUMBER, "width": NUMBER, "height": NUMBER, "rx": NUMBER,
             "fill": COLOUR, "fill-opacity": NUMBER, "class": re.compile(r"^l[0-4]$")},
    "text": {"x": NUMBER, "y": NUMBER, "fill": COLOUR, "class": re.compile(r"^t$"),
             "font-size": NUMBER,
             "font-family": re.compile("^" + re.escape(FONT) + "$")},
}


def check(path: str) -> None:
    raw = open(path, encoding="utf-8").read()
    # ElementTree drops processing instructions, DOCTYPEs and comments, so check the raw text:
    # the file must be one bare <svg> element with no prolog, stylesheet link or entity.
    if not raw.startswith("<svg ") or "<?" in raw or "<!" in raw:
        raise ValueError("only a bare <svg> document is accepted")
    root = ET.fromstring(raw)  # raises on truncated or malformed XML
    if root.tag != f"{SVG}svg":
        raise ValueError("root is not <svg>")
    styles = [el for el in root.iter() if el.tag == f"{SVG}style"]
    if len(styles) > 1 or any(el not in list(root) or el.text != STYLE for el in styles):
        raise ValueError("only the site's own stylesheet, once, at the top level")
    for el in root.iter():
        if not el.tag.startswith(SVG):
            raise ValueError(f"foreign element {el.tag}")
        name = el.tag.removeprefix(SVG)
        if name not in ALLOWED:
            raise ValueError(f"element <{name}> is not allowed")
        for attr, value in el.attrib.items():
            rule = ALLOWED[name].get(attr)
            if rule is None or not rule.match(value):
                raise ValueError(f"<{name} {attr}={value!r}> is not allowed")
        if name != "style" and el.text and not SAFE_TEXT.match(el.text.strip()):
            raise ValueError(f"unexpected text in <{name}>")
        if el.tail and el.tail.strip():
            raise ValueError("unexpected text between elements")


if __name__ == "__main__":
    try:
        check(sys.argv[1])
    except (ET.ParseError, ValueError) as exc:
        print(f"::error::mosaic rejected: {exc}")
        sys.exit(1)
