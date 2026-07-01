#!/usr/bin/env python3
"""
AI Memory Assistant — a conversational AI that remembers you across sessions.
"""

import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

import click
from dotenv import load_dotenv
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich import print as rprint

load_dotenv()

console = Console()


def get_api_key() -> str:
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        console.print(
            "[bold red]Error:[/] OPENAI_API_KEY is not set.\n"
            "Add it to your .env file or set it as an environment variable.",
            highlight=False,
        )
        sys.exit(1)
    return key


def make_session_id() -> str:
    today = datetime.utcnow().strftime("%Y%m%d")
    return f"session-{today}"


@click.group(invoke_without_command=True)
@click.pass_context
def cli(ctx):
    """AI Memory Assistant — remembers context across conversations."""
    if ctx.invoked_subcommand is None:
        ctx.invoke(chat)


@cli.command()
@click.option("--session", "-s", default=None, help="Session ID (default: today's date)")
@click.option("--model", "-m", default="gpt-4o-mini", show_default=True, help="OpenAI model to use")
@click.option("--no-auto-memory", is_flag=True, default=False, help="Disable automatic memory extraction")
@click.option("--memory-dir", default=".memory", show_default=True, help="Directory to store memories")
def chat(session, model, no_auto_memory, memory_dir):
    """Start an interactive chat session with memory."""
    from assistant import AIMemoryAssistant

    api_key = get_api_key()
    session_id = session or make_session_id()

    assistant = AIMemoryAssistant(
        api_key=api_key,
        session_id=session_id,
        model=model,
        memory_dir=memory_dir,
        auto_memorize=not no_auto_memory,
    )

    console.print(
        Panel.fit(
            f"[bold cyan]AI Memory Assistant[/]\n"
            f"[dim]Session:[/] [green]{session_id}[/]  "
            f"[dim]Model:[/] [green]{model}[/]  "
            f"[dim]Memories:[/] [green]{assistant.memory_count()}[/]\n\n"
            "[dim]Commands:[/] [yellow]/quit[/] [yellow]/clear-history[/] "
            "[yellow]/clear-memory[/] [yellow]/memories[/] [yellow]/recall <query>[/] "
            "[yellow]/remember <fact>[/] [yellow]/help[/]",
            title="[bold]Welcome[/]",
            border_style="cyan",
        )
    )

    while True:
        try:
            user_input = Prompt.ask("\n[bold green]You[/]").strip()
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]Goodbye![/]")
            break

        if not user_input:
            continue

        if user_input.lower() in ("/quit", "/exit", "/q"):
            console.print("[dim]Goodbye! Your memories have been saved.[/]")
            break

        if user_input.lower() == "/help":
            _print_help()
            continue

        if user_input.lower() == "/clear-history":
            assistant.clear_history()
            console.print("[yellow]Conversation history cleared.[/]")
            continue

        if user_input.lower() == "/clear-memory":
            confirm = Prompt.ask("[red]Clear ALL memories? This cannot be undone[/] [y/N]")
            if confirm.lower() == "y":
                assistant.clear_memories()
                console.print("[red]All memories cleared.[/]")
            continue

        if user_input.lower() == "/memories":
            _show_memories(assistant)
            continue

        if user_input.lower().startswith("/recall "):
            query = user_input[len("/recall "):].strip()
            _recall(assistant, query)
            continue

        if user_input.lower().startswith("/remember "):
            fact = user_input[len("/remember "):].strip()
            if fact:
                assistant.remember(fact)
                console.print(f"[dim]Stored:[/] [italic]{fact}[/]")
            continue

        with console.status("[dim]Thinking…[/]", spinner="dots"):
            try:
                reply, stored = assistant.chat(user_input)
            except Exception as e:
                console.print(f"[bold red]Error:[/] {e}")
                continue

        console.print()
        console.print(Panel(
            Markdown(reply),
            title="[bold blue]Assistant[/]",
            border_style="blue",
            padding=(0, 1),
        ))

        if stored:
            console.print(
                f"[dim]✦ Memorized {len(stored)} fact{'s' if len(stored) != 1 else ''}[/]"
            )


def _print_help():
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column(style="yellow")
    table.add_column(style="dim")
    commands = [
        ("/quit", "Exit the assistant"),
        ("/memories", "Show recent memories"),
        ("/recall <query>", "Search memories for a query"),
        ("/remember <fact>", "Manually store a fact"),
        ("/clear-history", "Clear this session's conversation history"),
        ("/clear-memory", "Delete all stored memories"),
        ("/help", "Show this help message"),
    ]
    for cmd, desc in commands:
        table.add_row(cmd, desc)
    console.print(Panel(table, title="Commands", border_style="dim"))


def _show_memories(assistant):
    memories = assistant.recent_memories(n=15)
    if not memories:
        console.print("[dim]No memories stored yet.[/]")
        return
    table = Table(title=f"Recent Memories ({assistant.memory_count()} total)", show_lines=True)
    table.add_column("#", style="dim", width=3)
    table.add_column("Memory", ratio=3)
    table.add_column("Date", style="dim", width=12)
    for i, m in enumerate(memories, 1):
        ts = m.get("metadata", {}).get("timestamp", "")[:10]
        table.add_row(str(i), m["text"], ts)
    console.print(table)


def _recall(assistant, query: str):
    results = assistant.recall(query, n=5)
    if not results:
        console.print("[dim]No relevant memories found.[/]")
        return
    table = Table(title=f'Memories matching "{query}"', show_lines=True)
    table.add_column("#", style="dim", width=3)
    table.add_column("Memory", ratio=3)
    table.add_column("Date", style="dim", width=12)
    for i, m in enumerate(results, 1):
        ts = m.get("metadata", {}).get("timestamp", "")[:10]
        table.add_row(str(i), m["text"], ts)
    console.print(table)


@cli.command()
@click.option("--memory-dir", default=".memory", show_default=True)
def memories(memory_dir):
    """List all stored memories."""
    from assistant import AIMemoryAssistant
    api_key = get_api_key()
    assistant = AIMemoryAssistant(api_key=api_key, session_id="cli", memory_dir=memory_dir)
    _show_memories(assistant)


@cli.command()
@click.argument("query")
@click.option("--memory-dir", default=".memory", show_default=True)
@click.option("-n", default=5, show_default=True, help="Number of results")
def recall(query, memory_dir, n):
    """Search stored memories for QUERY."""
    from assistant import AIMemoryAssistant
    api_key = get_api_key()
    assistant = AIMemoryAssistant(api_key=api_key, session_id="cli", memory_dir=memory_dir)
    _recall(assistant, query)


@cli.command()
@click.argument("fact")
@click.option("--memory-dir", default=".memory", show_default=True)
def remember(fact, memory_dir):
    """Manually store a FACT in memory."""
    from assistant import AIMemoryAssistant
    api_key = get_api_key()
    assistant = AIMemoryAssistant(api_key=api_key, session_id="cli", memory_dir=memory_dir)
    assistant.remember(fact)
    console.print(f"[green]Stored:[/] {fact}")


if __name__ == "__main__":
    cli()
