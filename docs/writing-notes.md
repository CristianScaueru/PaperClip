# Writing and editing notes — version 1

This is a product definition for flows 1–3, not a description of implemented functionality. It defines the first writing experience for PaperClip.

## Scope and boundaries

PaperClip is a simple self-hosted notes app with no built-in authentication. It uses SQLite for persistent storage, a separate REST API with HATEOAS, and a web app, preferably React/TypeScript. The API language remains undecided. Integrations use the same documented save and concurrency rules as the web app.

Deployment must offer a one-button path and a single Dockerfile producing a runnable image. SQLite data, including any required database sidecar files, belongs on a mounted persistent volume so saved notes survive container replacement. There is no built-in backup/restore feature. A single instance does not provide high availability, and a mounted volume does not protect against disk loss. Operators control access to the deployment; these flows do not introduce login, accounts, or per-user ownership.

This document defines writing behavior and acceptance criteria only. Deployment instructions, note organization, deletion, search, and a complete API specification belong to their respective definitions.

## Content and state model

A saved note has a stable identifier, a plain-text title, Markdown source, a server revision token, and a server save timestamp. Title and content are committed atomically: a read must never observe a new title with an old body from the same save.

- The title is a separate single-line field, not extracted from the first heading. Leading and trailing title whitespace is trimmed on save. A blank or whitespace-only title becomes `Untitled note`.
- Titles need not be unique. Renaming does not change the note identifier or its stable URL.
- An empty body is valid, including a note with both fields initially blank. Saving such a note creates an `Untitled note` with an empty body.
- Markdown source is authoritative. Preserve its whitespace, Unicode, and formatting characters; line endings may normalize to LF. Never replace source with rendered HTML.
- The preview renders the current in-memory body. It is not evidence that anything was saved.
- The editor keeps a durable baseline (the last acknowledged server content and revision) separate from the editable in-memory buffer. Only the server holds the durable copy; the browser baseline is a reference to that copy.
- A new draft has no durable note until its first successful save. Later edits remain in memory until explicitly saved. Version 1 has no autosave, offline write queue, browser draft recovery, or version-history feature.
- Browser closure, reload, or a crash can lose in-memory edits. Warnings reduce accidental loss but cannot guarantee recovery.

The UI exposes these states in text, not color alone:

| State | Meaning and action |
| --- | --- |
| New draft — not saved | No server note exists yet; Save creates it. |
| Unsaved changes | Buffer differs from the acknowledged baseline; Save is available. |
| Saving… | One immutable snapshot is in flight; editing can continue. |
| Saved at [time] | Server acknowledged a committed snapshot, and the buffer matches it. |
| Changes not saved | A newer edit exists after a successful snapshot save. |
| Save failed — edits remain in this tab | Show the cause when known and a Retry action. |
| Save outcome unknown | Connection ended without confirmation; reconcile the original operation before another write. |
| Conflict — note changed elsewhere | Keep the buffer intact and require explicit resolution. |

Returning all fields to the acknowledged baseline clears ordinary unsaved changes. It does not resolve an uncertain in-flight operation or a conflict.

## Flow 1 — Create a note

1. An empty collection shows `No notes yet` and a keyboard-accessible `New note` action. A loading failure instead shows `Could not load notes` with Retry; it must not masquerade as an empty collection.
2. New note opens a local draft with a blank title field, an `Untitled note` placeholder, an empty body, and focus in the title. The preview shows `Nothing to preview yet`.
3. Typing changes only the draft and its preview. New note does not create an empty server row.
4. Save submits the current title and body as one snapshot. Repeated clicks or the save shortcut while this operation is pending do not create additional operations.
5. On acknowledged creation, replace the draft route with the stable note URL, add the note to the collection, and show saved feedback. Edits typed during the request remain in the buffer and stay marked unsaved.
6. Creation failure retains both fields and the draft. Retry must not create duplicate notes if the first response was lost.

### Acceptance scenarios

