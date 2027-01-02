"""OpenTelemetry for the API (slice 4A, LOC-80). Off unless OTEL_EXPORTER_OTLP_ENDPOINT is set.

Spans, metrics and log records are written by hand, not by automatic HTTP instrumentation, so no
query string, path with a concrete id, header or body ever reaches a signal. Privacy rule: no note
title, body, folder name, search text, query string, request or response body, or idempotency key
goes into any span, metric or log record.

Off: only the OpenTelemetry API is used. It is a no-op without a provider, so no exporter module is
imported and no outbound connection is opened. Log output is unchanged.

On: the SDK and the OTLP/HTTP exporters are imported and configured from the standard OTEL_* variables.
Export runs on background threads with bounded queues (dropped on failure). Shutdown flushes for at most
SHUTDOWN_BUDGET seconds. Telemetry never changes readiness or any response.
"""
import logging
import os
import re
import threading
import time

from opentelemetry import metrics as otel_metrics
from opentelemetry import trace as otel_trace
from opentelemetry.metrics import Observation
from opentelemetry.trace import SpanKind, Status, StatusCode

from . import __version__
from .openapi import DOCS_PATH, DOCUMENT_PATH

ENDPOINT_VAR = 'OTEL_EXPORTER_OTLP_ENDPOINT'
TIMEOUT_VAR = 'OTEL_EXPORTER_OTLP_TIMEOUT'
SHUTDOWN_BUDGET = 3.0  # seconds for the final flush; the process exits 20 s after a stop signal at most
ACCESS_LOG = logging.getLogger('paperclip.access')
# Records from these loggers are never exported as logs (export failures would feed back into the exporter).
SELF_LOGGERS = ('opentelemetry', 'urllib3', 'requests', 'charset_normalizer')
KNOWN_METHODS = frozenset(('GET', 'HEAD', 'POST', 'PUT', 'DELETE', 'OPTIONS'))
STATUS_EVENTS = {412: 'precondition_failed', 428: 'precondition_required', 422: 'validation_failed'}
NOTE_VIEW = re.compile(r'/notes/[a-zA-Z0-9_-]+(/view(/plain)?)?')


def route_label(path, template):
    """Bounded label for a request path: the route template, never a concrete id."""
    if template:
        return template
    if path.startswith('/api'):
        return path if path in (DOCUMENT_PATH, DOCS_PATH) else 'unmatched'
    if path in ('/', '/health/live', '/health/ready'):
        return path
    if NOTE_VIEW.fullmatch(path):
        return re.sub(r'^/notes/[a-zA-Z0-9_-]+', '/notes/{id}', path)
    return 'static'  # built web assets


def process_rss_bytes():
    try:
        with open('/proc/self/statm') as handle:
            return int(handle.read().split()[1]) * os.sysconf('SC_PAGE_SIZE')
    except (OSError, ValueError, IndexError):
        return None


class Transaction:
    """One storage read or write: a span with one event per attempt, plus metrics on exit."""

    def __init__(self, telemetry, operation):
        self._telemetry, self.operation = telemetry, operation
        self.attempts, self.errors = 0, []

    def __enter__(self):
        self._scope = self._telemetry.tracer.start_as_current_span(
            'storage.' + self.operation, attributes={'paperclip.storage.operation': self.operation})
        self.span = self._scope.__enter__()
        self._started = time.monotonic()
        return self

    def attempt(self):
        self.attempts += 1
        self.span.add_event('storage.attempt', {'paperclip.storage.attempt': self.attempts})

    def failed(self, code):
        self.errors.append(code)
        self.span.add_event('storage.error', {'paperclip.storage.error': code})

    def __exit__(self, exc_type, exc, tb):
        outcome = 'ok' if exc_type is None else getattr(exc, 'code', 'internal_error')
        telemetry, operation = self._telemetry, {'paperclip.storage.operation': self.operation}
        telemetry.storage_duration.record(time.monotonic() - self._started,
                                          {**operation, 'paperclip.storage.outcome': outcome})
        telemetry.storage_attempts.record(self.attempts, operation)
        for code in self.errors:
            telemetry.storage_errors.add(1, {**operation, 'paperclip.storage.error': code})
        self.span.set_attribute('paperclip.storage.attempts', self.attempts)
        self.span.set_attribute('paperclip.storage.outcome', outcome)
        if exc_type is not None:
            self.span.set_status(Status(StatusCode.ERROR, outcome))
        self._scope.__exit__(None, None, None)  # no exception text is recorded on the span
        return False


