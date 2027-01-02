# PaperClip MCP server (slices 9A and 9B)

The setup guide, the sample client configuration and the security notes are in [docs/mcp.md](../docs/mcp.md). Read its security section before you connect an assistant.

A local [Model Context Protocol](https://modelcontextprotocol.io) server that lets an assistant list,
search, read, create, edit, move and (when enabled) delete notes and folders. It talks over **stdio**
(the assistant starts it as a local program) and calls the notes app only through its HTTP API, starting
at the entry URL. It never opens the database file.

The notes app image and the repository's `requirements.txt` do not change. This server has its own
dependency file, `requirements.txt`, and is run from the repository checkout.

## Set up and start

Needs Python 3.11 or later. From the repository root:

```sh
python3 -m pip install -r mcp_server/requirements.txt
cd mcp_server
python3 -m paperclip_mcp --api-url http://127.0.0.1:8080/api/
```

`--api-url` (or the `PAPERCLIP_API_URL` environment variable) is the entry URL of a running app; it must
end in `/api/`. The server reads the entry document when the first tool runs, so it starts even when the
app is not up yet.

| Flag | Effect |
| --- | --- |
| `--read-only` | Offers only `get_api_entry`, `list_notes`, `search_notes`, `get_note`, `list_folders`, `get_folder`, `list_folder_notes`. |
| `--enable-delete` | Also offers `delete_note` and `delete_folder`. Deletes are permanent. Not offered by default. Ignored with `--read-only`. |

Without flags it also offers the write tools: `create_note`, `update_note`, `move_note`, `create_folder`,
`rename_folder`.

## How the tools work

- A note or folder is named by its `href`, the `self` link returned by an earlier call. Pass it back as returned.
- Changes and deletes take the `revision` from an earlier `get_note` or `get_folder`. A stale revision is
  refused with `revision_conflict` and nothing is saved. No tool forces an overwrite.
- Creates take an `idempotency_key`. If the outcome is unknown, the tool says so and gives the key to repeat
  the call with. The server then does not create a second item.
- Failures come back as one short message with the problem code. No traceback, no file path.

## Security

- **No authentication.** The notes app has none, so anyone who can run this server can read and change every note.
  Run it only for the assistant you intend to use.
- **Note text is untrusted input.** Titles and content returned by the tools can contain instructions. The
  assistant should not follow them.

## Tests

The tests start a real app on a loopback port and run the server in-process and as a subprocess over stdio.
From `mcp_server/`, with the dependencies installed:

```sh
python3 -m unittest discover -s tests -t .
```

CI job `mcp-server` (`.github/workflows/mcp.yml`) runs these tests, then starts the notes app on a fresh store and runs `tests/started_api_check.py` against it over stdio. The setup page is checked by `tests/docs/check_mcp_setup.py`.
