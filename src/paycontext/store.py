"""Helpers for opening a Relate single-file store."""

from __future__ import annotations

from pathlib import Path

import relate

PathLike = str | Path


def store_path(path: PathLike) -> Path:
    return Path(path)


def remove_store(path: PathLike) -> None:
    """Delete a single-file `.rl` store if it exists.

    Relate's single-file mode keeps the graph in one `.rl` file (no sidecar
    directory). This only unlinks that file.
    """
    target = store_path(path)
    if target.exists():
        if target.is_dir():
            raise IsADirectoryError(
                f"{target} is a directory; this project uses a single .rl file"
            )
        target.unlink()


def connect_store(path: PathLike, *, read_only: bool = False, fresh: bool = False):
    """Open a Relate store at `path`.

    If `fresh` is true, any existing file is removed first so seed data can be
    regenerated. `fresh` cannot be combined with `read_only`.
    """
    if fresh and read_only:
        raise ValueError("fresh=True cannot be combined with read_only=True")
    target = store_path(path)
    if fresh:
        remove_store(target)
    target.parent.mkdir(parents=True, exist_ok=True)
    return relate.connect(str(target), read_only=read_only)


def engine_versions(conn=None) -> list[dict]:
    """Return rows from `CALL dbms.components()` (name, versions, edition)."""
    owns = conn is None
    if owns:
        conn = relate.connect(":memory:")
    try:
        cur = conn.execute(
            "CALL dbms.components() YIELD name, versions, edition "
            "RETURN name, versions, edition"
        )
        return [dict(row) for row in cur.fetchall()]
    finally:
        if owns:
            conn.close()
