"""MCP server for the PaperClip notes app (LOC-77, slice 9A).

The server speaks MCP over stdio and calls the app only through its public HTTP API, starting at
the entry URL (for example http://127.0.0.1:8080/api/). It never opens the database file.
"""
__version__ = '0.1.0'
