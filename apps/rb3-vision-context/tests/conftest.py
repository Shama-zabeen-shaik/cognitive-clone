"""Shared test fixtures for rb3-vision-context tests."""

from __future__ import annotations

import sys
import os

# Add backend to path for imports
_backend_root = os.path.join(
    os.path.dirname(__file__), "..", "..", "windows-control-surface", "backend"
)
if _backend_root not in sys.path:
    sys.path.insert(0, _backend_root)

# Add src to path
_src_root = os.path.join(os.path.dirname(__file__), "..", "src")
if _src_root not in sys.path:
    sys.path.insert(0, _src_root)
