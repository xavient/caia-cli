"""Cisco Advisory Impact Analyzer — fleet-wide firewall impact analysis, straight from Cisco.

Distributed as a uv tool; the on-PATH command is `caia`
(entry point: :func:`caia.cli.main`).
"""

from __future__ import annotations

from caia.version import read_installed_version

__all__ = ["__version__"]

__version__ = read_installed_version() or "unknown"
