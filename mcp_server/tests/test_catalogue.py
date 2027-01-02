"""Tool catalogue checks that need no running app: coverage, modes, annotations, no database access."""
import ast
import asyncio
import inspect
import json
import unittest
from pathlib import Path

from . import support  # noqa: F401  (puts the repository root and mcp_server on sys.path)
from mcp import Client

from api.openapi import document_bytes
from paperclip_mcp.server import build_server
from paperclip_mcp.tools import (DELETE, NO_TOOL_OPERATIONS, READ, SPECS, WRITE, NotesTools, Session,
                                 offered_specs)

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / 'mcp_server' / 'paperclip_mcp'
READ_NAMES = {'get_api_entry', 'list_notes', 'search_notes', 'get_note', 'list_folders', 'get_folder',
              'list_folder_notes'}
WRITE_NAMES = {'create_note', 'update_note', 'move_note', 'create_folder', 'rename_folder'}
DELETE_NAMES = {'delete_note', 'delete_folder'}


def listed_tools(read_only=False, enable_delete=False):
    """The tools the real MCP server lists over the SDK (in-process client, same protocol path)."""
    server = build_server(Session('http://127.0.0.1:9/api/'), read_only=read_only, enable_delete=enable_delete)

    async def fetch():
        async with Client(server) as client:
            return (await client.list_tools()).tools

    return asyncio.run(fetch())


class CatalogueTests(unittest.TestCase):

    def test_every_api_operation_has_a_tool_except_the_excluded_ones(self):
        document = json.loads(document_bytes())  # generated from the API code, as served
        operations = {op['operationId'] for item in document['paths'].values()
                      for method, op in item.items() if method in ('get', 'put', 'post', 'delete')}
        covered = {spec.operation for spec in SPECS}
        missing = (operations - NO_TOOL_OPERATIONS) - covered
        self.assertEqual(missing, set(), 'OpenAPI operations with no tool')
        self.assertEqual(covered - operations, set(), 'tools that name no OpenAPI operation')
        self.assertLessEqual(NO_TOOL_OPERATIONS, operations, 'excluded names that the document does not list')

    def test_each_tool_name_is_unique_and_matches_a_method(self):
        names = [spec.name for spec in SPECS]
        self.assertEqual(len(names), len(set(names)))
        for spec in SPECS:
            self.assertTrue(callable(getattr(NotesTools, spec.name, None)), spec.name)

    def test_tool_methods_take_no_overwrite_switch(self):
        for spec in SPECS:
            parameters = set(inspect.signature(getattr(NotesTools, spec.name)).parameters)
            for forbidden in ('force', 'overwrite', 'ignore_revision', 'if_match', 'etag'):
                self.assertNotIn(forbidden, parameters, spec.name)

    def test_read_only_mode_offers_only_list_search_and_read_tools(self):
        offered = {tool.name for tool in listed_tools(read_only=True, enable_delete=True)}
        self.assertEqual(offered, READ_NAMES)

    def test_default_mode_offers_reads_and_writes_but_not_deletes(self):
        offered = {tool.name for tool in listed_tools()}
        self.assertEqual(offered, READ_NAMES | WRITE_NAMES)

    def test_deletes_are_offered_only_when_explicitly_enabled(self):
        offered = {tool.name for tool in listed_tools(enable_delete=True)}
        self.assertEqual(offered, READ_NAMES | WRITE_NAMES | DELETE_NAMES)

    def test_read_only_wins_over_enable_delete(self):
        names = {spec.name for spec in offered_specs(read_only=True, enable_delete=True)}
        self.assertFalse(names & (WRITE_NAMES | DELETE_NAMES))
        self.assertNotIn('delete_note', names)
        self.assertNotIn('delete_folder', names)

    def test_annotations_mark_writes_and_deletes(self):
        tools = {tool.name: tool for tool in listed_tools(enable_delete=True)}
        for name in READ_NAMES:
            self.assertTrue(tools[name].annotations.read_only_hint, name)
        for name in WRITE_NAMES:
            self.assertFalse(tools[name].annotations.read_only_hint, name)
            self.assertFalse(tools[name].annotations.destructive_hint, name)
        for name in DELETE_NAMES:
            self.assertFalse(tools[name].annotations.read_only_hint, name)
            self.assertTrue(tools[name].annotations.destructive_hint, name)

    def test_descriptions_say_writes_and_permanent_deletes(self):
        tools = {tool.name: tool for tool in listed_tools(enable_delete=True)}
        for name in WRITE_NAMES:
            self.assertIn('Writes to the notes app', tools[name].description, name)
        for name in READ_NAMES:
            self.assertIn('Read-only', tools[name].description, name)
        self.assertIn('PERMANENTLY DELETE', tools['delete_note'].description)
        self.assertIn('cannot be undone', tools['delete_note'].description)
        self.assertIn('PERMANENTLY DELETE', tools['delete_folder'].description)

    def test_server_instructions_warn_about_missing_authentication_and_untrusted_text(self):
        from paperclip_mcp.server import INSTRUCTIONS
        self.assertIn('no authentication', INSTRUCTIONS)
        self.assertIn('untrusted', INSTRUCTIONS)

    def test_server_package_imports_no_database_code(self):
        """Criterion 9: the server needs only the API entry URL and never opens the database file."""
        forbidden = {'sqlite3', 'api', 'api.storage', 'storage'}
        for path in sorted(PACKAGE.glob('*.py')):
            tree = ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [node.module or '']
                for name in names:
                    root = name.split('.')[0]
                    self.assertNotIn(root, forbidden, f'{path.name} imports {name}')
                    self.assertNotIn(name, forbidden, f'{path.name} imports {name}')


if __name__ == '__main__':
    unittest.main()
