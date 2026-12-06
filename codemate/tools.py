"""Workspace-scoped file and search tools for the coding assistant."""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any, Callable

IGNORED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "node_modules",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "dist",
    "build",
}

MAX_FILE_BYTES = 200_000
MAX_SEARCH_RESULTS = 50


class ToolError(Exception):
    """Raised when a tool operation fails safely."""


def resolve_safe_path(workspace_root: Path, target_path: str) -> Path:
    """Resolve a relative or workspace path, blocking traversal outside workspace_root."""
    root = workspace_root.resolve()
    candidate = Path(target_path)
    resolved = candidate.resolve() if candidate.is_absolute() else (root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise ToolError(
            f"Access denied: '{target_path}' resolves outside workspace '{root}'."
        ) from exc
    return resolved


def _is_ignored(path: Path, root: Path) -> bool:
    rel_parts = path.relative_to(root).parts
    return any(part in IGNORED_DIRS or part.endswith(".egg-info") for part in rel_parts)


def make_diff(old_text: str, new_text: str, filename: str) -> str:
    """Generate a unified diff string between old_text and new_text."""
    diff_lines = difflib.unified_diff(
        old_text.splitlines(keepends=True),
        new_text.splitlines(keepends=True),
        fromfile=f"a/{filename}",
        tofile=f"b/{filename}",
    )
    return "".join(diff_lines)


def list_files(workspace_root: Path, directory: str = ".", max_depth: int = 3) -> str:
    """List files and directories under a workspace directory."""
    root = workspace_root.resolve()
    target = resolve_safe_path(root, directory)
    if not target.exists():
        raise ToolError(f"Directory not found: {directory}")
    if not target.is_dir():
        raise ToolError(f"Not a directory: {directory}")

    lines: list[str] = []
    base_depth = len(target.parts)
    for item in sorted(target.rglob("*")):
        if _is_ignored(item, root):
            continue
        depth = len(item.parts) - base_depth
        if depth > max_depth:
            continue
        rel = item.relative_to(root).as_posix()
        suffix = "/" if item.is_dir() else ""
        lines.append(f"{rel}{suffix}")
        if len(lines) >= 200:
            lines.append("... (truncated at 200 entries)")
            break

    return "\n".join(lines) if lines else "(empty directory)"


def read_file(
    workspace_root: Path,
    path: str,
    start_line: int | None = None,
    end_line: int | None = None,
) -> str:
    """Read a text file with 1-based line numbers."""
    target = resolve_safe_path(workspace_root, path)
    if not target.exists():
        raise ToolError(f"File not found: {path}")
    if not target.is_file():
        raise ToolError(f"Not a file: {path}")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise ToolError(
            f"File '{path}' is too large ({target.stat().st_size} bytes). "
            f"Use start_line/end_line or inspect smaller files."
        )

    try:
        content = target.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise ToolError(f"Cannot read binary or non-UTF-8 file: {path}") from exc

    all_lines = content.splitlines()
    start = max(1, start_line or 1)
    end = min(len(all_lines), end_line or len(all_lines))
    if start > end and all_lines:
        raise ToolError(f"Invalid line range: {start}..{end}")

    numbered = [
        f"{idx:4d} | {all_lines[idx - 1]}"
        for idx in range(start, end + 1)
    ]
    return "\n".join(numbered) if numbered else "(empty file)"


def preview_write(workspace_root: Path, path: str, content: str) -> tuple[Path, str]:
    """Compute target path and unified diff preview for writing a file."""
    root = workspace_root.resolve()
    target = resolve_safe_path(root, path)
    rel = target.relative_to(root).as_posix()
    old_content = target.read_text(encoding="utf-8") if target.exists() else ""
    diff = make_diff(old_content, content, rel)
    return target, diff


def write_file(workspace_root: Path, path: str, content: str) -> str:
    """Write content to a file, creating parent directories if needed."""
    target, _ = preview_write(workspace_root, path, content)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    rel = target.relative_to(workspace_root.resolve()).as_posix()
    return f"Wrote {len(content)} characters to {rel}."


def preview_edit(
    workspace_root: Path, path: str, old_text: str, new_text: str
) -> tuple[Path, str, str]:
    """Validate an edit and return (target_path, updated_content, unified_diff)."""
    root = workspace_root.resolve()
    target = resolve_safe_path(root, path)
    if not target.exists() or not target.is_file():
        raise ToolError(f"File not found: {path}")

    current = target.read_text(encoding="utf-8")
    count = current.count(old_text)
    if count == 0:
        raise ToolError(
            f"Target text not found in '{path}'. Read the file first to match exact text."
        )
    if count > 1:
        raise ToolError(
            f"Target text appears {count} times in '{path}'. Provide more surrounding context."
        )

    updated = current.replace(old_text, new_text, 1)
    rel = target.relative_to(root).as_posix()
    diff = make_diff(current, updated, rel)
    return target, updated, diff


def edit_file(
    workspace_root: Path, path: str, old_text: str, new_text: str
) -> str:
    """Replace an exact occurrence of old_text with new_text in a file."""
    target, updated, _ = preview_edit(workspace_root, path, old_text, new_text)
    target.write_text(updated, encoding="utf-8")
    rel = target.relative_to(workspace_root.resolve()).as_posix()
    return f"Updated {rel}."


def search_text(workspace_root: Path, query: str, directory: str = ".") -> str:
    """Search for a case-insensitive substring across text files in the workspace."""
    if not query:
        raise ToolError("Search query cannot be empty.")

    root = workspace_root.resolve()
    target = resolve_safe_path(root, directory)
    if not target.exists() or not target.is_dir():
        raise ToolError(f"Directory not found: {directory}")

    q_lower = query.lower()
    matches: list[str] = []

    for item in sorted(target.rglob("*")):
        if not item.is_file() or _is_ignored(item, root):
            continue
        if item.stat().st_size > MAX_FILE_BYTES:
            continue
        try:
            text = item.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue

        rel = item.relative_to(root).as_posix()
        for line_no, line in enumerate(text.splitlines(), start=1):
            if q_lower in line.lower():
                matches.append(f"{rel}:{line_no}: {line.strip()}")
                if len(matches) >= MAX_SEARCH_RESULTS:
                    matches.append(f"... (truncated at {MAX_SEARCH_RESULTS} matches)")
                    return "\n".join(matches)

    return "\n".join(matches) if matches else f"No matches found for '{query}'."


TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "list_files",
        "description": "List files and subdirectories in the project workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "directory": {
                    "type": "string",
                    "description": "Relative directory path to list (default '.').",
                },
                "max_depth": {
                    "type": "integer",
                    "description": "Maximum directory depth to traverse (default 3).",
                },
            },
        },
    },
    {
        "name": "read_file",
        "description": "Read the contents of a file with line numbers.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path to the file.",
                },
                "start_line": {
                    "type": "integer",
                    "description": "Optional 1-based start line.",
                },
                "end_line": {
                    "type": "integer",
                    "description": "Optional 1-based end line.",
                },
            },
            "required": ["path"],
        },
    },
    {
        "name": "write_file",
        "description": "Create a new file or overwrite an existing file with full content.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path to the file to write.",
                },
                "content": {
                    "type": "string",
                    "description": "Full text content to write.",
                },
            },
            "required": ["path", "content"],
        },
    },
    {
        "name": "edit_file",
        "description": "Edit an existing file by replacing an exact unique block of text.",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {
                    "type": "string",
                    "description": "Relative path to the file to edit.",
                },
                "old_text": {
                    "type": "string",
                    "description": "Exact existing text to replace.",
                },
                "new_text": {
                    "type": "string",
                    "description": "Replacement text.",
                },
            },
            "required": ["path", "old_text", "new_text"],
        },
    },
    {
        "name": "search_text",
        "description": "Search for a text string across files in the workspace.",
        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Text to search for (case-insensitive).",
                },
                "directory": {
                    "type": "string",
                    "description": "Relative directory to search in (default '.').",
                },
            },
            "required": ["query"],
        },
    },
]


