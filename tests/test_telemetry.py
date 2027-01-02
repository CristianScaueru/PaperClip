"""Slice 4A (LOC-80): OpenTelemetry is off by default, leaks no note content, and never hurts a request.

Leak and label checks use in-memory SDK exporters. The failure-tolerance test runs the real
`python -m api serve` with an OTLP endpoint where nothing listens, then sends SIGTERM.
"""
import contextlib
import io
import json
import logging
from pathlib import Path
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import uuid

from api.app import App
from api.storage import Store
from api.telemetry import Telemetry, route_label

REPO = Path(__file__).resolve().parents[1]


def wsgi(app, method, path, body=None, headers=None):
    raw = b'' if body is None else json.dumps(body).encode()
    env = {'PATH_INFO': path, 'QUERY_STRING': '', 'REQUEST_METHOD': method, 'wsgi.input': io.BytesIO(raw),
           'CONTENT_LENGTH': str(len(raw)), 'CONTENT_TYPE': 'application/json', 'HTTP_ACCEPT': 'application/json',
           'SERVER_NAME': 'localhost', 'SERVER_PORT': '8080', 'wsgi.url_scheme': 'http', **(headers or {})}
    if '?' in path:
        env['PATH_INFO'], env['QUERY_STRING'] = path.split('?', 1)
    captured = []
    output = b''.join(app(env, lambda status, h: captured.append((int(status.split()[0]), dict(h)))))
    status, response_headers = captured[0]
    return status, (json.loads(output) if output else None), response_headers


def dump(obj):
    return obj.to_json() if hasattr(obj, 'to_json') else repr(obj)


class OffByDefaultTests(unittest.TestCase):
    def test_no_endpoint_loads_no_exporter_code_and_changes_nothing(self):
        code = ('import os, sys; os.environ.pop("OTEL_EXPORTER_OTLP_ENDPOINT", None)\n'
                'import api.app, api.storage, api.__main__\n'
                'from api.telemetry import Telemetry\n'
                't = Telemetry.from_environ(os.environ)\n'
                'assert t.enabled is False\n'
                'loaded = [m for m in sys.modules if m.startswith(("opentelemetry.sdk", "opentelemetry.exporter"))]\n'
                'assert not loaded, loaded\n'
                'print("off")\n')
        result = subprocess.run([sys.executable, '-c', code], cwd=REPO, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'off')

    def test_blank_endpoint_is_off(self):
        self.assertFalse(Telemetry.from_environ({'OTEL_EXPORTER_OTLP_ENDPOINT': '  '}).enabled)

    def test_route_labels_are_templates(self):
        self.assertEqual(route_label('/api/v1/notes/n_abc', '/api/v1/notes/{id}'), '/api/v1/notes/{id}')
        self.assertEqual(route_label('/api/v1/nope', None), 'unmatched')
        self.assertEqual(route_label('/notes/n_secret123/view/plain', None), '/notes/{id}/view/plain')
        self.assertEqual(route_label('/notes/n_secret123', None), '/notes/{id}')
        self.assertEqual(route_label('/assets/app.js', None), 'static')
        self.assertEqual(route_label('/api/docs', None), '/api/docs')


class InMemoryTelemetry:
    """SDK providers that keep everything in memory, so the tests can read every exported record."""

    def __init__(self):
        from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
        from opentelemetry.sdk._logs.export import InMemoryLogExporter, SimpleLogRecordProcessor
        from opentelemetry.sdk.metrics import MeterProvider
        from opentelemetry.sdk.metrics.export import InMemoryMetricReader
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import SimpleSpanProcessor
        from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

        self.spans = InMemorySpanExporter()
        self.tracer_provider = TracerProvider()
        self.tracer_provider.add_span_processor(SimpleSpanProcessor(self.spans))
        self.reader = InMemoryMetricReader()
        self.meter_provider = MeterProvider(metric_readers=[self.reader])
        self.logs = InMemoryLogExporter()
        self.logger_provider = LoggerProvider()
        self.logger_provider.add_log_record_processor(SimpleLogRecordProcessor(self.logs))
        self.handler = LoggingHandler(level=logging.INFO, logger_provider=self.logger_provider)

    def telemetry(self):
        return Telemetry(self.tracer_provider, self.meter_provider, handler=self.handler, enabled=True)

    def all_text(self):
        metrics = self.reader.get_metrics_data()
        return '\n'.join([dump(s) for s in self.spans.get_finished_spans()] + [dump(metrics)]
                         + [dump(log) for log in self.logs.get_finished_logs()])


class ApiTelemetryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / 'data').mkdir()
        (root / 'web').mkdir()
        (root / 'web/index.html').write_text('<main>PaperClip</main>')
        self.memory = InMemoryTelemetry()
        telemetry = self.memory.telemetry()
        self.store = Store(root / 'data', telemetry)
        self.store.initialize()
        self.store.start()
        self.app = App(self.store, root / 'web', telemetry=telemetry)
        # Capture everything the process would print, including root-logger output.
        self.stdout = io.StringIO()
        self.stream = logging.StreamHandler(self.stdout)
        logging.getLogger().addHandler(self.stream)
        logging.getLogger().addHandler(self.memory.handler)
        logging.getLogger().setLevel(logging.INFO)

    def tearDown(self):
        logging.getLogger().removeHandler(self.stream)
        logging.getLogger().removeHandler(self.memory.handler)
        self.store.close()
        self.tmp.cleanup()

    def key(self):
        return str(uuid.uuid4())

    def test_leak_markers_never_reach_spans_metrics_logs_or_stdout(self):
        tok = uuid.uuid4().hex[:12].upper()
        markers = [f'TITLEMARK{tok}', f'BODYMARK{tok}', f'FOLDERMARK{tok}', f'SEARCHMARK{tok}']
        with contextlib.redirect_stdout(self.stdout):
            status, folder, _ = wsgi(self.app, 'POST', '/api/v1/folders', {'name': markers[2]},
                                     {'HTTP_IDEMPOTENCY_KEY': self.key()})
            self.assertEqual(status, 201)
            status, note, headers = wsgi(self.app, 'POST', '/api/v1/notes',
                                         {'title': markers[0], 'content': f'{markers[1]} {markers[3]}',
                                          'folderId': folder['id']}, {'HTTP_IDEMPOTENCY_KEY': self.key()})
            self.assertEqual(status, 201)
            self.assertEqual(wsgi(self.app, 'GET', f'/api/v1/search?q={markers[3].lower()}')[0], 200)
            self.assertEqual(wsgi(self.app, 'PUT', f'/api/v1/notes/{note["id"]}', {'title': markers[0],
                             'content': markers[1]}, {'HTTP_IF_MATCH': '"stale"'})[0], 412)
            self.assertEqual(wsgi(self.app, 'DELETE', f'/api/v1/notes/{note["id"]}',
                                  headers={'HTTP_IF_MATCH': headers['ETag']})[0], 204)
        exported = self.memory.all_text() + self.stdout.getvalue()
        for marker in markers:
            self.assertNotIn(marker, exported)
            self.assertNotIn(marker.lower(), exported)
        # Positive controls: the signals exist, so the absence above means something.
        self.assertIn('storage.write', exported)
        self.assertIn('/api/v1/search', exported)
        self.assertIn('requestId=req-', exported)
        self.assertIn('paperclip.api.events', exported)

    def test_metric_and_span_labels_use_route_templates_not_ids(self):
        status, note, _ = wsgi(self.app, 'POST', '/api/v1/notes', {'title': 'T', 'content': 'C', 'folderId': None},
                               {'HTTP_IDEMPOTENCY_KEY': self.key()})
        wsgi(self.app, 'GET', f'/api/v1/notes/{note["id"]}')
        wsgi(self.app, 'GET', f'/api/v1/notes/{note["id"]}/nothing')
        exported = self.memory.all_text()
        self.assertNotIn(note['id'], exported)
        self.assertIn('/api/v1/notes/{id}', exported)
        routes = set()
        for metric in self.memory.reader.get_metrics_data().resource_metrics[0].scope_metrics[0].metrics:
            if metric.name != 'paperclip.http.requests':
                continue
            for point in metric.data.data_points:
                routes.add(point.attributes['http.route'])
        self.assertLessEqual(routes, {'/api/v1/notes', '/api/v1/notes/{id}', 'unmatched', '/api/', '/api/v1/search',
                                      '/api/v1/folders', '/api/v1/folders/{id}', '/api/v1/notes/{id}/folder',
                                      '/api/v1/folders/{id}/notes', '/api/docs', '/api/openapi.json'})

    def test_stale_write_and_replay_are_counted(self):
        key = self.key()
        first = wsgi(self.app, 'POST', '/api/v1/notes', {'title': 'T', 'content': 'C', 'folderId': None},
                     {'HTTP_IDEMPOTENCY_KEY': key})
        wsgi(self.app, 'POST', '/api/v1/notes', {'title': 'T', 'content': 'C', 'folderId': None},
             {'HTTP_IDEMPOTENCY_KEY': key})
        wsgi(self.app, 'PUT', f'/api/v1/notes/{first[1]["id"]}', {'title': 'T2', 'content': 'C'},
             {'HTTP_IF_MATCH': '"stale"'})
        events = {}
        for metric in self.memory.reader.get_metrics_data().resource_metrics[0].scope_metrics[0].metrics:
            if metric.name == 'paperclip.api.events':
                for point in metric.data.data_points:
                    events[point.attributes['paperclip.event']] = point.value
        self.assertEqual(events.get('created'), 1)
        self.assertEqual(events.get('replayed'), 1)
        self.assertEqual(events.get('precondition_failed'), 1)

    def test_storage_attempts_are_recorded_as_events(self):
        wsgi(self.app, 'GET', '/api/v1/notes')
        reads = [s for s in self.memory.spans.get_finished_spans() if s.name == 'storage.read']
        self.assertTrue(reads)
        self.assertEqual(reads[0].attributes['paperclip.storage.outcome'], 'ok')
        self.assertIn('storage.attempt', [e.name for e in reads[0].events])

    def test_real_exporter_with_dead_endpoint_keeps_answers_and_readiness(self):
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            dead = sock.getsockname()[1]  # closed again: nothing listens here
        telemetry = Telemetry.from_environ({'OTEL_EXPORTER_OTLP_ENDPOINT': f'http://127.0.0.1:{dead}'})
        self.assertTrue(telemetry.enabled)
        self.app.telemetry = telemetry
        telemetry.bind_app(self.store, self.app.ready)
        started = time.monotonic()
        for _ in range(10):
            status, _, _ = wsgi(self.app, 'GET', '/api/v1/notes')
            self.assertEqual(status, 200)
        self.assertLess(time.monotonic() - started, 5)  # requests never wait for the exporter
        self.assertTrue(self.app.ready())
        telemetry.shutdown()


