"""Small helpers shared by the command-line scripts in ``scripts/``.

They turn common input mistakes (a missing folder, a folder with no case
records) into a one-line message and exit status 2, the usual status for a
usage error, instead of an empty result and exit status 0.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import NoReturn

USAGE_ERROR = 2


def fail(message: str, status: int = USAGE_ERROR) -> NoReturn:
    """Print ``<program>: error: <message>`` to stderr and exit with ``status``."""
    program = Path(sys.argv[0]).name or "truemargin"
    print(f"{program}: error: {message}", file=sys.stderr)
    raise SystemExit(status)


def require_records(directory: Path | str, pattern: str = "*.json") -> list[Path]:
    """Return the files in ``directory`` that match ``pattern``, sorted.

    Exits with status 2 and a one-line message when the folder does not exist
    or holds no matching file, so a mistyped path cannot produce an empty
    result that looks like a successful run.
    """
    directory = Path(directory)
    if not directory.is_dir():
        fail(f"no such directory: {directory}")
    paths = sorted(directory.glob(pattern))
    if not paths:
        fail(f"no case records matching {pattern} in {directory}")
    return paths
