"""Helpers for opening a Relate single-file store."""

from __future__ import annotations

import shutil
from pathlib import Path

import relate

PathLike = str | Path

# Paths are relative to the repository root. Demo runs must use the working
# copy; the committed snapshot is only replaced by the explicit seed script.
DEFAULT_COMMITTED_STORE = Path("demo") / "store.rl"
DEFAULT_WORK_STORE = Path("demo") / "work" / "store.rl"


def repo_root() -> Path:
    """Return the repository root (two levels above this package file)."""
    return Path(__file__).resolve().parents[2]


def store_path(path: PathLike) -> Path:
    return Path(path)


def resolved_store(path: PathLike, *, root: Path | None = None) -> Path:
    target = store_path(path)
    if not target.is_absolute():
        target = (root or repo_root()) / target
    return target


def committed_store_path(*, root: Path | None = None) -> Path:
    return (root or repo_root()) / DEFAULT_COMMITTED_STORE


def work_store_path(*, root: Path | None = None) -> Path:
    return (root or repo_root()) / DEFAULT_WORK_STORE


def is_committed_store(path: PathLike, *, root: Path | None = None) -> bool:
    return resolved_store(path, root=root).resolve() == committed_store_path(root=root).resolve()


def require_writable_store(path: PathLike, *, root: Path | None = None) -> Path:
    """Return the resolved path, or raise if it is the committed snapshot."""
    target = resolved_store(path, root=root)
    if is_committed_store(target, root=root):
        raise PermissionError(
            "Refusing to write the committed demo/store.rl. "
            "Use the working copy (demo/work/store.rl) and run scripts/reset.py first."
        )
    return target


def reset_work_store(*, root: Path | None = None, work: PathLike | None = None) -> Path:
    """Replace the working copy with a byte-for-byte copy of the committed store."""
    base = root or repo_root()
    src = committed_store_path(root=base)
    if not src.is_file():
        raise FileNotFoundError(f"committed store is missing: {src}")
    dst = resolved_store(work or DEFAULT_WORK_STORE, root=base)
    if is_committed_store(dst, root=base):
        raise PermissionError("refusing to treat the committed store as a working copy")
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return dst


def ensure_work_store(*, root: Path | None = None, work: PathLike | None = None) -> Path:
    """Return the working copy, copying the committed store if it is absent."""
    base = root or repo_root()
    dst = resolved_store(work or DEFAULT_WORK_STORE, root=base)
    if not dst.exists():
        return reset_work_store(root=base, work=dst)
    return dst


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