class ShutdownBudgetTests(unittest.TestCase):
    def test_flush_that_hangs_is_abandoned_after_the_budget(self):
        import threading
        release = threading.Event()
        telemetry = Telemetry(flushers=[lambda ms: release.wait(30)], enabled=True)
        started = time.monotonic()
        telemetry.shutdown(budget=0.5)
        elapsed = time.monotonic() - started
        release.set()
        self.assertLess(elapsed, 2.0)
        self.assertEqual(Telemetry.disabled().shutdown(), None)


class ProcessFailureToleranceTests(unittest.TestCase):
    """A real process with an OTLP endpoint that nothing listens on: it serves, and it stops in time."""

    @staticmethod
    def free_port():
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            return sock.getsockname()[1]

    def test_requests_succeed_and_shutdown_completes_with_dead_collector(self):
        import urllib.request
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data, web = root / 'data', root / 'web'
            data.mkdir()
            web.mkdir()
            (web / 'index.html').write_text('<main>PaperClip</main>')
            init = subprocess.run([sys.executable, '-m', 'api', 'init', '--data', str(data)], cwd=REPO,
                                  capture_output=True, text=True, timeout=60)
            self.assertEqual(init.returncode, 0, init.stderr)
            port = self.free_port()
            dead = self.free_port()  # nothing listens here
            log = root / 'serve.log'
            env = {'PATH': '/usr/bin:/bin', 'OTEL_EXPORTER_OTLP_ENDPOINT': f'http://127.0.0.1:{dead}',
                   'OTEL_SERVICE_NAME': 'paperclip-test', 'PYTHONPATH': ':'.join(sys.path)}
            with log.open('w') as sink:
                proc = subprocess.Popen([sys.executable, '-m', 'api', 'serve', '--data', str(data),
                                         '--assets', str(web), '--port', str(port)], cwd=REPO, env=env,
                                        stdout=sink, stderr=subprocess.STDOUT)
                try:
                    deadline = time.monotonic() + 30
                    while time.monotonic() < deadline:
                        try:
                            if urllib.request.urlopen(f'http://127.0.0.1:{port}/health/ready', timeout=2).status == 200:
                                break
                        except OSError:
                            time.sleep(0.2)
                    for _ in range(25):
                        body = urllib.request.urlopen(urllib.request.Request(
                            f'http://127.0.0.1:{port}/api/v1/notes', headers={'Accept': 'application/json'}),
                            timeout=5).read()
                        self.assertIn(b'"items"', body)
                    self.assertEqual(urllib.request.urlopen(f'http://127.0.0.1:{port}/health/ready',
                                                            timeout=5).status, 200)
                finally:
                    stopped = time.monotonic()
                    proc.send_signal(signal.SIGTERM)
                    code = proc.wait(timeout=30)
                    elapsed = time.monotonic() - stopped
            self.assertEqual(code, 0, log.read_text())
            self.assertLess(elapsed, 20, log.read_text())
            self.assertNotIn('Traceback', log.read_text())


if __name__ == '__main__':
    unittest.main()