class Request:
    """One HTTP request: a server span, the request metrics and, when on, one access record."""

    def __init__(self, telemetry, env):
        self._telemetry, self._env = telemetry, env
        self.status, self.response_bytes = 500, 0

    def __enter__(self):
        self._telemetry.in_flight.add(1)
        self._started = time.monotonic()
        self._scope = self._telemetry.tracer.start_as_current_span('request', kind=SpanKind.SERVER)
        self.span = self._scope.__enter__()
        return self

    def __exit__(self, exc_type, exc, tb):
        telemetry, env = self._telemetry, self._env
        status = 500 if exc_type is not None else self.status
        method = env['REQUEST_METHOD'] if env['REQUEST_METHOD'] in KNOWN_METHODS else 'OTHER'
        route = route_label(env['PATH_INFO'], env.get('paperclip.route'))
        request_id = env.get('paperclip.request_id', '')
        problem = env.get('paperclip.problem', '')
        elapsed = time.monotonic() - self._started
        try:
            request_bytes = int(env.get('CONTENT_LENGTH') or 0)
        except ValueError:
            request_bytes = 0
        labels = {'http.request.method': method, 'http.route': route, 'http.response.status_code': status}
        self.span.update_name(f'{method} {route}')
        self.span.set_attributes({**labels, 'paperclip.request_id': request_id})
        if problem:
            self.span.set_attribute('paperclip.problem_code', problem)
        if status >= 500:
            self.span.set_status(Status(StatusCode.ERROR))
        telemetry.requests.add(1, labels)
        telemetry.duration.record(elapsed, labels)
        telemetry.request_bytes.record(request_bytes, {'http.request.method': method, 'http.route': route})
        telemetry.response_bytes.record(self.response_bytes, {'http.request.method': method, 'http.route': route})
        telemetry.in_flight.add(-1)
        kind = env.get('paperclip.kind')
        event = (env.get('paperclip.event') if status < 400 else None) or STATUS_EVENTS.get(status)
        if kind and event:
            telemetry.events.add(1, {'paperclip.event': event, 'paperclip.resource': kind})
        if telemetry.enabled:
            # Only the route template, status, request id and duration: no path, query or body.
            ACCESS_LOG.info('request requestId=%s method=%s route=%s status=%d durationMs=%.1f',
                            request_id, method, route, status, elapsed * 1000)
        self._scope.__exit__(None, None, None)
        return False


