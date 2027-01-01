# Organizing, finding, and deleting notes

Product definition for PaperClip v1, covering flows 4–6. These are requirements for a future implementation, not claims about working software.

## Scope and shared rules

PaperClip is a simple self-hosted notes app with Markdown editing and live preview. It has no built-in authentication or per-user permissions: anyone who can reach the deployment can access its notes and destructive actions. Operators must control network access outside the app.

The web app and REST API are separate, with HATEOAS links for discovery and navigation. React/TypeScript is preferred for the web app; the API language remains undecided. Integrations use the same note operations and rules as the web app. Exact endpoint paths and representation schemas belong to the API definition.

SQLite stores notes, folders, and their relationships. Confirmed changes must survive a restart or container replacement when the existing data volume is mounted. The deployment target is one-button deployment and a single Dockerfile producing a runnable image. A mounted volume does not protect against disk loss, and a single instance does not provide high availability. Backup/restore, trash, revision history, real-time collaboration, and advanced databases are outside v1.

All navigation and mutations must be keyboard accessible. Show loading, empty, and error states distinctly. Do not announce a successful write until the API confirms it. When a write fails, keep the previous confirmed view and offer retry; when its outcome is uncertain, refresh the affected resource before retrying. Navigation away from unsaved edits must offer saving, discarding, or staying; failed saves leave the edits available.

## Flow 4 — Organize notes in flat folders

**Choice: folders, with one level and one membership per note.** Notes are documents, not containers for child pages. There are no nested folders, tags, multiple-folder membership, or custom ordering in v1.

- The sidebar always offers **All notes**, **Unfiled**, and the folder list. All notes is an aggregate view; Unfiled means the note has no assigned folder, not a second organization model.
- Folder names are trimmed, nonempty, at most 200 Unicode code points, and unique using Unicode case folding. Reject duplicates and names reserved for All notes and Unfiled with a helpful inline message. Folder names are labels, never filesystem paths.
- A user creates a folder from the sidebar, then opens its empty list. Show “No notes in this folder” with a Create note action. New notes created there inherit that folder; notes created from All notes or Unfiled start Unfiled.
- From an open note, a folder selector shows its current location. Choose a folder or Unfiled and confirm the move. After success, update membership without changing the note's content or identity. Keep the note open and update its location indicator.
- Users can rename folders. Renaming changes the label everywhere without changing membership or breaking note links.
- Users can remove an empty folder after confirmation. Removal of a nonempty folder is refused with “Move these notes first”; v1 has no recursive or bulk note deletion.
- Folder lists sort by case-insensitive name with stable IDs as tie-breakers. Note lists sort by last modification, newest first, with stable IDs as tie-breakers. A move counts as a note modification.
- Each note has a stable identity and bookmarkable URL that does not depend on its title or folder. Duplicate note titles are allowed; list rows include location and last-modified time to help distinguish them.

The current collection stays visible while a note is open. A Back to list action returns to its originating collection. If a move means the note no longer belongs to that collection, it disappears from that list after returning; the open note's new folder remains available through its location indicator. Browser Back and Forward preserve navigation. If a folder no longer exists, show “Folder not found” with an All notes action.

## Flow 5 — Search and open notes

Search is global across all folders and Unfiled. Its scope is always labelled **All notes**, even when started inside a folder.

1. Enter a query and submit using Enter or the Search button.
2. Trim leading/trailing whitespace. A blank query shows the ordinary All notes list. For a nonempty query, match the whole query as a literal, case-insensitive substring of either the saved title or saved Markdown source. Use Unicode case folding consistently. There are no regexes, wildcard syntax, stemming, or fuzzy matches in v1. Internal spaces and punctuation are literal.
3. Return each matching note once, sorted by last modification, newest first, then stable ID. Show its title, folder or Unfiled, last-modified time, and a short plain-text excerpt around a content match when available. Treat note text as data, including in highlighting.
4. Open a result by its stable identity in the normal editor with live preview. Preserve the submitted query and list position for Back to results and browser Back. A direct note URL opens without requiring a previous search.
5. A fresh search reflects saved edits, moves, and deletions. Unsaved editor content is not searchable. Revalidate a returned list so deleted notes do not remain actionable indefinitely.

A successful search with no matches shows “No notes match ‘query’” with Edit search and Clear search actions. Clearing returns to All notes. An entirely empty store shows “No notes yet” with Create note. A failed search shows an error and Retry, never a misleading no-results state; retain the query. Loading a new query must not present old results as its answer.

If a note disappears between search and opening, show “Note not found. It may have been deleted.” Offer Back to results and All notes, refreshing the results on return. Never create a replacement note implicitly.

