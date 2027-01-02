"""Run the MCP server over stdio:  python -m paperclip_mcp --api-url http://127.0.0.1:8080/api/

Standard output carries the MCP protocol, so this module writes nothing to it. Logs go to standard error.
"""
import argparse
import os
import sys
from urllib.parse import urlsplit

from .server import build_server
from .tools import Session


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog='python -m paperclip_mcp',
                                     description='MCP server for a PaperClip notes app, over stdio.')
    parser.add_argument('--api-url', default=os.environ.get('PAPERCLIP_API_URL'),
                        help='API entry URL ending in /api/, for example http://127.0.0.1:8080/api/ '
                             '(default: $PAPERCLIP_API_URL)')
    parser.add_argument('--read-only', action='store_true',
                        help='offer only the list, search and read tools')
    parser.add_argument('--enable-delete', action='store_true',
                        help='offer the two permanent delete tools (ignored with --read-only)')
    args = parser.parse_args(argv)
    if not args.api_url:
        parser.error('give --api-url or set PAPERCLIP_API_URL')
    parts = urlsplit(args.api_url)
    if parts.scheme not in ('http', 'https') or not parts.netloc or not parts.path.endswith('/api/'):
        parser.error('--api-url must be an http or https URL whose path ends in /api/')
    return args


def main(argv=None):
    args = parse_args(argv)
    session = Session(args.api_url)
    server = build_server(session, read_only=args.read_only, enable_delete=args.enable_delete)
    sys.stderr.write('paperclip-notes MCP server starting on stdio\n')
    server.run('stdio')


if __name__ == '__main__':
    main()
