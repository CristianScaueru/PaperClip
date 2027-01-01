# 0002 Review of implementation decisions against scope exclusions

Status: recorded by Backend & Technical Lead, 2027-01-01, to close defect D6 from the
LOC-13 QA verification. It reviews [0001](0001-implementation.md) against the first-version
exclusions in [README](../../README.md#first-version-scope), [docs/README](../README.md)
and [integrations](../integrations.md#scope-and-boundary). It adds no scope.

## Exclusions checked

Out of scope for version 1: application backup/restore, trash, undo/history, nested
folders, tags, attachments, advanced databases, real-time collaboration, offline write
queues, browser draft recovery, provider-specific connectors, webhooks, replication and
built-in authentication.

## Review

| Decision in 0001 | Exclusion it could touch | Finding |
| --- | --- | --- |
| SQLite in WAL mode, synchronous FULL, one API process | advanced databases, replication | Conforms. One embedded SQLite file, one instance, no replica or external database. |
| Whole external `/data` volume retained; sidecars included | backup/restore | Conforms, with a limit stated. Retaining the volume is persistence, not backup. Disk loss is not protected and no restore procedure is provided. |
| Linux `flock` ownership for process lifetime; `init` is explicit | replication, high availability | Conforms. A second instance is refused, which prevents accidental multi-writer use. Not a failover mechanism. |
| Folders are flat; names unique case-insensitively | nested folders | Conforms. The schema has no parent column. |
| Notes and folders are the only resources; no tag or attachment tables | tags, attachments | Conforms. Neither exists in schema version 1. |
| Keyed create replay retained indefinitely | trash, history | Conforms to the 24-hour minimum. The retained rows are replay records, not a note history, and no API exposes previous note revisions. |
| Permanent delete, no recovery path | trash | Conforms. Deletion is immediate and final, as the product definition requires. |
| Search over current title and body only | connectors, advanced search | Conforms. There is no index outside the notes table and no external search service. |
| React/TypeScript web module; no browser persistence | offline write queues, browser draft recovery | Conforms. The web module stores no drafts. Unsaved edits are held in memory only, and a reload discards them. |
| No built-in auth; API at `/api/` on the same origin | built-in authentication | Conforms. Access control is left to the network or reverse proxy, as [self-hosting](../self-hosting.md) states. |
| Public origin and CORS allow-list configured by environment | built-in authentication, connectors | Conforms. It restricts browser origins only. It is not a user identity mechanism. |
| Registry `ghcr.io/…` proposed, manual release | provider-specific connectors | Conforms as a proposal. Nothing is published, and the licence remains a maintainer decision. |
| Portainer CE stack template as the one-button target | connectors, webhooks | Conforms. The stack is a deployment file. It adds no webhook or connector. |
| One API process over plain HTTP request/response (Waitress WSGI); no push channel, no WebSocket or server-sent events | real-time collaboration | Conforms. Clients read and write by request only, with no live sync, presence or broadcast. Concurrent writers are detected by conditional writes (T09), not merged live. |

## Result

No decision in 0001 conflicts with a scope exclusion. Three points are limits that the
exclusions imply and that must appear in operator documentation, not features to add:

1. Retained volumes are not backups. Loss of the disk loses the notes.
2. One instance only. A restart or replacement causes downtime; there is no failover.
3. No built-in authentication. Exposing the port without a reverse proxy exposes the notes.

Items still open, not resolved by this review: the release licence, the registry owner,
digest pinning and the capacity and Docker or Portainer version qualification. The
[support matrix](../support-matrix.md) lists them as not yet verified.
