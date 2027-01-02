#!/usr/bin/env python3
"""Check the design token file and the guideline's contrast table (LOC-65 slice 5A; LOC-72 slice 5B).

Rules checked:
1. Every var(--name) used in a web/src stylesheet is declared in web/src/tokens.css. A stylesheet
   that reads an undeclared token would silently fall back to nothing.
2. The contrast table in docs/ui-guideline.md matches the token values: each ratio is recomputed
   with the WCAG relative-luminance formula and each result must be pass or fail accordingly.

Hard-coded colour, font size and spacing values outside tokens.css are checked by
tests/docs/check_ui_literals.py (R-TOK-01).

Stdlib only. Exit status 0 when all rules pass, 1 otherwise.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "web" / "src"
TOKENS = SRC / "tokens.css"
DOC = ROOT / "docs" / "ui-guideline.md"


def declared_tokens(tokens_css: str):
    return {name: value.strip() for name, value in re.findall(r"(--[a-z0-9-]+)\s*:\s*([^;]+);", tokens_css)}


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


def check_references(tokens: dict):
    """Every var(--name) in a web/src stylesheet must be a declared token."""
    failures = []
    for css in sorted(SRC.rglob("*.css")):
        if css == TOKENS:
            continue
        for name in sorted(set(re.findall(r"var\((--[a-z0-9-]+)\)", css.read_text(encoding="utf-8")))):
            if name not in tokens:
                failures.append(f"{css.relative_to(ROOT).as_posix()} uses {name}, which tokens.css does not declare")
    return failures


def main() -> int:
    tokens_css = TOKENS.read_text(encoding="utf-8")
    tokens = declared_tokens(tokens_css)
    failures = check_references(tokens)
    failures += check_contrast_table(DOC.read_text(encoding="utf-8"), tokens_css)

    if failures:
        print("UI token check failed:")
        for line in failures:
            print(f"  - {line}")
        return 1

    colours = colour_tokens(tokens_css)
    print(
        f"UI token check passed: {len(tokens)} tokens declared, {len(colours)} colours; every var() in web/src "
        "stylesheets is declared; contrast table verified."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
