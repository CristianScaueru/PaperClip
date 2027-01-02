"""Tool behaviour against a real PaperClip App (in-process tools, then the MCP protocol path for errors)."""
import asyncio
import json
import re
from urllib.parse import urljoin
import unittest

from mcp import Client
from mcp.server.mcpserver.exceptions import ToolError

from paperclip_mcp.server import build_server
from paperclip_mcp.tools import NotesTools, Session
from . import support  # noqa: F401  (sets up sys.path for the app and the MCP package)
from .support import LiveApp, LostReplies, make_client, make_tools


class ToolFlowTests(unittest.TestCase):
    """Criteria 3, 4, 5 and 8 through the tool functions."""

    @classmethod
    def setUpClass(cls):
        cls.live = LiveApp().__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.live.__exit__(None, None, None)

    def setUp(self):
        self.tools = make_tools(self.live.entry)
        self.api = make_client(self.live.entry)

    def assertToolError(self, fn, *args, contains=None, **kwargs):
        with self.assertRaises(ToolError) as caught:
            fn(*args, **kwargs)
        message = str(caught.exception)
        if contains:
            self.assertIn(contains, message)
        return message

    def test_full_note_and_folder_cycle_matches_the_api(self):
        folder = self.tools.create_folder('Cycle folder')
        note = self.tools.create_note('Cycle alpha', 'first body')
        self.assertEqual(note['title'], 'Cycle alpha')
        self.assertTrue(note['href'].startswith('/api/v1/notes/'))

        read = self.tools.get_note(note['href'])
        self.assertEqual(read['content'], 'first body')
        self.assertEqual(read['revision'], note['revision'])

        edited = self.tools.update_note(note['href'], read['revision'], 'Cycle alpha edited', 'second body')
        self.assertNotEqual(edited['revision'], read['revision'])

        moved = self.tools.move_note(note['href'], edited['revision'], folder['id'])
        self.assertEqual(moved['folderId'], folder['id'])

        hits = self.tools.search_notes('second body')
        self.assertIn(note['id'], [item['id'] for item in hits['items']])

        inside = self.tools.list_folder_notes(folder['href'])
        self.assertEqual([item['id'] for item in inside['items']], [note['id']])

        # The same note through the API client: the tools must report what the API holds.
        from_api = self.api.get(urljoin(self.live.entry, note['href']))
        self.assertEqual(from_api.doc['title'], 'Cycle alpha edited')
        self.assertEqual(from_api.doc['content'], 'second body')
        self.assertEqual(from_api.doc['folderId'], folder['id'])

        deleted = self.tools.delete_note(note['href'], moved['revision'])
        self.assertEqual(deleted, {'deleted': True, 'id': note['id']})
        self.assertToolError(self.tools.get_note, note['href'], contains='not_found')
        self.tools.delete_folder(folder['href'], self.tools.get_folder(folder['href'])['revision'])

    def test_stale_revision_is_refused_and_nothing_changes(self):
        note = self.tools.create_note('Stale check', 'version one')
        first = note['revision']
        self.tools.update_note(note['href'], first, 'Stale check', 'version two')

        message = self.assertToolError(self.tools.update_note, note['href'], first, 'Stale check',
                                       'must not land', contains='revision_conflict')
        self.assertIn('Nothing was saved', message)
        self.assertEqual(self.tools.get_note(note['href'])['content'], 'version two')

        self.assertToolError(self.tools.move_note, note['href'], first, None, contains='revision_conflict')
        self.assertToolError(self.tools.delete_note, note['href'], first, contains='revision_conflict')
        self.assertEqual(self.tools.get_note(note['href'])['content'], 'version two')

    def test_folder_rename_with_stale_revision_is_refused(self):
        folder = self.tools.create_folder('Rename check')
        self.tools.rename_folder(folder['href'], folder['revision'], 'Rename check two')
        self.assertToolError(self.tools.rename_folder, folder['href'], folder['revision'], 'Rename check three',
                             contains='revision_conflict')
        self.assertEqual(self.tools.get_folder(folder['href'])['name'], 'Rename check two')
        self.tools.delete_folder(folder['href'], self.tools.get_folder(folder['href'])['revision'])

    def test_repeated_create_after_a_lost_reply_creates_one_note(self):
        """Criterion 5: the reply is lost on every attempt, so the tool reports an unknown outcome."""
        lossy = LostReplies()
        lossy.lose('POST', count=10)
        tools = make_tools(self.live.entry, transport=lossy)
        message = self.assertToolError(tools.create_note, 'Lost once', 'body once', contains='unknown')
        key = re.search(r'idempotency_key "([^"]+)"', message).group(1)

        retried = self.tools.create_note('Lost once', 'body once', idempotency_key=key)
        again = self.tools.create_note('Lost once', 'body once', idempotency_key=key)
        self.assertEqual(retried['id'], again['id'])

        titles = [item['title'] for item in self.api.iter_items(self.api.list_notes(limit=100))]
        self.assertEqual(titles.count('Lost once'), 1)

    def test_single_lost_reply_is_recovered_inside_one_tool_call(self):
        lossy = LostReplies()
        lossy.lose('POST', count=1)
        tools = make_tools(self.live.entry, transport=lossy)
        created = tools.create_note('Lost reply recovered', 'body')
        self.assertEqual(created['title'], 'Lost reply recovered')
        titles = [item['title'] for item in self.api.iter_items(self.api.list_notes(limit=100))]
        self.assertEqual(titles.count('Lost reply recovered'), 1)

    def test_lost_reply_on_a_write_reports_unknown_outcome_instead_of_resending(self):
        note = self.tools.create_note('Put lost', 'before')
        lossy = LostReplies()
        lossy.lose('PUT', count=1)
        tools = make_tools(self.live.entry, transport=lossy)
        self.assertToolError(tools.update_note, note['href'], note['revision'], 'Put lost', 'after',
                             contains='did not confirm')

    def test_errors_are_short_and_carry_the_problem_code(self):
        """Criterion 8: code and short text only; no traceback, no file path."""
        message = self.assertToolError(self.tools.get_note, '/api/v1/notes/does-not-exist', contains='not_found')
        self.assertNoInternals(message)
        message = self.assertToolError(self.tools.create_note, 'x' * 201, 'body', contains='validation_failed')
        self.assertIn('title', message)
        self.assertNoInternals(message)

    def test_unexpected_failures_report_only_the_exception_type(self):
        def broken():
            raise RuntimeError('/srv/secret/path and a note body')
        session = Session(self.live.entry, make_client=broken)
        tools = NotesTools(session)
        message = self.assertToolError(tools.list_notes, contains='unexpectedly')
        self.assertNotIn('secret', message)
        self.assertNoInternals(message)

    def test_href_must_name_a_note_or_folder_of_this_app(self):
        bad = ['/api/docs', 'http://evil.example/api/v1/notes/abc', '/api/v1/notes/abc/../../folders',
               '/api/v1/notes/abc?x=1', '', '/health/ready', '/api/v1/notes/']
        for href in bad:
            with self.subTest(href=href):
                self.assertToolError(self.tools.get_note, href, contains='href')

    def test_revision_must_be_the_quoted_etag_from_a_read(self):
        note = self.tools.create_note('Revision format', 'body')
        self.assertToolError(self.tools.update_note, note['href'], 'no-quotes', 'x', 'y', contains='revision')
        self.assertToolError(self.tools.update_note, note['href'], '"a" "b"', 'x', 'y', contains='revision')

    def test_limits_and_scope_are_validated(self):
        self.assertToolError(self.tools.list_notes, 0, contains='limit')
        self.assertToolError(self.tools.list_notes, 101, contains='limit')
        self.assertToolError(self.tools.search_notes, '   ', contains='query')
        self.assertToolError(self.tools.search_notes, 'x', 'everything', contains='scope')

    def test_list_notes_reports_more_when_a_next_page_exists(self):
        for index in range(3):
            self.tools.create_note(f'Paging {index}', 'body')
        page = self.tools.list_notes(limit=1)
        self.assertEqual(len(page['items']), 1)
        self.assertTrue(page['more'])

    def test_create_note_with_a_bad_idempotency_key_is_refused_before_sending(self):
        self.assertToolError(self.tools.create_note, 'Bad key', 'body', idempotency_key='short',
                             contains='idempotency_key')

    def test_get_api_entry_returns_the_entry_links(self):
        rels = {link['rel'] for link in self.tools.get_api_entry()['links']}
        self.assertTrue({'notes', 'folders', 'search', 'create-note'} <= rels)

    def assertNoInternals(self, message):
        for marker in ('Traceback', 'File "', '/home/', '/tmp/', '.py', 'RuntimeError'):
            self.assertNotIn(marker, message)
        self.assertLess(len(message), 400)


class ToolErrorsOverProtocolTests(unittest.TestCase):
    """Criterion 8 on the wire: a failed tool call comes back as an error result with the code in it."""

    @classmethod
    def setUpClass(cls):
        cls.live = LiveApp().__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.live.__exit__(None, None, None)

    def test_conflict_is_an_error_result_with_the_code(self):
        server = build_server(Session(self.live.entry, make_client=lambda: make_client(self.live.entry)),
                              enable_delete=True)

        async def run():
            async with Client(server) as client:
                created = json.loads((await client.call_tool('create_note', {'title': 'Wire', 'content': 'a'}))
                                     .content[0].text)
                stale = await client.call_tool('update_note', {
                    'href': created['href'], 'revision': '"not-the-revision"', 'title': 'Wire', 'content': 'b'})
                return stale

        result = asyncio.run(run())
        self.assertTrue(result.is_error)
        text = result.content[0].text
        self.assertIn('revision', text)
        self.assertNotIn('Traceback', text)


if __name__ == '__main__':
    unittest.main()
