"""Đọc nội dung file ở các nhánh và worktree git khác của cùng repo."""

from __future__ import annotations

import subprocess
from pathlib import Path

GIT_TIMEOUT = 30


def _git(root: Path, *args: str, stdin: str = "") -> bytes:
    """Chạy git tại root, trả stdout. Ném CalledProcessError, OSError hoặc TimeoutExpired khi không chạy được."""
    return subprocess.run(
        ["git", "-C", str(root), *args],
        input=stdin.encode("utf-8"),
        capture_output=True,
        check=True,
        timeout=GIT_TIMEOUT,
    ).stdout


def _branch_texts(root: Path, paths: list[str]) -> list[str]:
    """Nội dung các file trên mọi nhánh local và remote-tracking; mỗi nội dung trùng nhau chỉ trả một lần."""
    commits = sorted(set(_git(root, "for-each-ref", "--format=%(objectname)", "refs/heads", "refs/remotes").decode().split()))
    if not commits:
        return []
    names = "".join(f"{commit}:{path}\n" for commit in commits for path in paths)
    found = [line.split() for line in _git(root, "cat-file", "--batch-check", stdin=names).decode("utf-8", "ignore").splitlines()]
    blobs = sorted({parts[0] for parts in found if len(parts) == 3 and parts[1] == "blob"})
    if not blobs:
        return []
    raw = _git(root, "cat-file", "--batch", stdin="".join(f"{blob}\n" for blob in blobs))
    texts = []
    pos = 0
    for _ in blobs:
        end = raw.index(b"\n", pos)
        size = int(raw[pos:end].split()[2])
        texts.append(raw[end + 1 : end + 1 + size].decode("utf-8", "ignore"))
        pos = end + 1 + size + 1
    return texts


def _worktree_texts(root: Path, paths: list[str]) -> list[str]:
    """Nội dung các file ở những worktree khác, kể cả phần chưa commit."""
    top = Path(_git(root, "rev-parse", "--show-toplevel").decode().strip()).resolve()
    texts = []
    for line in _git(root, "worktree", "list", "--porcelain").decode("utf-8", "ignore").splitlines():
        if not line.startswith("worktree "):
            continue
        worktree = Path(line.removeprefix("worktree "))
        if worktree.resolve() == top:
            continue
        texts += [(worktree / p).read_text(encoding="utf-8", errors="ignore") for p in paths if (worktree / p).is_file()]
    return texts


def other_texts(root: Path, rels: list[str]) -> list[str]:
    """Nội dung các file `rels` (tương đối với root) ở nhánh và worktree khác trên máy.

    Không fetch từ remote. Root không thuộc repo git, máy không có git hoặc git lỗi thì trả danh sách rỗng.
    """
    try:
        prefix = _git(root, "rev-parse", "--show-prefix").decode().strip()
        paths = [prefix + rel for rel in rels]
        return _branch_texts(root, paths) + _worktree_texts(root, paths)
    except (subprocess.SubprocessError, OSError):
        return []
