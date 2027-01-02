"""CI check (LOC-81, slice 9B): the MCP server over stdio against an API that was started separately.

The CI job `mcp-server` starts `python -m api serve` on a fresh store, then runs this module with
PAPERCLIP_MCP_STARTED_API set to that app's entry URL. It is deliberately not discovered by
`unittest discover` (the file name does not start with test_), so a local run without the variable
cannot pass by accident. A missing variable is an error, never a skip.

Run from mcp_server/ with the dependencies installed:
    PAPERCLIP_MCP_STARTED_API=http://127.0.0.1:8080/api/ python3 -m unittest -v tests.started_api_check
"""
import asyncio
import json
import os
import unittest

from . import support  # noqa: F401  (puts the repository root and mcp_server on sys.path)
from mcp import Client

from .test_stdio import READ_NAMES, WRITE_NAMES, DELETE_NAMES, run_session, server_parameters

ENTRY = os.environ['PAPERCLIP_MCP_STARTED_API']  # KeyError (a failure) when the CI job forgot to start the API


def tool_names(params):
    async def action(client):
        return {tool.name for tool in (await client.list_tools()).tools}
    return run_session(params, action)


class StartedApiCheck(unittest.TestCase):

    def test_handshake_and_tool_lists_for_each_mode(self):
        self.assertEqual(tool_names(server_parameters(ENTRY)), READ_NAMES | WRITE_NAMES)
        self.assertEqual(tool_names(server_parameters(ENTRY, '--enable-delete')),
                         READ_NAMES | WRITE_NAMES | DELETE_NAMES)
        self.assertEqual(tool_names(server_parameters(ENTRY, '--read-only')), READ_NAMES)

    def test_note_round_trip_through_tools_over_stdio(self):
        # Creates, reads, edits and deletes one note of its own. The started app is a fresh store in CI.
        params = server_parameters(ENTRY, '--enable-delete')
        title = 'CI started-API check'

        async def action(client):
            async def call(name, arguments):
                result = await client.call_tool(name, arguments)
                return result.is_error, json.loads(result.content[0].text) if not result.is_error else result.content[0].text

            created_error, note = await call('create_note', {'title': title, 'content': 'first'})
            self.assertFalse(created_error, note)
            read_error, current = await call('get_note', {'href': note['href']})
            self.assertFalse(read_error, current)
            edited_error, edited = await call('update_note', {'href': note['href'], 'revision': current['revision'],
                                                               'title': title, 'content': 'second'})
            self.assertFalse(edited_error, edited)
            # The old revision is now stale: the server must refuse it and keep the note.
            stale_error, stale = await call('update_note', {'href': note['href'], 'revision': current['revision'],
                                                             'title': title, 'content': 'stale overwrite'})
            self.assertTrue(stale_error)
            self.assertIn('revision_conflict', stale)
            after_error, after = await call('get_note', {'href': note['href']})
            self.assertFalse(after_error, after)
            self.assertEqual(after['content'], 'second')
            deleted_error, deleted = await call('delete_note', {'href': note['href'], 'revision': after['revision']})
            self.assertFalse(deleted_error, deleted)
            gone_error, gone = await call('get_note', {'href': note['href']})
            self.assertTrue(gone_error)
            self.assertNotIn('Traceback', gone)
            return True

        self.assertTrue(run_session(params, action))


if __name__ == '__main__':
    unittest.main()