## Flow 6 — Delete a note with explicit confirmation

Deletion applies to one note at a time. A Delete note action in the open note view opens a dialog identifying the title and folder, plus a stable identifier when needed to distinguish duplicate titles.

Suggested copy: **Delete “Meeting notes”? This permanently deletes this note. There is no trash, undo, or restore in PaperClip. Links to this note will stop opening it.**

- Offer **Cancel** and **Delete permanently**; default focus is Cancel. Escape or closing the dialog cancels. Opening the dialog, navigating, or pressing Enter on its initial focus must not delete anything.
- If the editor has unsaved changes, also state that those changes will be discarded. Cancellation preserves both the saved note and unsaved edits.
- Only activating Delete permanently sends the destructive request. Disable repeat submission while pending.
- On confirmed success, remove the note from its folder, All notes, and search results. Show “Note deleted” and return to the originating list with its query or folder preserved. If that context is unavailable, return to All notes.
- Do not delete its folder or any other notes. Deleting the last note leaves a useful empty collection state.
- On a definite failure, retain the note and explain that deletion did not complete. On a timeout or lost response, report that the outcome is unknown and check the note before retrying. If it is still present, require explicit confirmation again. A missing note is shown as unavailable, not recreated from stale editor state.
- A stale delete request for an already missing note is harmless and reports that it is no longer available. Attempts to save stale edits to a deleted note fail without recreating it.

Deletion removes the saved note from normal storage and retrieval, with no app recovery feature. This is not a promise of forensic secure erasure of SQLite pages, browser copies, or external copies.

### References and integrations

Ordinary Markdown links may point to stable note URLs. Moving or renaming a note preserves those URLs. Deleting the target does not rewrite referencing notes or erase their text: following the link shows the missing-note page. There is no backlink index or automatic broken-link repair in v1. Deleted identities are never reused; creating a note with the same title does not revive old links.

The API exposes available collection, folder, and note navigation through HATEOAS links. Search links preserve their query; deleted or unknown note reads return a not-found response with a route back to the notes collection. Responses must not leak deleted note content. Explicit API deletion is the integration equivalent of confirming the destructive action; the API does not require a browser dialog, and integration documentation must explain permanent deletion and missing-resource handling.

## Concrete acceptance scenarios

These scenarios define the expected behavior; they are not reports of executed application tests.

| Scenario | Given / When | Expected result |
| --- | --- | --- |
| Empty start | No folders or notes; open All notes | “No notes yet” and Create note; Unfiled and folder creation remain available. |
| Create and validate a folder | Create “Work”, then “ work ” | First succeeds; second is rejected as a duplicate without creating another folder. Blank names are rejected. |
| Create within a folder | Open empty Work and create a note | The saved note belongs to Work and appears once in All notes. |
| Move and rename | Move a note from Work to Unfiled, then rename Work | The note stays open, its URL and content are unchanged, and it is listed only in Unfiled and All notes. |
| Remove a folder | Try removing nonempty Work; then move its notes out and confirm removal | First attempt is refused; second removes only the empty folder. |
| Title and body search | One title contains “Launch”; another body contains “launch”; submit “ LAUNCH ” | Both appear once across folders, with location shown. A saved “Straße” also matches “STRASSE” under Unicode case folding. |
| Literal and blank search | Search for “a*b”, then whitespace only | First matches that literal substring, not a wildcard; second returns All notes. |
| Empty versus failed search | Search a term with no matches, then simulate service failure | First offers edit/clear; failure offers Retry and retains the query without claiming zero matches. |
| Open and return | Open a result and use Back to results; separately open its URL | Query and position are preserved on return; the direct URL opens the same note independently. |
| Cancel deletion | Edit a note, open Delete note, then Cancel or Escape | Note, membership, references, and unsaved edits remain intact. |
| Confirm deletion | Delete the last note in Work using Delete permanently | Success returns to empty Work; the folder remains; note is absent from fresh lists and search. |
| Broken reference | Note A links to B; delete B and follow A's link | A's text stays unchanged; missing-note page offers navigation; a new note named B has a different identity. |
| Failure or ambiguous deletion | Delete fails, or response is lost after the request | No false success; definite failure retains the note; ambiguous outcome is checked before any reconfirmed retry. |
| Stale reader | Another browser deletes a note while it is open | Next read/save handles not-found without exposing or silently recreating deleted content. No real-time synchronization is promised. |
| Persistent organization | Save folders and notes, move one, delete another, then replace the container using the same mounted SQLite volume | Saved membership and deletion persist; deleted notes do not reappear. This makes no disk-loss or high-availability guarantee. |
