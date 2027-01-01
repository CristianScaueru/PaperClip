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
    def stop(signum, frame):
        app.stopping.set()
        # close listener, drain application workers; supervisor retains 30s grace.
        server.close()
        server.task_dispatcher.shutdown(cancel_pending=True, timeout=10)
        store.close()
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    try:
        server.run()
    finally:
        app.stopping.set()
        store.close()


if __name__ == '__main__':
    logging.basicConfig(level=logging.INFO)
    main()
