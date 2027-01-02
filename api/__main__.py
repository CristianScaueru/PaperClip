import argparse
import logging
import os
import select
import signal
import threading
import time
from . import __version__
from .storage import Store
from .app import App
from .telemetry import Telemetry


def startup_reason(exc):
    # One line, no traceback. Only our own RuntimeError texts are shown; they name no storage paths.
    if isinstance(exc, RuntimeError):
        return ' '.join(str(exc).split())
    return type(exc).__name__


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['init', 'serve'])
    parser.add_argument('--data', default=os.environ.get('PAPERCLIP_DATA_DIR', '/data'))
    parser.add_argument('--assets', default=os.environ.get('PAPERCLIP_WEB_DIR', 'web/dist'))
    parser.add_argument('--port', type=int, default=8080)
    # Loopback unless the operator names another address on purpose (for example 0.0.0.0
    # for all interfaces, or a LAN interface address). The app has no authentication.
    parser.add_argument('--host', default='127.0.0.1')
    args = parser.parse_args()
    # Telemetry is off unless OTEL_EXPORTER_OTLP_ENDPOINT is set (docs/observability.md).
    telemetry = Telemetry.from_environ(os.environ) if args.command == 'serve' else None
    store = Store(args.data, telemetry)
    if args.command == 'init':
        try:
            store.initialize()
        except Exception as exc:
            store.close()
            logging.error('init_failed reason=%s', startup_reason(exc))
            raise SystemExit(1) from None
        print('Initialized. Ordinary starts now require this database and marker.')
        return
    from waitress import create_server
    from waitress.channel import HTTPChannel
    from waitress.task import WSGITask
    try:
        with telemetry.tracer.start_as_current_span('startup'):
            store.start()
            app = App(store, args.assets, os.environ.get('PAPERCLIP_PUBLIC_ORIGIN', 'http://localhost:8080'),
                      filter(None, os.environ.get('PAPERCLIP_CORS_ALLOWED_ORIGINS', '').split(',')), telemetry)
        if not app.ready():
            raise RuntimeError('Readiness failed: ' + app.probe_code)
        server = create_server(app, host=args.host, port=args.port, threads=8,
                               max_request_body_size=2_097_153, channel_timeout=10,
                               ident='PaperClip', expose_tracebacks=False)
    except Exception as exc:
        store.close()
        logging.error('startup_failed reason=%s', startup_reason(exc))
        raise SystemExit(1) from None
    logging.info('PaperClip API %s listening on port %d', __version__, args.port)
    threading.Thread(target=app.probe_loop, daemon=True).start()

    class ClosingTask(WSGITask):
        # While shutting down, every answer ends its connection: clients reconnect (refused
        # cleanly once the listener is closed) or stop. WSGI apps cannot send Connection
        # (hop-by-hop), so waitress's own close-on-finish flag is set here instead.
        def build_response_header(self):
            if app.stopping.is_set():
                self.set_close_on_finish()
            return super().build_response_header()

    class ClosingChannel(HTTPChannel):
        task_class = ClosingTask
    server.channel_class = ClosingChannel
    # Shutdown (SIGTERM/SIGINT): the signal handler only sets flags. The event loop in
    # this thread does all socket work, because closing sockets from another thread
    # while select() runs raises EBADF.
    #  1. Keep serving. Requests answered during shutdown get 503 for writes and
    #     Connection: close (ClosingTask), so each accepted connection ends after its answer.
    #  2. Once the app is idle, stop accepting: close the listener. Brand-new connections
    #     after that point are refused cleanly.
    #  3. Exit once the app is idle, the listener is closed and no accepted connection has
    #     had activity for shutdown_quiet seconds, or after shutdown_drain seconds. Both
    #     limits sit inside the 10 s drain and 20 s exit limits. Idle keep-alive connections
    #     do not hold the exit.
    stop_requested = threading.Event()
    shutdown_quiet, shutdown_drain = 0.5, 5.0

    def stop(signum, frame):
        app.stopping.set()  # readiness fails and writes answer 503 from now on
        stop_requested.set()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)

    def quiet(now):
        if not app.drain(timeout=0):
            return False
        for channel in list(server.active_channels.values()):
            if channel.requests or channel.total_outbufs_len or now - channel.last_activity < shutdown_quiet:
                return False
        return True

    shutdown_span = None
    try:
        # Same loop waitress's run() uses (pinned waitress==3.0.2 keeps the map in `_map`).
        while not stop_requested.is_set():
            server.asyncore.loop(timeout=0.5, map=server._map, count=1)
        shutdown_span = telemetry.tracer.start_span('shutdown')
        deadline = time.monotonic() + shutdown_drain
        listening = True
        while True:
            if listening and app.drain(timeout=0):
                # Closing a listener resets every connection the kernel completed but accept()
                # has not taken. Take them first; the final check and close run back to back.
                listener = server.socket
                server.del_channel(server._map)  # listener only; the wake-up trigger stays open
                listening = False
                for _ in range(1024):
                    if not select.select([listener], [], [], 0)[0]:
                        break
                    server.handle_accept()
                listener.close()
            server.asyncore.loop(timeout=0.02, map=server._map, count=1)
            now = time.time()  # waitress stamps channel.last_activity with time.time()
            if not listening and quiet(now):
                break
            if time.monotonic() >= deadline:
                logging.warning('shutdown: connections still active after %.0f s; exiting', shutdown_drain)
                break
    finally:
        # Stop the worker pool after its threads finish their responses. Sockets are not
        # closed here: closing the wake-up pipe under a worker raises EBADF in its logs.
        # Process exit releases them.
        server.task_dispatcher.shutdown(cancel_pending=True, timeout=10)
        app.stopping.set()
        store.close()
        if shutdown_span is not None:
            shutdown_span.end()
        telemetry.shutdown()  # bounded flush; undelivered telemetry is dropped


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    main()
