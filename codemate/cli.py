"""Interactive terminal UI and CLI entry point for CodeMate."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from prompt_toolkit import PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.history import InMemoryHistory
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.syntax import Syntax

from . import __version__
from .agent import AgentError, CodingAgent
from .config import Config
from .tools import ToolExecutor, list_files

SLASH_COMMANDS = [
    "/help",
    "/files",
    "/clear",
    "/model",
    "/models",
    "/auto",
    "/exit",
    "/quit",
]

console = Console()


def build_parser() -> argparse.ArgumentParser:
    """Create the CLI argument parser."""
    parser = argparse.ArgumentParser(
        prog="codemate",
        description="CodeMate: Interactive AI coding assistant CLI.",
    )
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path.cwd(),
        help="Workspace directory to operate in (default: current directory).",
    )
    parser.add_argument(
        "--provider",
        choices=["gemini", "openai_compatible"],
        help="Override LLM provider.",
    )
    parser.add_argument(
        "--model",
        help="Override model name (e.g. gemini-2.5-flash, gemini-2.5-pro).",
    )
    parser.add_argument(
        "--auto-approve",
        action="store_true",
        help="Automatically approve file writes and edits without prompting.",
    )
    parser.add_argument(
        "-p",
        "--prompt",
        help="Run a single prompt non-interactively and exit.",
    )
    return parser


def print_banner(config: Config) -> None:
    """Render the startup banner."""
    info = (
        f"[bold cyan]CodeMate v{__version__}[/bold cyan]\n"
        f"Provider: [green]{config.provider}[/green] | "
        f"Model: [green]{config.model}[/green]\n"
        f"Workspace: [yellow]{config.workspace_root}[/yellow]\n"
        f"Type [bold]/help[/bold] for commands, or ask a coding question."
    )
    console.print(Panel(info, border_style="cyan", expand=False))


def print_help() -> None:
    """Display available slash commands."""
    help_md = """
### Slash Commands
- `/help` — Show this help message
- `/files` — List files in the current workspace
- `/models` — List available models for your API key
- `/model <name>` — Switch the active model (e.g. `/model gemini-2.5-flash`)
- `/auto` — Toggle auto-approval for file writes/edits
- `/clear` — Clear conversation history
- `/exit` or `/quit` — Exit CodeMate
"""
    console.print(Markdown(help_md))


def confirm_file_change(
    config: Config, tool_name: str, path: str, diff: str
) -> bool:
    """Show a syntax-highlighted diff and ask the user to approve the file change."""
    if config.auto_approve:
        return True

    title = f"{tool_name}: {path}"
    if diff.strip():
        console.print(
            Panel(
                Syntax(diff, "diff", theme="monokai", line_numbers=False),
                title=title,
                border_style="yellow",
            )
        )
    else:
        console.print(f"[yellow]{title} (no textual diff)[/yellow]")

    answer = console.input("[bold yellow]Apply this change? [y/N]: [/bold yellow]")
    return answer.strip().lower() in {"y", "yes"}


def handle_slash_command(
    raw: str, config: Config, agent: CodingAgent
) -> bool:
    """Handle a slash command. Returns False if the CLI should exit."""
    parts = raw.strip().split(maxsplit=1)
    cmd = parts[0].lower()
    arg = parts[1].strip() if len(parts) > 1 else ""

    if cmd in {"/exit", "/quit"}:
        console.print("[dim]Goodbye![/dim]")
        return False
    if cmd == "/help":
        print_help()
    elif cmd == "/files":
        try:
            listing = list_files(config.workspace_root)
            console.print(Panel(listing, title="Workspace Files", border_style="blue"))
        except Exception as exc:
            console.print(f"[red]Error:[/red] {exc}")
    elif cmd == "/clear":
        agent.reset()
        console.print("[green]Conversation history cleared.[/green]")
    elif cmd == "/auto":
        config.auto_approve = not config.auto_approve
        state = "ON" if config.auto_approve else "OFF"
        console.print(f"[cyan]Auto-approve file changes: {state}[/cyan]")
    elif cmd == "/models":
        try:
            models = agent.list_models()
            if models:
                console.print(
                    Panel(
                        "\n".join(models[:30]),
                        title="Available Models",
                        border_style="blue",
                    )
                )
            else:
                console.print("[yellow]No models returned by provider.[/yellow]")
        except Exception as exc:
            console.print(f"[red]Error listing models:[/red] {exc}")
    elif cmd == "/model":
        if not arg:
            console.print(f"[cyan]Current model:[/cyan] {config.model}")
        else:
            config.model = arg
            console.print(f"[green]Switched model to:[/green] {config.model}")
    else:
        console.print(f"[red]Unknown command:[/red] {cmd}. Type /help for options.")
    return True


def _on_tool_call(name: str, args: dict[str, Any]) -> None:
    target = args.get("path") or args.get("directory") or args.get("query") or ""
    suffix = f" ({target})" if target else ""
    console.print(f"[dim]> Running {name}{suffix}[/dim]")


def run_interactive(config: Config) -> int:
    """Run the interactive REPL loop."""
    print_banner(config)

    executor = ToolExecutor(
        workspace_root=config.workspace_root,
        confirm_write=lambda t, p, d: confirm_file_change(config, t, p, d),
    )
    agent = CodingAgent(
        config=config,
        executor=executor,
        on_tool_call=_on_tool_call,
    )

    session: PromptSession[str] = PromptSession(
        history=InMemoryHistory(),
        completer=WordCompleter(SLASH_COMMANDS, ignore_case=True),
    )

    while True:
        try:
            user_input = session.prompt("\ncodemate> ").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Goodbye![/dim]")
            return 0

        if not user_input:
            continue

        if user_input.startswith("/"):
            if not handle_slash_command(user_input, config, agent):
                return 0
            continue

        try:
            with console.status("[bold cyan]Thinking...[/bold cyan]", spinner="dots"):
                reply = agent.ask(user_input)
            console.print()
            console.print(Markdown(reply))
        except AgentError as exc:
            console.print(f"\n[bold red]Configuration Error:[/bold red] {exc}")
        except Exception as exc:
            console.print(f"\n[bold red]Error:[/bold red] {exc}")
            if "404" in str(exc) or "NOT_FOUND" in str(exc):
                console.print(
                    "[yellow]Tip:[/yellow] The model "
                    f"'{config.model}' was not found. Run [bold]/models[/bold] to see "
                    "available models for your API key, then [bold]/model <name>[/bold] to switch."
                )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = build_parser()
    args = parser.parse_args(argv)

    config = Config.from_env(
        workspace_root=args.dir,
        provider=args.provider,
        model=args.model,
        auto_approve=args.auto_approve,
    )

    if args.prompt:
        executor = ToolExecutor(
            workspace_root=config.workspace_root,
            confirm_write=lambda t, p, d: confirm_file_change(config, t, p, d),
        )
        agent = CodingAgent(
            config=config,
            executor=executor,
            on_tool_call=_on_tool_call,
        )
        try:
            reply = agent.ask(args.prompt)
            console.print(Markdown(reply))
            return 0
        except Exception as exc:
            console.print(f"[bold red]Error:[/bold red] {exc}")
            return 1

    return run_interactive(config)


if __name__ == "__main__":
    raise SystemExit(main())
