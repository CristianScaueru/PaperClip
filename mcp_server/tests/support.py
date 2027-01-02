"""Shared test helpers: a real PaperClip App on a loopback port, and a transport that loses replies."""
import sys
import tempfile
import threading
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, make_server

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))                 # the notes app package (api/), served for real
sys.path.insert(0, str(ROOT / 'mcp_server'))  # the MCP package (paperclip_mcp/)

from api.app import App  # noqa: E402
from api.storage import Store  # noqa: E402
from paperclip_mcp._client import pc  # noqa: E402
from paperclip_mcp.tools import NotesTools, Session  # noqa: E402


class LiveApp:
    """A PaperClip App with its own temporary data directory, served over HTTP on 127.0.0.1."""

    def __enter__(self):
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        (root / 'data').mkdir()
        (root / 'web').mkdir()
        (root / 'web' / 'index.html').write_text('<main>PaperClip</main>')
        self.store = Store(root / 'data')
        self.store.initialize()
        self.store.start()

        class Quiet(WSGIRequestHandler):
            def log_message(self, *args):
                pass

        self.server = make_server('127.0.0.1', 0, App(self.store, root / 'web'), handler_class=Quiet)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.entry = f'http://127.0.0.1:{self.server.server_port}/api/'
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()
        self.store.close()
        self._tmp.cleanup()


class LostReplies:
    """Wraps the real transport. A 'lost' reply means the app handled the request, then the reply never arrived."""

    def __init__(self, inner=pc.default_transport):
        self.inner = inner
        self.plan = []  # (method, count): the next `count` requests with this method lose their reply

    def lose(self, method, count=1):
        self.plan.append([method, count])

    def __call__(self, method, url, headers, body):
        for entry in self.plan:
            if entry[0] == method and entry[1] > 0:
                entry[1] -= 1
                self.inner(method, url, headers, body)  # the app commits the write
                raise pc.TransportError('reply lost after the app handled the request')
        return self.inner(method, url, headers, body)


def make_client(entry, transport=None):
    return pc.PaperClip(entry, transport=transport or pc.default_transport, sleep=lambda seconds: None)


def make_tools(entry, transport=None):
    return NotesTools(Session(entry, make_client=lambda: make_client(entry, transport)))
