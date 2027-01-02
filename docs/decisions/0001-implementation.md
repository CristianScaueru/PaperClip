# Implementation decisions

Status: accepted for implementation by Backend & Technical Lead, 2027-01-01,
following the user's implementation request on LOC-7. Product definitions remain
normative; this record resolves their previously undecided implementation choices.

- API: Python 3.11, WSGI with Waitress 3.0.2, standard-library sqlite3. Compared
  Node/TypeScript (shared language but additional full Unicode folding and SQLite
  binding dependencies) and Go (static packaging but additional SQLite binding).
  Python provides full Unicode casefold and explicit SQLite transactions directly.
  Framework-free routing is small and contract-tested; Waitress owns HTTP parsing.
- Web: React/TypeScript, Vite build, react-markdown + remark-gfm + rehype-sanitize.
  Exact versions and transitive integrity are in web/package-lock.json. No server
  components, raw HTML plugin, remote image fetching or browser persistence.
- SQLite: WAL, synchronous FULL, foreign keys on each connection; explicit BEGIN
  IMMEDIATE and COMMIT. Schema version 1 uses transactional SQL, with no supported
  upgrade/downgrade path yet. Unknown versions fail closed. Python sqlite3 uses
  isolation_level=None to avoid implicit transactions. Full casefold search uses
  saved folded columns and literal instr, not LIKE patterns.
- Ownership/init: Linux flock held for process lifetime. `python -m api init`
  explicitly initializes an empty data directory, records matching store IDs in
  database and an fsynced marker. It is never a persistent environment flag.
  Interrupted initialization is diagnosed, never silently repaired or repeated.
- Topology: one API process, HTTP on 8080, web assets at /, public API at /api/.
  Production UID/GID 10001, whole external /data volume retained.
- Release candidate target: Linux amd64; Docker/Portainer CE versions and capacity
  remain unqualified until measured. Fixture: 2 CPUs, 2 GiB RAM, 1 GiB free storage,
  1,000 notes <=10 KiB, five clients. This is not a supported capacity claim.
- Registry: proposed ghcr.io/cristianscaueru/paperclip, manually dispatched release
  after qualification. No publication or licensing inferred from implementation.
  Licence chosen: MIT (`LICENSE`, committed in `f692215`). Container digest pinning,
  Portainer deployment, fault/restart budgets remain release gates until verified.

Sources: [sqlite3 transaction control](https://docs.python.org/3.11/library/sqlite3.html#transaction-control),
[SQLite WAL](https://www.sqlite.org/wal.html),
[Waitress configuration](https://docs.pylonsproject.org/projects/waitress/en/stable/arguments.html),
[react-markdown](https://github.com/remarkjs/react-markdown).
