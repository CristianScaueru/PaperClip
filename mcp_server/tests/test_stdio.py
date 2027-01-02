"""Criterion 1: a standard MCP client starts the server as a subprocess over stdio, shakes hands and lists tools."""
import asyncio
import json
import os
import socket
import sys
import unittest
from pathlib import Path

from mcp import Client, StdioServerParameters

from . import support  # noqa: F401  (sets up sys.path)
from .support import LiveApp

SERVER_DIR = Path(__file__).resolve().parents[1]
READ_NAMES = {'get_api_entry', 'list_notes', 'search_notes', 'get_note', 'list_folders', 'get_folder',
              'list_folder_notes'}
WRITE_NAMES = {'create_note', 'update_note', 'move_note', 'create_folder', 'rename_folder'}
DELETE_NAMES = {'delete_note', 'delete_folder'}


def server_parameters(entry, *flags):
    return StdioServerParameters(
        command=sys.executable,
        args=['-m', 'paperclip_mcp', '--api-url', entry, *flags],
        cwd=str(SERVER_DIR),
        # The subprocess gets a clean environment plus PYTHONPATH, so it finds the same installed packages.
        env={'PYTHONPATH': os.environ.get('PYTHONPATH', '')},
    )


def run_session(params, action):
    async def main():
        async with Client(params) as client:
            return await action(client)
    return asyncio.run(main())


class StdioTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.live = LiveApp().__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.live.__exit__(None, None, None)

    def test_handshake_and_tool_list_over_stdio_in_read_only_mode(self):
        params = server_parameters(self.live.entry, '--read-only', '--enable-delete')

        async def action(client):
            return (await client.list_tools()).tools

        names = {tool.name for tool in run_session(params, action)}
        self.assertEqual(names, READ_NAMES)

    def test_default_mode_round_trip_over_stdio(self):
        params = server_parameters(self.live.entry)

        async def action(client):
            tools = {tool.name for tool in (await client.list_tools()).tools}
            created = await client.call_tool('create_note', {'title': 'Over stdio', 'content': 'from the client'})
            note = json.loads(created.content[0].text)
            read = await client.call_tool('get_note', {'href': note['href']})
            return tools, created.is_error, json.loads(read.content[0].text)

        tools, is_error, note = run_session(params, action)
        self.assertEqual(tools, READ_NAMES | WRITE_NAMES)
        self.assertFalse(is_error)
        self.assertEqual(note['title'], 'Over stdio')
        self.assertEqual(note['content'], 'from the client')

    def test_delete_tools_appear_only_with_the_flag(self):
        params = server_parameters(self.live.entry, '--enable-delete')

        async def action(client):
            return {tool.name for tool in (await client.list_tools()).tools}

        self.assertEqual(run_session(params, action), READ_NAMES | WRITE_NAMES | DELETE_NAMES)

    def test_server_starts_and_answers_when_the_app_is_down(self):
        """The entry is read on the first tool call, so the handshake works even with no app running."""
        with socket.socket() as probe:
            probe.bind(('127.0.0.1', 0))
            closed_port = probe.getsockname()[1]
        params = server_parameters(f'http://127.0.0.1:{closed_port}/api/', '--read-only')

        async def action(client):
            names = {tool.name for tool in (await client.list_tools()).tools}
            result = await client.call_tool('list_notes', {'limit': 5})
            return names, result

        names, result = run_session(params, action)
        self.assertEqual(names, READ_NAMES)
        self.assertTrue(result.is_error)
        self.assertIn('did not confirm', result.content[0].text)
        self.assertNotIn('Traceback', result.content[0].text)

    def test_server_refuses_a_missing_api_url(self):
        import subprocess
        completed = subprocess.run([sys.executable, '-m', 'paperclip_mcp'], cwd=str(SERVER_DIR),
                                   capture_output=True, text=True, env={'PYTHONPATH': os.environ.get('PYTHONPATH', '')})
        self.assertNotEqual(completed.returncode, 0)
        self.assertIn('--api-url', completed.stderr)
        self.assertEqual(completed.stdout, '')


if __name__ == '__main__':
    unittest.main()
