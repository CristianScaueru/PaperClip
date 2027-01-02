# UI guideline

**Status:** adopted on 2027-01-02 (slice 5A of feature 5, [decision 0003](decisions/0003-follow-on-features.md)). Slice 5A wrote the rules and the token file. Slice 5B (LOC-72) moved `web/src/style.css` and `web/src/view.css` onto the tokens and added the lint rule; no value changed, so the look is the same. Failing rows in the [gap register](#12-gap-register-found-in-5a-not-fixed) are left as they are so the current look does not change.

Slice 5C (LOC-78) applied the tokens and rules to every screen and dialog, fixed the gap register rows G11 and G12, and added the automated accessibility scan. The colour token values in section 12 (G1 to G10) changed to meet the contrast rules. Those changes need approval under R-TOK-04 before merge; see section 14.

Rule IDs (`R-…`) are checkable statements. A reviewer can confirm each one from the code, the token file or the check named in its section.

## 1. Adopted system

- **R-SYS-01** The design system is PaperClip's own written system that describes the current look. It is not a named external system. No visual redesign is part of it.
- **R-SYS-02** The accessibility standard is WCAG 2.2 Level AA.
- **R-SYS-03** Shared components follow Atomic Design under `web/src/components/`: `atoms/`, then `molecules/`, then `organisms/`. Feature code lives above them in `web/src/features/<feature>/` (dialogs, editor, folders, navigation, notes). `web/src/App.tsx` composes the two.
- **R-SYS-04** No component library may inject styles at runtime. The content security header `style-src 'self'` (`api/app.py`) forbids that. The header is not changed by this guideline (criterion 7).

## 2. Design tokens

The token file is `web/src/tokens.css`. It is the single source for colours, type sizes, font families, font weights, spacing, radii and focus widths.

- **R-TOK-01** A colour, font size or spacing value in web styles or components comes from a token. A literal value outside `tokens.css` is a failure. *Enforced in CI by `tests/docs/check_ui_literals.py` (slice 5B).*
- **R-TOK-02** A new value is added to `tokens.css` first, then used. Do not add a one-off value to fix one screen.
- **R-TOK-03** Colour tokens are named by role (for example `--color-text-muted`). Spacing tokens are named by their px value (for example `--space-12`), as used in `style.css`. Slice 5B did not consolidate spacing; the values are unchanged.
- **R-TOK-04** Changing a token value changes the look. Such a change is listed in the pull request and follows R-CMP-04.
- **R-TOK-05** Every `var(--name)` in a `web/src` stylesheet names a token declared in `tokens.css`, and the contrast table below matches the token values. Check: `python3 -I tests/docs/check_ui_tokens.py`. Literal values are checked by `python3 -I tests/docs/check_ui_literals.py` (R-TOK-01).

## 3. Colour and contrast

- **R-COL-01** Text must reach at least 4.5:1 against the colour behind it. Large text (at least 24px, or at least 18.66px and bold) needs 3:1. WCAG 1.4.3.
- **R-COL-02** A non-text part needed to identify a control (an input border, a focus indicator, an icon that carries meaning) needs 3:1 against adjacent colours. WCAG 1.4.11.
- **R-COL-03** State is never shown by colour alone. Selected and current items also change weight, text or a border. For example, `aria-current` marks the current page and the current folder, and the selected note has a border as well as a background.
- **R-COL-04** Disabled controls are exempt from the contrast rules (WCAG 1.4.3 exception for inactive components). The current disabled style is `opacity: .5`.
- **R-COL-05** Purely decorative glyphs (such as the empty-state icon) are exempt. Their meaning is also given in text.

The contrast table below is computed from the token values by `tests/docs/check_ui_tokens.py` (WCAG relative luminance). The check fails when a stated ratio or result does not match the tokens.

<!-- contrast-pairs:start -->
| Pair | Text or component token | Background token | Minimum | Ratio | Result |
| --- | --- | --- | --- | --- | --- |
| Body text on page | `--color-text` | `--color-page` | 4.5 | 11.06 | pass |
| Body text on sidebar | `--color-text` | `--color-sidebar` | 4.5 | 10.39 | pass |
| Primary button label | `--color-surface` | `--color-accent` | 4.5 | 7.86 | pass |
| Primary button label, hover | `--color-surface` | `--color-accent-hover` | 4.5 | 10.69 | pass |
| Link on page | `--color-link` | `--color-page` | 4.5 | 5.95 | pass |
| Focus indicator on white | `--color-focus` | `--color-surface` | 3 | 3.44 | pass |
| Focus indicator on page | `--color-focus` | `--color-page` | 3 | 3.22 | pass |
| Muted label on sidebar | `--color-text-muted` | `--color-sidebar` | 4.5 | 5.08 | pass |
| Muted label on page | `--color-text-muted` | `--color-page` | 4.5 | 5.40 | pass |
| Subtle text on white | `--color-text-subtle` | `--color-surface` | 4.5 | 5.71 | pass |
| Note card metadata on white | `--color-text-meta` | `--color-surface` | 4.5 | 5.75 | pass |
| Note card excerpt on white | `--color-text-excerpt` | `--color-surface` | 4.5 | 5.71 | pass |
| Note card excerpt on selected card | `--color-text-excerpt` | `--color-selected-card` | 4.5 | 5.19 | pass |
| Editor metadata on white | `--color-text-secondary` | `--color-surface` | 4.5 | 5.73 | pass |
| Back link on white | `--color-text-back` | `--color-surface` | 4.5 | 5.72 | pass |
| Empty-state text on page | `--color-text-empty` | `--color-page` | 4.5 | 5.37 | pass |
| Heading on page | `--color-text-heading` | `--color-page` | 4.5 | 8.48 | pass |
| Blockquote text on white | `--color-text-quote` | `--color-surface` | 4.5 | 4.97 | pass |
| Danger text on white | `--color-text-danger` | `--color-surface` | 4.5 | 6.31 | pass |
| Error text on error surface | `--color-text-error` | `--color-error-surface` | 4.5 | 6.80 | pass |
| Selected navigation label | `--color-text` | `--color-selected` | 4.5 | 9.31 | pass |
| Notice text | `--color-text` | `--color-selected-soft` | 4.5 | 10.11 | pass |
| Dialog text | `--color-text` | `--color-surface` | 4.5 | 11.80 | pass |
| Conflict panel text | `--color-text` | `--color-warning-surface` | 4.5 | 11.07 | pass |
| Input border on white | `--color-border-control` | `--color-surface` | 3 | 3.42 | pass |
| Primary button boundary on page | `--color-accent` | `--color-page` | 3 | 7.37 | pass |
<!-- contrast-pairs:end -->

## 4. Type

- **R-TYP-01** Font families, sizes and weights come from the type tokens.
- **R-TYP-02** Text that carries meaning (messages, errors, button labels, field labels) is at least 12px. The 10px and 11px sizes are for uppercase eyebrow labels and metadata only. *Fixed in 5C (G12): field labels and the "Delete note" button are 12px.*
- **R-TYP-03** Text keeps working at 200% browser zoom without loss of content. Sizes are in px; layout must reflow rather than clip. WCAG 1.4.4. Slice 5D verifies this.

## 5. Spacing, breakpoints and layout

- **R-SPC-01** Padding, margin and gap lengths come from the spacing tokens.
- **R-SPC-02** Media queries use only these breakpoints. They cannot read custom properties, so the values are fixed here:

  | Name | Width | Current use |
  | --- | --- | --- |
  | Wide | 1400px and up | larger page padding; editor beside the list |
  | Narrow | 1100px and down | single-column writing area; tabs for edit and preview |
  | Phone | 720px and down | stacked sidebar and navigation; one-column list and editor |

- **R-LAY-01** The layout is usable at 360, 768 and 1280 CSS px with no horizontal scrolling of the page (criterion 6). Content reflows at 320px (WCAG 1.4.10). Slice 5D verifies this in a browser.

## 6. Controls

- **R-CTL-01** Every interactive target is at least 24 × 24 CSS px, or the spacing exception of WCAG 2.5.8 applies. *Fixed in 5C (G11): the scan checks the rendered target size (WCAG 2.5.8); icon-only buttons in the folder list, section labels, list heading and notice have a 24px minimum (`--size-target-min`).*
- **R-CTL-02** Every button has a visible text label, or an accessible name. Icon-only buttons use `IconButton` (`web/src/components/atoms/Button.tsx`), which requires `label`. Symbols such as ×, ✎ and ＋ are never announced alone.
- **R-CTL-03** Controls have these states, and each state is visible without colour alone:
  - **Default:** border from `--color-border-control`, surface `--color-surface`.
  - **Hover:** background `--color-hover`.
  - **Focus (`:focus-visible`):** outline `--focus-ring-width` in `--color-focus`, offset `--focus-ring-offset`.
  - **Disabled:** `opacity: .5`, and the `disabled` attribute is set so the control cannot be activated.
  - **Busy:** the text changes to say work is in progress (for example "Working…"), and the control is disabled.
  - **Error:** the message is text in a `role="alert"` element (R-MSG-01).
- **R-CTL-04** Every focusable element shows a visible focus indicator. Buttons and links use the focus token. Inputs, text areas and selects use the same focus outline as buttons (fixed in 5C, G10).*
- **R-CTL-05** No sticky or fixed element covers a focused control (WCAG 2.4.11). The current layout has none.
- **R-CTL-06** No action needs dragging. WCAG 2.5.7 is met by the current design.

## 7. Keyboard and focus placement

These rules keep the current focus behaviour (criterion 4).

- **R-KEY-01** Every flow can be completed with the keyboard alone.
- **R-KEY-02** Opening a delete confirmation dialog moves focus to **Cancel**. The dialog is the native `<dialog>` from `web/src/components/atoms/Dialog.tsx`. (`web/src/features/dialogs/useDialogs.ts`)
- **R-KEY-03** Opening a note, or creating one, moves focus to the title field. (`web/src/features/editor/useEditorState.ts`; set in `App.tsx` on open and new note)
- **R-KEY-04** A leave-confirmation dialog moves focus to **Stay**, the safe choice. This is how the dialog behaves now (`web/src/features/dialogs/LeaveDialog.tsx`, `autoFocus`). Slice 5D confirms it is intended.
- **R-KEY-05** Focus moves to an error summary when a note fails to load (`web/src/features/editor/useEditorState.ts`, `role="alert"` with `tabIndex={-1}`).

## 8. Messages and status

- **R-MSG-01** Status text that changes (loading, counts, saved state) uses `role="status"`. Errors and failures use `role="alert"`. The code uses `StatusText` (`web/src/components/atoms/StatusText.tsx`) for status text.
- **R-MSG-02** A message states what happened and what the user can do next. A message never repeats note text, file paths or exception text. This follows the log rule in `docs/self-hosting.md`.
- **R-MSG-03** A message is text, not colour. Error messages use the error tokens and also say in words what failed (for example "Could not load folders.").

## 9. Semantics

- **R-SEM-01** Use native elements first: `button`, `a`, `input`, `textarea`, `select`, `dialog`, `nav`. Add ARIA only where a native element cannot carry the meaning.
- **R-SEM-02** The current location is marked with `aria-current="page"` (navigation and folders). The selected note uses `aria-current="true"`.
- **R-SEM-03** Every `dialog` has an accessible name through `labelledBy` (the `Dialog` atom requires it).

## 10. Components and the catalogue

- **R-CMP-01** Every shared atom, molecule and organism has a catalogue entry (feature 2) that shows it conforming to this guideline (criterion 8). Feature 2 is not built yet.
- **R-CMP-02** A shared component lives at the lowest Atomic level that fits. A component used by one feature lives in that feature's folder.
- **R-CMP-03** Components do not render `style` attributes or `<style>` elements, and do not use React `style` props; `style-src 'self'` forbids injected inline styles. *Current code has none of these and no colour literals in `.tsx` or `.ts` files (checked 2027-01-02).*
- **R-CMP-04** A change to a token value, a component's visible markup, an accessible name or a role is listed in the pull request. Such a change needs approval before it is merged (criterion 5).

## 11. Automated checks

| Check | Where it runs | Status |
| --- | --- | --- |
| Every `var()` names a declared token, and the contrast table matches the tokens (`tests/docs/check_ui_tokens.py`) | CI job `repository-checks` | Added by 5A; reference check added by 5B |
| Lint: no literal colour, font size or spacing outside `tokens.css`, and no style prop or `<style>` in TypeScript (R-TOK-01, R-CMP-03) (`tests/docs/check_ui_literals.py`) | CI job `repository-checks` | Added by 5B |
| Automated accessibility scan of main screens and dialogs (axe-core, WCAG 2.2 AA tags), no serious or critical issue (criterion 3) (`web/tests/a11y.spec.ts`) | CI job `web-and-browser` | Added by 5C |
| Keyboard, screen-reader and responsive checks at 360, 768 and 1280 px (criteria 4 and 6) | Browser, then CI | Slice 5D |

## 12. Gap register (found in 5A, not fixed)

These rows record where the current look did not meet a rule when 5A wrote them. Slice 5C changed the rows as section 14 lists. Fixing a colour row changes a token value, which needs approval under R-TOK-04 and R-CMP-04. Slice 5B did not make those changes; the owner is 5B once they are approved.

| ID | Rule | Where | Finding | Owner |
| --- | --- | --- | --- | --- |
| G1 | R-COL-01 | Eyebrow labels, list heading, sidebar footer (`--color-text-muted`) | 3.77:1 on page, 3.54:1 on sidebar | Fixed in 5C; token value changed, pending approval (R-TOK-04) |
| G2 | R-COL-01 | Source label, footer, `.muted` (`--color-text-subtle`) | 3.12:1 on white | Fixed in 5C; token value changed, pending approval (R-TOK-04) |
| G3 | R-COL-01 | Note card date line (`--color-text-meta`) | 4.05:1 on white | Fixed in 5C; token value changed, pending approval (R-TOK-04) |
| G4 | R-COL-01 | Editor metadata, title label, location (`--color-text-secondary`) | 4.45:1 on white | Fixed in 5C; token value changed, pending approval (R-TOK-04) |
| G5 | R-COL-01 | Back link (`--color-text-back`) | 4.38:1 on white | Fixed in 5C; token value changed, pending approval (R-TOK-04) |
| G6 | R-COL-01 | Note card excerpt on a selected card | 4.32:1 | Fixed in 5C; token value changed, pending approval (R-TOK-04) |
| G7 | R-COL-01 | Empty-state text (`--color-text-empty`) | 4.10:1 on page | Fixed in 5C; token value changed, pending approval (R-TOK-04) |
| G8 | R-COL-02 | Focus indicator on the page background | 2.85:1; passes (3.04:1) only on white | Fixed in 5C; token value changed, pending approval (R-TOK-04) |
| G9 | R-COL-02, R-CTL-04 | Inputs, text areas and selects: border `--color-border-control` | 1.38:1. Inputs have no explicit focus style and use the browser default outline | Fixed in 5C; token value changed, pending approval (R-TOK-04) |
| G10 | R-CTL-04 | Inputs, text areas and selects | No explicit focus indicator; not measured | Fixed in 5C; token value changed, pending approval (R-TOK-04) |
| G11 | R-CTL-01 | Notice dismiss button (`.notice button`, padding `0 5px`) | Estimated from CSS to be about 17px tall, below 24px. Not measured in a browser | Fixed in 5C |
| G12 | R-TYP-02 | Field labels (`.search label`, `.title-label`, `.source>label`) and the "Delete note" button (`.danger`) | 10–11px text that carries meaning, below 12px | Fixed in 5C |

Only the pairs in the contrast table were computed. Other pairs were not checked. The table does not show rendered results: no browser was available in 5A, and slice 5C measures the rendered result.

## 13. Not verified in 5A

- No browser run: the rendered contrast, target sizes, focus rings, and the 360, 768 and 1280 px layouts were not checked. The ratios come from the token values; the rendered pixels were not sampled.
- No accessibility scan and no screen-reader test.
- The new token check runs in CI job `repository-checks`. It was run locally with `python3 -I tests/docs/check_ui_tokens.py`; the CI result is in the pull request.

## 14. Changes and checks in 5C (LOC-78)

**Token values changed (R-TOK-04, R-CMP-04: approval needed before merge).** These values in `web/src/tokens.css` moved to meet WCAG 2.2 AA. Each is the smallest darkening of the same hue that reaches the minimum on every background the token is used on:

| Token | Was | Now | Why (gap row) |
| --- | --- | --- | --- |
| `--color-text-muted` | `#728377` | `#5c6960` | G1 |
| `--color-text-subtle` | `#8a9588` | `#60695e` | G2 |
| `--color-text-meta` | `#768178` | `#606861` | G3 |
| `--color-text-secondary` | `#6a7c6e` | `#5b6a5e` | G4 |
| `--color-text-back` | `#6b7d70` | `#5b6a5f` | G5 |
| `--color-text-excerpt` | `#66776c` | `#5b6a61` | G6 |
| `--color-text-empty` | `#6f7c71` | `#5e6960` | G7 |
| `--color-focus` | `#bd8b37` | `#b18234` | G8 |
| `--color-border-control` | `#d5ded7` | `#74927b` | G9 (also changes the border of every button) |

**Sizes and styles changed in `web/src/style.css` (not token values):**
- Field labels (`.search label`, `.title-label`, `.source>label`) and the `.danger` "Delete note" button are 12px (`--font-size-sm`), not 10–11px (G12).
- Inputs, text areas and selects have an outline on `:focus-visible` in the focus token (G10).
- The folder-list buttons, section-label buttons, list-heading button and notice dismiss button have a minimum size of `--size-target-min` (24px) (G11).

**Labels and roles:** no label, role or accessible name changed. The scan found none that the guideline forces to change.

**Checks run in 5C:**
- `python3 -I tests/docs/check_ui_literals.py` and `python3 -I tests/docs/check_ui_tokens.py`: pass. The contrast table in section 3 was regenerated from the token values.
- `web/tests/a11y.spec.ts` (new, in CI job `web-and-browser`): axe-core scans of the All notes list, the empty state, search results, the editor at 1280px and 360px, the delete, new-folder and leave dialogs, and the read-only view. The test fails on any serious or critical violation. Against the slice 5B stylesheet it found colour-contrast and target-size violations on the list and editor screens; after the changes above, it finds none at any impact.
- The full browser suite was run on a local server: 99 of 99 pass when the three tests that hard-code port 8080 are pointed at the local port.

**Not verified in 5C:** keyboard and screen-reader behaviour, 200% zoom, and the 360, 768 and 1280px layouts without horizontal scrolling (slice 5D). The dialog scans check the dialog and the page around it; axe does not scan the background behind an open modal dialog. Browser tests ran on a local machine, not in CI.