- **C1 — Empty start:** Given a successfully loaded empty collection, choosing New note opens an unsaved blank draft and creates no persistent row.
- **C2 — Normal creation:** Enter title `Weekend` and body `# Plans\n- Walk`; Save creates exactly one note with a stable URL. Reopening returns the title and Markdown source.
- **C3 — Blank and duplicate titles:** Saving blank fields creates an empty `Untitled note`. Saving a second note with the same title creates a distinct identifier.
- **C4 — Cancel creation:** Leave a changed draft and choose Discard; no note is created. Choosing Stay preserves its fields. An untouched blank draft can be left without a warning.
- **C5 — Uncertain creation:** Let the server commit a creation but drop its response. Retry reconciles the same operation and returns the original note; the collection contains one new note.
- **C6 — Load failure:** Fail the collection request; display an error and Retry, not `No notes yet`.

## Flow 2 — Edit Markdown with live preview

Opening a saved note loads its source and revision before enabling edits. The editor and preview appear side by side when space permits; narrow screens provide labeled Edit and Preview views that preserve the same buffer and cursor position. Preview updates locally as the user types, without saving or requiring a network connection. Under ordinary typing with a 10 KiB body, it should reflect the latest input within 300 ms after typing pauses.

### Supported Markdown

Version 1 supports CommonMark-style paragraphs, ATX and setext headings, emphasis, strong emphasis, block quotes, ordered and unordered nested lists, thematic breaks, inline code, fenced and indented code blocks, hard line breaks, and inline/reference links. A soft line break follows ordinary Markdown paragraph behavior. Add tables, strikethrough, and task lists; task checkboxes in preview are read-only.

Code blocks are text and never execute. Syntax highlighting is optional. Unsupported extensions (such as math, diagrams, wiki links, and executable embeds) remain ordinary source text and are not silently interpreted as features. Partial or malformed Markdown must remain editable and render as safely as possible without losing source.

### Formatting toolbar and shortcuts

A formatting toolbar sits above the Markdown source. It is one tab stop: Left and Right arrows (and Home and End) move between its buttons. The shortcuts below work only while the cursor is in the Markdown source; elsewhere they do nothing and the browser's own meaning applies. Each action changes only the source text, never saves, and can be undone with Ctrl+Z (Cmd+Z on macOS) and redone with Ctrl+Shift+Z. Shortcut labels show Cmd on macOS and Ctrl elsewhere. The shortcut help button in the toolbar lists every shortcut.

