"""Tests for workspace-scoped file and search tools."""

from __future__ import annotations

from pathlib import Path

import pytest

from codemate.tools import (
    ToolError,
    ToolExecutor,
    edit_file,
    list_files,
    read_file,
    resolve_safe_path,
    search_text,
    write_file,
)


def test_resolve_safe_path_blocks_traversal(tmp_path: Path) -> None:
    with pytest.raises(ToolError, match="outside workspace"):
        resolve_safe_path(tmp_path, "../outside.txt")


def test_write_and_read_file(tmp_path: Path) -> None:
    msg = write_file(tmp_path, "src/hello.py", "print('hello')\nprint('world')\n")
    assert "src/hello.py" in msg

    content = read_file(tmp_path, "src/hello.py")
    assert "   1 | print('hello')" in content
    assert "   2 | print('world')" in content


def test_read_file_line_range(tmp_path: Path) -> None:
    write_file(tmp_path, "lines.txt", "a\nb\nc\nd\n")
    partial = read_file(tmp_path, "lines.txt", start_line=2, end_line=3)
    assert "   2 | b" in partial
    assert "   3 | c" in partial
    assert "a" not in partial
    assert "d" not in partial


def test_edit_file_replaces_unique_text(tmp_path: Path) -> None:
    write_file(tmp_path, "app.py", "def add(a, b):\n    return a - b\n")
    msg = edit_file(tmp_path, "app.py", "return a - b", "return a + b")
    assert "Updated app.py" in msg
    assert "return a + b" in (tmp_path / "app.py").read_text(encoding="utf-8")


def test_edit_file_errors_on_missing_or_ambiguous_text(tmp_path: Path) -> None:
    write_file(tmp_path, "dup.py", "x = 1\nx = 1\n")
    with pytest.raises(ToolError, match="appears 2 times"):
        edit_file(tmp_path, "dup.py", "x = 1", "x = 2")
    with pytest.raises(ToolError, match="not found"):
        edit_file(tmp_path, "dup.py", "y = 9", "y = 0")


def test_list_and_search_files(tmp_path: Path) -> None:
    write_file(tmp_path, "pkg/mod.py", "def greet():\n    return 'hi'\n")
    write_file(tmp_path, ".git/config", "ignored")

    listing = list_files(tmp_path)
    assert "pkg/mod.py" in listing
    assert ".git" not in listing

    hits = search_text(tmp_path, "greet")
    assert "pkg/mod.py:1: def greet():" in hits


def test_tool_executor_respects_confirmation(tmp_path: Path) -> None:
    executor = ToolExecutor(tmp_path, confirm_write=lambda _t, _p, _d: False)
    result = executor.execute("write_file", {"path": "blocked.txt", "content": "nope"})
    assert "declined" in result
    assert not (tmp_path / "blocked.txt").exists()