class ToolExecutor:
    """Dispatches tool calls against a workspace root with optional write confirmation."""

    def __init__(
        self,
        workspace_root: Path,
        confirm_write: Callable[[str, str, str], bool] | None = None,
    ) -> None:
        self.workspace_root = workspace_root.resolve()
        self.confirm_write = confirm_write

    def execute(self, name: str, args: dict[str, Any]) -> str:
        """Execute a named tool with arguments and return a string result."""
        try:
            if name == "list_files":
                return list_files(
                    self.workspace_root,
                    directory=str(args.get("directory", ".")),
                    max_depth=int(args.get("max_depth", 3)),
                )
            if name == "read_file":
                return read_file(
                    self.workspace_root,
                    path=str(args["path"]),
                    start_line=args.get("start_line"),
                    end_line=args.get("end_line"),
                )
            if name == "search_text":
                return search_text(
                    self.workspace_root,
                    query=str(args["query"]),
                    directory=str(args.get("directory", ".")),
                )
            if name == "write_file":
                path = str(args["path"])
                content = str(args["content"])
                _, diff = preview_write(self.workspace_root, path, content)
                if self.confirm_write and not self.confirm_write("write_file", path, diff):
                    return f"User declined write_file on '{path}'."
                return write_file(self.workspace_root, path, content)
            if name == "edit_file":
                path = str(args["path"])
                old_text = str(args["old_text"])
                new_text = str(args["new_text"])
                _, _, diff = preview_edit(self.workspace_root, path, old_text, new_text)
                if self.confirm_write and not self.confirm_write("edit_file", path, diff):
                    return f"User declined edit_file on '{path}'."
                return edit_file(self.workspace_root, path, old_text, new_text)
            return f"Error: Unknown tool '{name}'."
        except (ToolError, KeyError, TypeError, ValueError) as exc:
            return f"Error: {exc}"
