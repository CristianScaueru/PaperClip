import argparse
import logging
import os
import signal
import threading
from .storage import Store
from .app import App


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['init', 'serve'])
    parser.add_argument('--data', default=os.environ.get('PAPERCLIP_DATA_DIR', '/data'))
    parser.add_argument('--assets', default=os.environ.get('PAPERCLIP_WEB_DIR', 'web/dist'))
    parser.add_argument('--port', type=int, default=8080)
    args = parser.parse_args()
    store = Store(args.data)
    if args.command == 'init':
        store.initialize()
        print('Initialized. Ordinary starts now require this database and marker.')
        return
    from waitress import create_server
    store.start()
    app = App(store, args.assets, os.environ.get('PAPERCLIP_PUBLIC_ORIGIN', 'http://localhost:8080'),
              filter(None, os.environ.get('PAPERCLIP_CORS_ALLOWED_ORIGINS', '').split(',')))
    if not app.ready():
        store.close()
        raise RuntimeError('Readiness failed: ' + app.probe_code)
    server = create_server(app, host='0.0.0.0', port=args.port, threads=8,
                           max_request_body_size=2_097_153, channel_timeout=10,
                           ident='PaperClip', expose_tracebacks=False)
    threading.Thread(target=app.probe_loop, daemon=True).start()
    finished = threading.Event()

    def finish_shutdown():
        # Listener stays open while in-flight requests drain, so new writes get 503
        # rather than connection refused. Only the event loop below closes sockets:
        # closing them from this thread while select() runs raises EBADF.
        if not app.drain(timeout=10):
            logging.warning('shutdown: requests still active after 10 s; closing anyway')
        finished.set()

    def stop(signum, frame):
        app.stopping.set()  # writes now answer 503 (ready() is false)
        threading.Thread(target=finish_shutdown, daemon=True).start()
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        # Same loop waitress's run() uses (pinned waitress==3.0.2 keeps the map in `_map`).
        while not finished.is_set():
            server.asyncore.loop(timeout=0.5, map=server._map, count=1)
    finally:
        # Stop the worker pool after its threads finish their responses. Sockets are not
        # closed here: closing the wake-up pipe under a worker raises EBADF in its logs.
        # Process exit releases them.
        server.task_dispatcher.shutdown(cancel_pending=True, timeout=10)
        app.stopping.set()
        store.close()


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    main()
