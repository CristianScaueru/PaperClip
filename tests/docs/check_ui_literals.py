#!/usr/bin/env python3
"""Lint: no hard-coded colour, font size or spacing outside the token file (LOC-72, slice 5B).

Rule R-TOK-01 in docs/ui-guideline.md. Every file under web/src/ is scanned except
web/src/tokens.css, the one place where these values may be written. Checked:

- colour: hex colours (#rgb, #rrggbb, #rrggbbaa), rgb()/rgba()/hsl()/hsla()/oklch() and similar
  functions, and the keywords white and black (as values, not as part of a name such as
  white-space);
- font size: a px, rem, em or pt length in a font-size or font declaration (CSS), or in a fontSize
  property (TypeScript);
- spacing: a px, rem, em or pt length in a padding, margin, gap, row-gap or column-gap declaration
  (CSS) or property (TypeScript).

Also flagged, because style-src 'self' forbids it (R-CMP-03): a React style prop and a <style>
element in TypeScript.

Not covered (no token rule in the guideline): border widths, radii, widths, heights, letter
spacing and transforms. Those are tokenised where a token exists, and the rest stay literal.

Stdlib only. Usage:
  python3 -I tests/docs/check_ui_literals.py             # lint the repository
  python3 -I tests/docs/check_ui_literals.py --self-test  # each injected violation must be found
Exit status 0 when clean, 1 otherwise.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "web" / "src"
TOKENS = SRC / "tokens.css"

COLOUR_FUNCS = r"(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\("
LENGTH = r"(?<![\w.#-])\d*\.?\d+(?:px|rem|em|pt)\b"
CSS_DECL = re.compile(r"(?<=[;{])\s*([a-zA-Z-]+)\s*:\s*([^;{}]+)(?=[;}])")
CSS_SPACING = {"padding", "margin", "gap", "row-gap", "column-gap"}
TS_SPACING = r"(?:padding|margin|gap|rowGap|columnGap)\w*"


def strip_css_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


def css_findings(path: str, css: str):
    found = []
    css = strip_css_comments(css)
    # Colours anywhere in a declaration value, or as a bare keyword.
    for m in CSS_DECL.finditer(css):
        prop, value = m.group(1).lower(), m.group(2)
        line = css.count("\n", 0, m.start()) + 1
        if re.search(r"#[0-9a-fA-F]{3,8}\b", value) or re.search(COLOUR_FUNCS, value, re.I) \
                or re.search(r"(?<![\w-])(white|black)(?![\w-])", value, re.I):
            found.append((path, line, "colour", f"{prop}: {value.strip()}"))
        if prop == "font-size" or prop == "font":
            if re.search(LENGTH, value):
                found.append((path, line, "font size", f"{prop}: {value.strip()}"))
        if (prop in CSS_SPACING or re.match(r"(?:padding|margin)-", prop)) and re.search(LENGTH, value):
            found.append((path, line, "spacing", f"{prop}: {value.strip()}"))
    return found


def ts_findings(path: str, source: str):
    found = []
    lines = source.splitlines()
    for lineno, line in enumerate(lines, 1):
        code = line.split("//", 1)[0]  # comments are not values
        if re.search(r"""['"`][^'"`\n]*#[0-9a-fA-F]{3,8}\b[^'"`\n]*['"`]""", code) \
                or re.search(r"""['"`][^'"`\n]*""" + COLOUR_FUNCS, code, re.I):
            found.append((path, lineno, "colour", code.strip()))
        if re.search(r"\bfontSize\s*:", code):
            found.append((path, lineno, "font size", code.strip()))
        if re.search(r"\b" + TS_SPACING + r"\s*:\s*['\"`]?\d", code):
            found.append((path, lineno, "spacing", code.strip()))
        if re.search(r"\bstyle\s*=\s*\{", code) or re.search(r"<style[\s>]", code):
            found.append((path, lineno, "inline style", code.strip()))
    return found


def scan(files):
    findings = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        rel = path.relative_to(ROOT).as_posix()
        if path.suffix == ".css":
            findings += css_findings(rel, text)
        else:
            findings += ts_findings(rel, text)
    return findings


def source_files():
    return sorted(
        p for p in SRC.rglob("*")
        if p.is_file() and p.suffix in {".css", ".ts", ".tsx"} and p != TOKENS
    )


SELF_TESTS = {
    "hex colour in CSS": ("x.css", "a{color:#253c37}", "colour"),
    "short hex colour in CSS": ("x.css", "a{outline:3px solid #fff}", "colour"),
    "rgb colour in CSS": ("x.css", "a{color:rgba(0,0,0,.5)}", "colour"),
    "white keyword in CSS": ("x.css", "button{background:white}", "colour"),
    "px font size in CSS": ("x.css", "h1{font-size:34px}", "font size"),
    "px font shorthand in CSS": ("x.css", "h1{font:30px Georgia,serif}", "font size"),
    "px padding in CSS": ("x.css", "main{padding:38px 42px}", "spacing"),
    "px margin in CSS": ("x.css", "h1{margin:4px 0 0}", "spacing"),
    "px gap in CSS": ("x.css", ".a{display:flex;gap:6px}", "spacing"),
    "px margin-top in CSS": ("x.css", ".a{margin-top:4px}", "spacing"),
    "hex colour in TSX": ("x.tsx", "const c = '#245b4b';", "colour"),
    "fontSize in TSX": ("x.tsx", "const s = { fontSize: 14 };", "font size"),
    "padding in TSX": ("x.tsx", "const s = { padding: '8px' };", "spacing"),
    "style prop in TSX": ("x.tsx", "<p style={{ margin: 0 }}>x</p>", "inline style"),
}

OK_CASES = {
    "var() use": ("x.css", "a{color:var(--color-text);padding:var(--space-8)}"),
    "zero length": ("x.css", "a{margin:0;padding:0 var(--space-4)}"),
    "white-space property": ("x.css", ".c{white-space:pre-wrap}"),
    "border width not in scope": ("x.css", "a{border:1px solid var(--color-border-control)}"),
    "hash in a TS comment": ("x.tsx", "// uses #245b4b in the old design\nconst a = 1;"),
    "hash as href": ("x.tsx", "const h = <a href=\"#main\">x</a>;"),
}


def self_test() -> int:
    failures = []
    for name, (fname, text, want) in SELF_TESTS.items():
        found = css_findings(fname, text) if fname.endswith(".css") else ts_findings(fname, text)
        kinds = {kind for _, _, kind, _ in found}
        if want not in kinds:
            failures.append(f"self-test '{name}' was not detected (found {sorted(kinds)})")
    for name, (fname, text) in OK_CASES.items():
        found = css_findings(fname, text) if fname.endswith(".css") else ts_findings(fname, text)
        if found:
            failures.append(f"self-test '{name}' was flagged wrongly: {found}")
    if failures:
        print("UI literal lint self-test failed:")
        for f in failures:
            print(f"  - {f}")
        return 1
    print(f"UI literal lint self-test passed: {len(SELF_TESTS)} violations detected, {len(OK_CASES)} clean cases passed.")
    return 0


def main() -> int:
    if "--self-test" in sys.argv:
        return self_test()
    files = source_files()
    findings = scan(files)
    if findings:
        print("UI literal lint failed: hard-coded values outside web/src/tokens.css (R-TOK-01, R-CMP-03):")
        for path, line, kind, text in findings:
            print(f"  - {path}:{line}: {kind}: {text}")
        return 1
    print(f"UI literal lint passed: {len(files)} files in web/src checked; no colour, font size or spacing literal outside tokens.css.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