class Telemetry:
    def __init__(self, tracer_provider=None, meter_provider=None, flushers=(), handler=None, enabled=False):
        # flushers: callables that flush and stop one SDK provider (used by shutdown). handler: root log handler.
        self.enabled = enabled
        self._flushers, self._handler = list(flushers), handler
        self.tracer = (tracer_provider or otel_trace.NoOpTracerProvider()).get_tracer('paperclip', __version__)
        meter = (meter_provider or otel_metrics.NoOpMeterProvider()).get_meter('paperclip', __version__)
        self.requests = meter.create_counter('paperclip.http.requests', unit='{request}',
                                             description='Completed API and web requests by route template, method and status.')
        self.duration = meter.create_histogram('paperclip.http.request.duration', unit='s',
                                               description='Request duration by route template, method and status.')
        self.request_bytes = meter.create_histogram('paperclip.http.request.body.size', unit='By')
        self.response_bytes = meter.create_histogram('paperclip.http.response.body.size', unit='By')
        self.in_flight = meter.create_up_down_counter('paperclip.http.requests.in_flight', unit='{request}')
        self.events = meter.create_counter('paperclip.api.events', unit='{event}',
                                           description='Notes and folders changed, conflicts, validation failures and replays.')
        self.storage_duration = meter.create_histogram('paperclip.storage.transaction.duration', unit='s')
        self.storage_attempts = meter.create_histogram('paperclip.storage.transaction.attempts', unit='{attempt}')
        self.storage_errors = meter.create_counter('paperclip.storage.errors', unit='{error}',
                                                   description='Failed storage attempts by code (database_busy, storage_full, ...).')
        self._meter = meter

    @classmethod
    def disabled(cls):
        return cls()

    @classmethod
    def from_environ(cls, environ):
        if not environ.get(ENDPOINT_VAR, '').strip():
            return cls.disabled()
        return _configure_sdk(environ)

    def transaction(self, operation):
        return Transaction(self, operation)

    def request(self, env):
        return Request(self, env)

    def bind_app(self, store, ready):
        """Observable gauges: readiness, row counts, file sizes and process figures (read on each export)."""
        meter = self._meter

        def count(kind):
            def observe(options):
                try:
                    value = store.read(lambda conn: conn.execute(f'SELECT COUNT(*) FROM {kind}').fetchone()[0])
                except Exception:
                    return []
                return [Observation(value)]
            return observe

        def file_size(suffix):
            def observe(options):
                try:
                    return [Observation(os.stat(str(store.path) + suffix).st_size)]
                except OSError:
                    return []
            return observe

        def rss(options):
            value = process_rss_bytes()
            return [] if value is None else [Observation(value)]

        meter.create_observable_gauge('paperclip.readiness', callbacks=[lambda o: [Observation(1 if ready() else 0)]],
                                      unit='1', description='1 when ready for requests, 0 otherwise.')
        for kind in ('notes', 'folders'):
            meter.create_observable_gauge(f'paperclip.{kind}.count', callbacks=[count(kind)], unit='{item}')
        meter.create_observable_gauge('paperclip.database.size', callbacks=[file_size('')], unit='By')
        meter.create_observable_gauge('paperclip.wal.size', callbacks=[file_size('-wal')], unit='By')
        meter.create_observable_counter('paperclip.process.cpu.time', unit='s',
                                        callbacks=[lambda o: [Observation(time.process_time())]])
        meter.create_observable_gauge('paperclip.process.memory.rss', callbacks=[rss], unit='By')

    def shutdown(self, budget=SHUTDOWN_BUDGET):
        """Flush and stop the exporters for at most `budget` seconds. Unsent telemetry is dropped."""
        if not self.enabled:
            return
        if self._handler is not None:
            logging.getLogger().removeHandler(self._handler)
        timeout_ms = int(budget * 1000)

        def flush():
            for flusher in self._flushers:
                try:
                    flusher(timeout_ms)
                except Exception:
                    pass  # export failures are dropped; the process is stopping
        thread = threading.Thread(target=flush, name='telemetry-flush', daemon=True)
        thread.start()
        thread.join(budget)


class _DropSelfLogs(logging.Filter):
    # Records from the exporter's own loggers are not exported: a failed export would log, and that log would be exported.
    def filter(self, record):
        return not record.name.startswith(SELF_LOGGERS)


def _configure_sdk(environ):
    # Imported only when an endpoint is set, so the default process loads no exporter code.
    from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
    from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
    from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    # Exporters read the endpoint from OTEL_EXPORTER_OTLP_ENDPOINT. The timeout is short: a dead collector
    # must cost a background thread, never a request or the shutdown budget.
    timeout = None if TIMEOUT_VAR in environ else 2
    resource = Resource.create({'service.name': environ.get('OTEL_SERVICE_NAME', 'paperclip'),
                                'service.version': __version__})
    tracer_provider = TracerProvider(resource=resource)
    tracer_provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(timeout=timeout)))
    meter_provider = MeterProvider(resource=resource, metric_readers=[
        PeriodicExportingMetricReader(OTLPMetricExporter(timeout=timeout))])
    logger_provider = LoggerProvider(resource=resource)
    logger_provider.add_log_record_processor(BatchLogRecordProcessor(OTLPLogExporter(timeout=timeout)))
    handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)
    handler.addFilter(_DropSelfLogs())
    logging.getLogger().addHandler(handler)
    # A collector that is down makes the SDK log every failed export with a traceback. Export failures are
    # dropped by design, so they stay off the operator's stdout.
    logging.getLogger('opentelemetry').setLevel(logging.CRITICAL)
    flushers = [lambda ms: tracer_provider.shutdown(),
                lambda ms: meter_provider.shutdown(timeout_millis=ms),
                lambda ms: logger_provider.shutdown()]
    return Telemetry(tracer_provider, meter_provider, flushers=flushers, handler=handler, enabled=True)