| Action | Shortcut | Result |
| --- | --- | --- |
| Bold | Ctrl+B | Wraps the selection in `**`; removes the markers when already wrapped |
| Italic | Ctrl+I | Wraps in `_`; toggles |
| Strikethrough | Ctrl+Shift+X | Wraps in `~~`; toggles |
| Inline code | Ctrl+E | Wraps in backticks; toggles |
| Link | Ctrl+K | Turns the selection into link text and selects the URL part |
| Quote | Ctrl+Shift+. | Prefixes the selected lines with `> `; toggles |
| Bulleted list | Ctrl+Shift+8 | Prefixes the selected lines with `- `; toggles |
| Numbered list | Ctrl+Shift+7 | Numbers the selected lines `1.`, `2.`, …; toggles |
| Task list | Ctrl+Shift+L | Prefixes the selected lines with `- [ ] `; toggles |
| Indent list item | Ctrl+] | Adds two spaces to the selected lines |
| Outdent list item | Ctrl+[ | Removes up to two leading spaces from the selected lines |
| Heading 1, 2, 3 | Button only | Sets or removes the `#` prefix of the current line |
| Code block | Button only | Fences the selected lines |
| Table | Button only | Inserts a 2×2 table template |
| Horizontal rule | Button only | Inserts `---` on its own line |

Shortcuts use the key's position, not the character it types, and never use Ctrl+Alt, because on keyboards with AltGr that combination types characters. Ctrl+B, Ctrl+I, Ctrl+K and Ctrl+E have browser meanings; they are overridden only while the cursor is in the source. Ctrl+S saves the note from anywhere on the page, as before.

### Safe preview contract

Treat all source, including source written through integrations, as untrusted.

- Disable raw HTML rendering: HTML input appears as escaped text, never active DOM. Sanitize generated preview markup with an allowlist as defense in depth.
- Allow only necessary formatting elements and attributes. Strip scripts, event handlers, inline styles, frames, forms, embedded objects, and active content.
- Allow link destinations only with explicit `https:`, `http:`, or `mailto:` schemes, plus same-document fragment links. Relative links to the app's own stable note routes are also allowed after resolution and same-origin validation; other relative destinations are inert text in version 1. Scheme validation must handle case, encoding, and whitespace safely.
- Opening an external link is an explicit user action. New tabs cannot control the editor through an opener; use appropriate isolation and referrer suppression.
- Markdown image syntax is preserved in source, but preview displays an inert image placeholder with alt text. Do not fetch remote images or other embedded resources automatically. File uploads and image hosting are outside these flows.
- Preview never runs Markdown-supplied JavaScript, makes server-side URL fetches, or automatically navigates. Safe rendering does not provide deployment access control.
- If rendering fails, keep editing and saving available and show `Preview unavailable` with a retry action. Do not substitute blank content for the source.

### Acceptance scenarios

- **E1 — Formatting:** Type headings, emphasis, nested lists, a quote, code, a table, strikethrough, and a task list. Preview displays the supported formatting; source remains unchanged and task checkboxes cannot write to it.
- **E2 — Local feedback:** Disconnect the network after opening a note; typing still updates preview within the ordinary-typing target. Status remains unsaved; it never claims offline persistence.
- **E3 — Unsafe content:** Enter script tags, an HTML image with an event handler, and a link using a JavaScript scheme. No code executes, no resource loads, and the unsafe link cannot navigate. The source remains available for editing and saving.
- **E4 — Image and link behavior:** Enter a remote Markdown image and an HTTPS link. The image remains a placeholder without a network request; only explicit activation opens the link.
- **E5 — Malformed input and renderer failure:** An unfinished code fence remains editable. A simulated renderer failure shows an error while preserving source and the ability to save it.
- **E6 — Title independence:** Change a body heading; the title stays unchanged. Change the title; body source and note URL stay unchanged.
- **E7 — Small screen:** Switch Edit → Preview → Edit with unsaved text; text, selection, and save state are preserved.

## Flow 3 — Save and reopen a note

Save is explicit through a visible button or Ctrl/Cmd+S within the editor. The shortcut prevents the browser's page-save action. An unchanged saved note requires no write. Saving is not triggered by preview, blur, navigation, or a timer.

### Save and retry contract

1. Capture an immutable title/body snapshot, its baseline revision, and a unique operation identity. Allow at most one outstanding write per editor.
2. The API validates the request and atomically commits both fields in SQLite, returning the saved representation, new revision, and server save time only after commit.
3. On success, advance the baseline to the acknowledged representation. If the user has not edited since submission, apply canonical title behavior and show Saved. Otherwise preserve all newer buffer edits and show Changes not saved; a subsequent explicit save submits those edits.
4. For validation errors, show a field-level explanation and preserve the buffer. Enforce the API limits in both clients: canonical title at most 200 Unicode code points, content at most 1,048,576 UTF-8 bytes, and encoded request at most 2,097,152 bytes; never silently truncate content.
5. For network errors, service unavailability, database lock timeouts, or storage failure, keep the buffer and previous baseline. Show an actionable error and Retry. A failed transaction must not leave a partially updated note.
6. If commitment is uncertain, retain the exact operation identity and snapshot. Retry/reconcile that operation first; do not attach newer content to its identity. Creation uses a retained Idempotency-Key for at least 24 hours, rejecting different payloads under that key. Updates use conditional revisions and GET reconciliation, not an operation replay endpoint. Compare current saved content with the submitted snapshot: equality confirms the desired state, not which writer produced it; otherwise preserve both versions for explicit resolution. Never blindly repeat an update with a fresh revision. Once resolved, newer edits can be saved as a new operation.
7. Do not retry writes forever in the background. Retry is user-triggered; report continued failure without claiming Saved. If operation reconciliation is no longer possible, fetch current server state and show a conflict/unknown-result comparison before allowing an explicit new write.

The [API definition](integrations.md) supplies create/read/edit links, POST key retention, and ETag/If-Match conditional updates. Reconcile an uncertain creation by replaying the identical keyed POST within 24 hours, then GET its Location; reconcile updates by following the note self link. After 24 hours, do not retry an uncertain create: inspect the collection and require explicit resolution before starting a new operation. There is no operation-history endpoint.

### Unsaved navigation

For app navigation away from a changed draft, unsaved note, failed save, or unresolved save/conflict, offer Stay, Save and leave, and Discard and leave. Save and leave waits for a confirmed save of the latest buffer; failure or conflict keeps the editor open. Discard explicitly abandons in-memory edits but cannot undo a save already committed or in flight. While a save is unresolved, explain that it may already have reached the server.

Browser refresh, tab close, and external navigation use the browser's standard unsaved-changes warning where supported. Its wording and availability are browser-controlled; do not promise it always appears. Copying source manually is available before leaving, but is not an application backup feature.

### Conflicts across tabs and integration clients

Every update compares its baseline revision atomically with the current server revision. Never silently use last-write-wins. Tab notifications may improve feedback but cannot replace server enforcement.

When another writer has changed the note, reject the stale update without altering saved content. Show the latest server title/body alongside the preserved local title/body and explain which is saved. Offer:

- **Keep editing:** retain the local buffer without changing the server.
- **Use saved version:** explicitly confirm discarding local edits, then load the latest server representation.
- **Review and save my version:** let the user manually combine or choose content after reviewing the latest version; save it conditionally against that reviewed revision. If the server changes again, repeat conflict resolution.

There is no automatic merge, live collaboration, or unconditional force overwrite. If a note disappeared elsewhere, preserve local text, explain that the note is unavailable, and offer explicit creation as a new note; never silently resurrect the original identifier.

On reopen, load the current saved representation from the API; do not present a stale cached copy as current. A load error shows Retry without an editable blank replacement. Empty saved bodies show `Nothing to preview yet`. Only acknowledged saved content is expected to survive a reload.

### Acceptance scenarios

- **S1 — Round trip:** Save a Unicode title and Markdown with blank lines and code indentation, close, and reopen. The canonical title and complete source return, allowing only documented LF normalization.
- **S2 — Editing while saving:** Submit body A, then type body B before the response. The server saves A; the editor retains B as unsaved. A later explicit save persists B.
- **S3 — Failure and retry:** Simulate a full disk or failed transaction. Saved content remains the previous complete version, local edits remain visible, and Retry saves once storage recovers.
- **S4 — Lost response:** Commit an update but drop its response. GET reconciliation confirms the desired saved state if the submitted content is current, without another mutation. If another writer changed it, show a comparison rather than claiming that the original request succeeded. Edits typed afterward remain unsaved.
- **S5 — Navigation:** With changed text, Stay keeps it, Save and leave navigates only after success, and Discard and leave reopens the last saved version. A failed Save and leave does not navigate.
- **S6 — Two tabs:** Open revision 1 in A and B. A saves revision 2. B's save against revision 1 fails with a conflict; A's saved content and B's local buffer both survive. B reviews revision 2 and conditionally saves its chosen content as revision 3.
- **S7 — Repeated conflict:** A third writer updates during B's resolution. B's conditional save is rejected again; it cannot silently overwrite that newer update.
- **S8 — Restart and replacement:** Save and acknowledge a note, restart the service, then replace the container using the same mounted SQLite volume. Reopening returns the saved title/body. Unsaved browser edits are not part of this guarantee.
- **S9 — Unavailable note:** Fail a reopen request or remove the note through another client. Show the appropriate error, preserve any existing local edits, and never save an empty substitute over server content.
- **S10 — No false saved indicator:** Revert ordinary edits to the baseline and observe a clean state. With an unresolved write or conflict, the same text equality must not incorrectly show Saved.

## Definition of completion for implementation

All scenarios above must pass through the web app and applicable API behavior. Verify keyboard access, labeled fields, focus preservation, and accessible status/error announcements. Exercise network loss, response loss, database write failure, and competing clients deliberately. These are future implementation checks; publishing this document does not mean they have been implemented or tested.
