"""Cisco Advisory Impact Analyzer — check a Cisco advisory bundle against your inventory.

Distributed as a uv tool; the on-PATH command is `caia`
(entry point: :func:`caia.cli.main`).
"""

from __future__ import annotations

from caia.version import read_installed_version

__all__ = ["__version__"]

__version__ = read_installed_version() or "unknown"
