#!/usr/bin/env python3
"""Check that the design token file matches the stylesheet it was copied from (LOC-65, slice 5A).

Rules checked:
1. Every colour value in web/src/tokens.css appears in web/src/style.css, and the reverse for
   colours: every colour literal in style.css has a token. Nothing looks different.
2. Every font-size value in tokens.css appears in style.css, and every font-size in style.css has
   a token.
3. Every spacing value in tokens.css appears in style.css, and every padding/margin/gap length in
   style.css has a token.
4. The contrast table in docs/ui-guideline.md matches the token values: each ratio is recomputed
   with the WCAG relative-luminance formula and each result must be pass or fail accordingly.

This check does not verify that style.css reads the tokens; that is slice 5B.

Stdlib only. Exit status 0 when all rules pass, 1 otherwise.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
TOKENS = ROOT / "web" / "src" / "tokens.css"
STYLE = ROOT / "web" / "src" / "style.css"

SPACING_PROPS = {
    "padding", "padding-top", "padding-right", "padding-bottom", "padding-left",
    "margin", "margin-top", "margin-right", "margin-bottom", "margin-left", "gap",
}


def token_values(tokens_css: str):
    """Return (colours, font_sizes, spacing) declared in the :root block."""
    colours, sizes, spacing = set(), set(), set()
    for name, value in re.findall(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", tokens_css):
        value = value.strip()
        if name.startswith("--color-") and re.fullmatch(r"#[0-9a-fA-F]{3,8}", value):
            colours.add(value.lower())
        elif name.startswith("--font-size-"):
            sizes.add(value)
        elif name.startswith("--space-"):
            spacing.add(value)
    return colours, sizes, spacing


def style_values(style_css: str):
    colours = {c.lower() for c in re.findall(r"#[0-9a-fA-F]{3,8}\b", style_css)}
    sizes = set(re.findall(r"font-size:\s*(\d+(?:\.\d+)?px)", style_css))
    sizes |= set(re.findall(r"font:\s*(?:[\w-]+\s+)*?(\d+px)", style_css))
    spacing = set()
    for prop, value in re.findall(r"([a-z-]+)\s*:\s*([^;{}]+)", style_css):
        if prop in SPACING_PROPS:
            spacing |= {f"{n}px" for n in re.findall(r"(?<![\w.#-])(\d+(?:\.\d+)?)px", value)}
    return colours, sizes, spacing


DOC = ROOT / "docs" / "ui-guideline.md"


def relative_luminance(hex_colour: str) -> float:
    h = hex_colour.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    channels = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = channels
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((relative_luminance(a), relative_luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def colour_tokens(tokens_css: str):
    return {
        name: value.strip().lower()
        for name, value in re.findall(r"(--color-[a-z0-9-]+)\s*:\s*([^;]+);", tokens_css)
        if re.fullmatch(r"#[0-9a-fA-F]{3,6}", value.strip())
    }


def check_contrast_table(doc_md: str, tokens_css: str):
    """Return a list of failure messages for the contrast table in the guideline."""
    block = re.search(r"<!-- contrast-pairs:start -->(.*?)<!-- contrast-pairs:end -->", doc_md, re.S)
    if not block:
        return ["docs/ui-guideline.md has no contrast-pairs block"]
    colours = colour_tokens(tokens_css)
    failures, rows = [], 0
    for line in block.group(1).splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 6 or not cells[1].startswith("`--color-"):
            continue  # header, separator, or a non-data line
        rows += 1
        name, fg_tok, bg_tok, minimum, stated, result = cells
        fg_tok, bg_tok = fg_tok.strip("`"), bg_tok.strip("`")
        if fg_tok not in colours or bg_tok not in colours:
            failures.append(f"contrast row '{name}' uses a token missing from tokens.css")
            continue
        ratio = contrast(colours[fg_tok], colours[bg_tok])
        need = float(minimum)
        if f"{ratio:.2f}" != stated:
            failures.append(f"contrast row '{name}' states {stated}, tokens give {ratio:.2f}")
        expected = "pass" if ratio >= need else "fail"
        if result != expected:
            failures.append(f"contrast row '{name}' says {result}, tokens give {expected}")
    if rows == 0:
        failures.append("contrast-pairs block has no data rows")
    return failures


def main() -> int:
    tokens_css = TOKENS.read_text(encoding="utf-8")
    style_css = STYLE.read_text(encoding="utf-8")
    t_col, t_size, t_space = token_values(tokens_css)
    s_col, s_size, s_space = style_values(style_css)
    failures = []

    # Token values must exist in the stylesheet.
    for label, tokens, literals in (
        ("colour", t_col, s_col),
        ("font size", t_size, s_size),
        ("spacing", t_space, s_space),
    ):
        for value in sorted(tokens - literals):
            failures.append(f"token {label} {value} does not appear in style.css")

    # Every stylesheet literal must have a token.
    for label, literals, tokens in (
        ("colour", s_col, t_col),
        ("font size", s_size, t_size),
        ("spacing", s_space, t_space),
    ):
        for value in sorted(literals - tokens):
            failures.append(f"style.css {label} {value} has no token in tokens.css")

    failures += check_contrast_table(DOC.read_text(encoding="utf-8"), tokens_css)

    if failures:
        print("UI token check failed:")
        for line in failures:
            print(f"  - {line}")
        return 1

    print(
        f"UI token check passed: {len(t_col)} colours, {len(t_size)} font sizes, "
        f"{len(t_space)} spacing values match web/src/style.css; contrast table verified."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
