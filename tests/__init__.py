"""Test package.

Making `tests` a package lets test modules share fixtures via `tests.fixtures.*`.
`python -m unittest discover -s tests` (the command CI runs) still works: unittest sees
the package and sets the top-level directory to the repository root automatically.
"""
