"""Loads the link-following client from examples/python_client/ (stdlib only, no database code)."""
import sys
from pathlib import Path

CLIENT_DIR = Path(__file__).resolve().parents[2] / 'examples' / 'python_client'
if str(CLIENT_DIR) not in sys.path:
    sys.path.insert(0, str(CLIENT_DIR))

import paperclip_client as pc  # noqa: E402

__all__ = ['pc']
