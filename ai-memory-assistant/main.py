#!/usr/bin/env python3
"""
AI Memory Assistant — a conversational AI that remembers you across sessions.
"""

import os
import sys
from datetime import datetime

import click
from dotenv import load_dotenv
from assistant import AIServiceUnavailableError
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table
from rich.text import Text
from rich.columns import Columns
from rich.rule import Rule
from rich import box

load_dotenv()

console = Console(highlight=False)

# ── Palette ───────────────────────────────────────────────────────────────────
C_PRIMARY   = "bright_cyan"
C_ACCENT    = "bright_magenta"
C_SUCCESS   = "bright_green"
C_WARN      = "yellow"
C_ERROR     = "bright_red"
C_DIM       = "grey62"
C_USER      = "bright_green"
C_BOT       = "bright_cyan"
C_BORDER    = "cyan"
C_MEMTAG    = "magenta"


# ── Banner ────────────────────────────────────────────────────────────────────
LOGO = """\
 █████╗ ██╗    ███╗   ███╗███████╗███╗   ███╗
██╔══██╗██║    ████╗ ████║██╔════╝████╗ ████║
███████║██║    ██╔████╔██║█████╗  ██╔████╔██║
██╔══██║██║    ██║╚██╔╝██║██╔══╝  ██║╚██╔╝██║
██║  ██║██║    ██║ ╚═╝ ██║███████╗██║ ╚═╝ ██║
╚═╝  ╚═╝╚═╝    ╚═╝     ╚═╝╚══════╝╚═╝     ╚═╝"""

TAGLINE = "Your AI companion that never forgets."


def _print_banner(session_id: str, model: str, memory_count: int):
    console.print()

    # Logo block
    logo_text = Text(LOGO, style=f"bold {C_PRIMARY}")
    console.print(logo_text, justify="center")

    tagline_text = Text(f"  {TAGLINE}", style=f"italic {C_DIM}")
    console.print(tagline_text, justify="center")
    console.print()

    # Status grid
    status_lines = [
        ("🧠", "AI Memory Assistant", C_PRIMARY,  "bold"),
        ("🤖", f"Model   {model}",    C_ACCENT,   ""),
        ("⚡", "Status  Online",       C_SUCCESS,  ""),
        ("📂", f"Memories  {memory_count}", C_WARN, ""),
        ("🆔", f"Session  {session_id}", C_DIM,    "italic"),
    ]

    rows = []
    for icon, label, color, extra_style in status_lines:
        t = Text()
        t.append(f" {icon}  ", style="")
        t.append(label, style=f"{color} {extra_style}".strip())
        rows.append(t)

    grid = Table.grid(padding=(0, 2))
    grid.add_column()
    grid.add_column()
    mid = len(rows) // 2 + len(rows) % 2
    left_col  = "\n".join(str(r) for r in rows[:mid])
    right_col = "\n".join(str(r) for r in rows[mid:])

    status_panel = Panel(
        "\n".join(
            f" {icon}  [{color} {extra}]{label}[/]"
            for icon, label, color, extra in status_lines
        ),
        border_style=C_BORDER,
        padding=(0, 2),
    )
    console.print(status_panel)

    # Commands hint
    cmds = ["/help", "/stats", "/summarize", "/memories", "/recall", "/remember", "/clear-history", "/clear-memory", "/quit"]
    cmd_text = Text()
    cmd_text.append("  Commands: ", style=C_DIM)
    for i, c in enumerate(cmds):
        cmd_text.append(c, style=C_WARN)
        if i < len(cmds) - 1:
            cmd_text.append("  ·  ", style=C_DIM)
    console.print(cmd_text)
    console.print(Rule(style=C_DIM))
    console.print()


# ── Help table ────────────────────────────────────────────────────────────────
def _print_help():
    table = Table(
        box=box.SIMPLE_HEAD,
        show_header=True,
        header_style=f"bold {C_PRIMARY}",
        border_style=C_DIM,
        padding=(0, 2),
        expand=False,
    )
    table.add_column("Command", style=C_WARN, no_wrap=True)
    table.add_column("Description", style="white")

    commands = [
        ("/help",             "Show this help screen"),
        ("/stats",            "Show memory stats and AI service status"),
        ("/summarize",        "Generate an AI-powered profile from your memories"),
        ("/memories",         "List your most recent memories"),
        ("/recall <query>",   "Search memories by keyword"),
        ("/remember <fact>",  "Manually store a fact"),
        ("/clear-history",    "Wipe this session's conversation"),
        ("/clear-memory",     "Delete ALL stored memories (irreversible)"),
        ("/quit  or  /q",     "Exit the assistant"),
    ]
    for cmd, desc in commands:
        table.add_row(cmd, desc)

    console.print()
    console.print(
        Panel(table, title=f"[bold {C_PRIMARY}]  📖  Available Commands  [/]",
              border_style=C_BORDER, padding=(0, 1))
    )
    console.print()


# ── Memory display ────────────────────────────────────────────────────────────
def _show_memories(assistant, title_override: str = None):
    memories = assistant.recent_memories(n=15)
    total    = assistant.memory_count()

    if not memories:
        console.print(
            Panel(
                f"[{C_DIM}]No memories stored yet.\nStart chatting and facts will be saved automatically.[/]",
                border_style=C_DIM,
                title=f"[{C_DIM}]  📂  Memory Bank  [/]",
                padding=(0, 2),
            )
        )
        return

    table = Table(
        box=box.SIMPLE_HEAD,
        show_header=True,
        header_style=f"bold {C_PRIMARY}",
        border_style=C_DIM,
        padding=(0, 1),
        show_lines=False,
        expand=True,
    )
    table.add_column("#",       style=C_DIM,  width=3,  justify="right")
    table.add_column("Memory",  style="white", ratio=4)
    table.add_column("Saved",   style=C_DIM,  width=12, justify="right")

    for i, m in enumerate(memories, 1):
        ts  = m.get("metadata", {}).get("timestamp", "")[:10]
        src = m.get("metadata", {}).get("source", "")
        tag = f" [{C_MEMTAG}]auto[/]" if src == "user" else ""
        table.add_row(str(i), m["text"] + tag, ts)

    heading = title_override or f"  🧠  Memory Bank  ·  {total} stored  "
    console.print()
    console.print(
        Panel(table,
              title=f"[bold {C_PRIMARY}]{heading}[/]",
              border_style=C_BORDER,
              padding=(0, 1))
    )
    console.print()


def _print_stats(assistant):
    with console.status(
        f"  [{C_DIM}]Checking AI status…[/]",
        spinner="dots",
        spinner_style=C_BOT,
    ):
        ai_online = assistant.check_ai_status()

    stats = assistant.get_stats()

    # AI status display
    if ai_online:
        status_icon, status_label, status_color = "⚡", "Online", C_SUCCESS
    else:
        status_icon, status_label, status_color = "⚠", "Fallback (offline)", C_WARN

    # Last memory display
    if stats["last_text"]:
        snippet  = stats["last_text"][:55] + "…" if len(stats["last_text"]) > 55 else stats["last_text"]
        last_date = stats["last_ts"][:10] if stats["last_ts"] else "—"
        last_line = f'[white]{snippet}[/]  [{C_DIM}]({last_date})[/]'
    else:
        last_line = f"[{C_DIM}]No memories yet[/]"

    rows = [
        ("📊", "Total Memories",  f"[bold white]{stats['total']}[/]"),
        ("📅", "Added Today",     f"[bold {C_SUCCESS}]{stats['today']}[/]"),
        ("🕒", "Last Memory",     last_line),
        ("🆔", "Session",         f"[italic {C_DIM}]{stats['session_id']}[/]"),
        (status_icon, "AI Status", f"[bold {status_color}]{status_label}[/]"),
    ]

    lines = "\n".join(
        f" {icon}  [{C_DIM}]{label:<16}[/] {value}"
        for icon, label, value in rows
    )

    console.print()
    console.print(
        Panel(
            lines,
            title=f"[bold {C_PRIMARY}]  📊  Session Stats  [/]",
            border_style=C_BORDER,
            padding=(1, 2),
        )
    )
    console.print()


def _print_summarize(assistant):
    if assistant.memory_count() == 0:
        console.print(
            Panel(
                f"[{C_DIM}]No memories found.\nStart by using [bold {C_WARN}]/remember[/] or just chat — facts are saved automatically.[/]",
                title=f"[bold {C_ACCENT}]  🧬  User Profile  [/]",
                border_style=C_DIM,
                padding=(1, 2),
            )
        )
        return

    console.print()
    with console.status(
        f"  [{C_DIM}]Analyzing {assistant.memory_count()} memories…[/]",
        spinner="dots",
        spinner_style=C_ACCENT,
    ):
        try:
            profile = assistant.summarize()
        except AIServiceUnavailableError:
            console.print(
                Panel(
                    f"[{C_WARN}]AI service temporarily unavailable.[/]\n"
                    f"[{C_DIM}]Your memories are safe. Please try /summarize again in a moment.[/]",
                    title=f"[bold {C_WARN}]  ⚠  Service Unavailable  [/]",
                    border_style=C_WARN, padding=(0, 2),
                )
            )
            return
        except Exception as e:
            console.print(
                Panel(
                    f"[{C_ERROR}]An unexpected error occurred.[/]\n[{C_DIM}]{e}[/]",
                    title=f"[bold {C_ERROR}]  ✖  Error  [/]",
                    border_style=C_ERROR, padding=(0, 2),
                )
            )
            return

    if not profile:
        console.print(
            Panel(
                f"[{C_DIM}]No memories found.\nStart by using [bold {C_WARN}]/remember[/] or just chat — facts are saved automatically.[/]",
                title=f"[bold {C_ACCENT}]  🧬  User Profile  [/]",
                border_style=C_DIM,
                padding=(1, 2),
            )
        )
        return

    # Split the profile into per-section chunks and render each with its own style
    SECTION_STYLES = {
        "🎯": ("bright_yellow",   "Goals"),
        "💡": ("bright_cyan",     "Interests"),
        "🧠": (C_ACCENT,          "Skills"),
        "📌": ("bright_white",    "Important Facts"),
        "🕒": (C_DIM,             "Recent Memories"),
        "📈": ("bright_green",    "Personality Insights"),
        "✅": ("bright_green",    "Suggested Next Actions"),
    }

    import re
    sections = re.split(r'(?=(?:🎯|💡|🧠|📌|🕒|📈|✅))', profile.strip())
    rendered_sections = []
    for section in sections:
        section = section.strip()
        if not section:
            continue
        emoji = section[0] if section else ""
        color, _ = SECTION_STYLES.get(emoji, ("white", ""))
        rendered_sections.append(f"[bold {color}]{section.splitlines()[0]}[/]")
        for line in section.splitlines()[1:]:
            rendered_sections.append(f"[{color}]{line}[/]" if line.strip() else "")

    body = "\n".join(rendered_sections)

    console.print(
        Panel(
            body,
            title=f"[bold {C_ACCENT}]  🧬  AI-Generated User Profile  ·  {assistant.memory_count()} memories analysed  [/]",
            border_style=C_ACCENT,
            padding=(1, 2),
        )
    )
    console.print(
        f"  [{C_DIM}]Generated by GPT-4o-mini · {datetime.utcnow().strftime('%Y-%m-%d %H:%M')} UTC[/]\n"
    )


def _recall(assistant, query: str):
    results = assistant.recall(query, n=5)

    if not results:
        console.print(
            Panel(
                f"[{C_DIM}]No memories matched [bold]\"{query}\"[/bold].\nTry different keywords.[/]",
                border_style=C_DIM,
                title=f"[{C_DIM}]  🔍  Recall  [/]",
                padding=(0, 2),
            )
        )
        return

    table = Table(
        box=box.SIMPLE_HEAD,
        show_header=True,
        header_style=f"bold {C_PRIMARY}",
        border_style=C_DIM,
        padding=(0, 1),
        expand=True,
    )
    table.add_column("#",      style=C_DIM,  width=3, justify="right")
    table.add_column("Memory", style="white", ratio=4)
    table.add_column("Saved",  style=C_DIM,  width=12, justify="right")

    for i, m in enumerate(results, 1):
        ts = m.get("metadata", {}).get("timestamp", "")[:10]
        table.add_row(str(i), m["text"], ts)

    console.print()
    console.print(
        Panel(table,
              title=f'[bold {C_PRIMARY}]  🔍  Recall: "{query}"  [/]',
              border_style=C_BORDER,
              padding=(0, 1))
    )
    console.print()


# ── CLI ───────────────────────────────────────────────────────────────────────
def get_api_key() -> str:
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        console.print(
            Panel(
                f"[{C_ERROR}]OPENAI_API_KEY is not set.[/]\n\n"
                f"[{C_DIM}]Add it to your [bold].env[/bold] file or set it as an environment variable.[/]",
                title=f"[bold {C_ERROR}]  ✖  Configuration Error  [/]",
                border_style=C_ERROR,
                padding=(0, 2),
            )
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
@click.option("--session",        "-s", default=None,          help="Session ID (default: today's date)")
@click.option("--model",          "-m", default="gpt-4o-mini", help="OpenAI model to use", show_default=True)
@click.option("--no-auto-memory",       is_flag=True, default=False, help="Disable automatic memory extraction")
@click.option("--memory-dir",           default=".memory",     help="Directory to store memories", show_default=True)
def chat(session, model, no_auto_memory, memory_dir):
    """Start an interactive chat session with memory."""
    from assistant import AIMemoryAssistant

    api_key    = get_api_key()
    session_id = session or make_session_id()

    assistant = AIMemoryAssistant(
        api_key=api_key,
        session_id=session_id,
        model=model,
        memory_dir=memory_dir,
        auto_memorize=not no_auto_memory,
    )

    _print_banner(session_id, model, assistant.memory_count())

    while True:
        try:
            user_input = Prompt.ask(
                f"[bold {C_USER}]  You[/]"
            ).strip()
        except (KeyboardInterrupt, EOFError):
            console.print()
            console.print(
                Panel(
                    f"[{C_DIM}]Goodbye! Your memories have been saved. See you next time.[/]",
                    border_style=C_DIM, padding=(0, 2)
                )
            )
            break

        if not user_input:
            continue

        # ── Commands ──────────────────────────────────────────────────────────
        cmd = user_input.lower()

        if cmd in ("/quit", "/exit", "/q"):
            console.print()
            console.print(
                Panel(
                    f"[{C_SUCCESS}]Goodbye! All memories saved. See you next time. ✨[/]",
                    border_style=C_SUCCESS, padding=(0, 2)
                )
            )
            break

        if cmd == "/help":
            _print_help()
            continue

        if cmd == "/clear-history":
            assistant.clear_history()
            console.print(
                f"\n  [{C_WARN}]✔  Conversation history cleared.[/]\n"
            )
            continue

        if cmd == "/clear-memory":
            confirm = Prompt.ask(
                f"  [{C_ERROR}]⚠  Clear ALL memories? This cannot be undone[/] [y/N]"
            )
            if confirm.strip().lower() == "y":
                assistant.clear_memories()
                console.print(f"\n  [{C_ERROR}]✔  All memories deleted.[/]\n")
            else:
                console.print(f"\n  [{C_DIM}]Cancelled.[/]\n")
            continue

        if cmd == "/memories":
            _show_memories(assistant)
            continue

        if cmd == "/stats":
            _print_stats(assistant)
            continue

        if cmd == "/summarize":
            _print_summarize(assistant)
            continue

        if cmd.startswith("/recall "):
            query = user_input[len("/recall "):].strip()
            if query:
                _recall(assistant, query)
            continue

        if cmd.startswith("/remember "):
            fact = user_input[len("/remember "):].strip()
            if fact:
                _, is_new = assistant.remember(fact)
                if is_new:
                    console.print(
                        f"\n  [{C_MEMTAG}]🧠  Stored:[/]  [italic]{fact}[/]\n"
                    )
                else:
                    console.print(
                        f"\n  [{C_DIM}]📌  Already saved — this memory exists.[/]\n"
                    )
            continue

        # ── Intent detection & routing ────────────────────────────────────────
        from memory.intent import classify_intent
        intent = classify_intent(user_input)
        console.print()

        # STORE — user is sharing a personal fact
        if intent == "store":
            with console.status(
                f"  [{C_MEMTAG}]Saving to memory…[/]",
                spinner="dots",
                spinner_style=C_MEMTAG,
            ):
                try:
                    stored_facts = assistant.quick_store(user_input)
                except Exception as e:
                    console.print(
                        Panel(f"[{C_ERROR}]{e}[/]",
                              title=f"[bold {C_ERROR}]  ✖  Error  [/]",
                              border_style=C_ERROR, padding=(0, 2))
                    )
                    continue

            facts_word = "fact" if len(stored_facts) == 1 else "facts"
            console.print(
                Panel(
                    "\n".join(f"  • {f}" for f in stored_facts),
                    title=f"[bold {C_MEMTAG}]  🧠  Memory Saved  ·  {len(stored_facts)} {facts_word}  [/]",
                    border_style=C_MEMTAG,
                    padding=(0, 2),
                )
            )
            console.print(f"  [{C_SUCCESS}]✅  Got it — I'll remember that.[/]\n")
            continue

        # RECALL — user is asking about stored information
        if intent == "recall":
            with console.status(
                f"  [{C_BOT}]Searching memory…[/]",
                spinner="dots",
                spinner_style=C_BOT,
            ):
                try:
                    answer, memories_used, ai_used = assistant.recall_answer(user_input)
                except Exception as e:
                    console.print(
                        Panel(
                            f"[{C_ERROR}]An unexpected error occurred.[/]\n[{C_DIM}]{e}[/]",
                            title=f"[bold {C_ERROR}]  ✖  Error  [/]",
                            border_style=C_ERROR, padding=(0, 2),
                        )
                    )
                    continue

            if not answer:
                console.print(
                    Panel(
                        f"[{C_DIM}]No matching memories found for that query.\n"
                        f"Try [bold {C_WARN}]/remember <fact>[/bold {C_WARN}] to store something first.[/]",
                        title=f"[bold {C_BOT}]  🔎  Searching Memory  [/]",
                        border_style=C_DIM,
                        padding=(0, 2),
                    )
                )
                console.print()
                continue

            n = len(memories_used)
            result_word = "result" if n == 1 else "results"
            if ai_used:
                source_tag = f"  [{C_BOT}]🔎  Searching Memory  ·  {n} {result_word} found[/]"
                reply_title = f"[bold {C_BOT}]  💬  AI Response  [/]"
                border = C_BOT
            else:
                source_tag = (
                    f"  [{C_WARN}]⚠  AI service temporarily unavailable. "
                    f"Using local memory search  ·  {n} {result_word} found[/]"
                )
                reply_title = f"[bold {C_WARN}]  📂  Local Memory Results  [/]"
                border = C_WARN

            console.print(source_tag)
            console.print(
                Panel(
                    Markdown(answer),
                    title=reply_title,
                    border_style=border,
                    padding=(0, 2),
                )
            )
            console.print()
            continue

        # UNCLEAR — ask for clarification
        if intent == "unclear":
            console.print(
                Panel(
                    f"[{C_DIM}]I wasn't sure whether you'd like me to remember that or you're asking a question.\n\n"
                    f"  • To save it, say: [bold {C_WARN}]/remember {user_input}[/]\n"
                    f"  • To ask about it, rephrase as a question (e.g. \"What is my ...?\")",
                    title=f"[bold {C_WARN}]  🤔  Just to Clarify  [/]",
                    border_style=C_WARN,
                    padding=(0, 2),
                )
            )
            console.print()
            continue

        # CHAT — general conversation; inject relevant memories into context
        with console.status(
            f"  [{C_DIM}]Thinking…[/]",
            spinner="dots",
            spinner_style=C_BOT,
        ):
            try:
                reply, stored = assistant.chat(user_input)
            except AIServiceUnavailableError:
                console.print(
                    Panel(
                        f"[{C_WARN}]AI service temporarily unavailable.[/]\n"
                        f"[{C_DIM}]Please check your connection or try again in a moment.[/]",
                        title=f"[bold {C_WARN}]  ⚠  Service Unavailable  [/]",
                        border_style=C_WARN, padding=(0, 2),
                    )
                )
                continue
            except Exception as e:
                console.print(
                    Panel(
                        f"[{C_ERROR}]An unexpected error occurred.[/]\n[{C_DIM}]{e}[/]",
                        title=f"[bold {C_ERROR}]  ✖  Error  [/]",
                        border_style=C_ERROR, padding=(0, 2),
                    )
                )
                continue

        console.print(
            Panel(
                Markdown(reply),
                title=f"[bold {C_BOT}]  💬  AI Response  [/]",
                border_style=C_BOT,
                padding=(0, 2),
            )
        )

        if stored:
            facts_word = "fact" if len(stored) == 1 else "facts"
            console.print(
                f"  [{C_MEMTAG}]🧠  {len(stored)} {facts_word} auto-memorized[/]\n"
            )
        else:
            console.print()


# ── Standalone CLI commands ───────────────────────────────────────────────────
@cli.command()
@click.option("--memory-dir", default=".memory", show_default=True)
def memories(memory_dir):
    """List all stored memories."""
    from assistant import AIMemoryAssistant
    api_key   = get_api_key()
    assistant = AIMemoryAssistant(api_key=api_key, session_id="cli", memory_dir=memory_dir)
    _show_memories(assistant)


@cli.command()
@click.argument("query")
@click.option("--memory-dir", default=".memory", show_default=True)
@click.option("-n", default=5, show_default=True, help="Number of results")
def recall(query, memory_dir, n):
    """Search stored memories for QUERY."""
    from assistant import AIMemoryAssistant
    api_key   = get_api_key()
    assistant = AIMemoryAssistant(api_key=api_key, session_id="cli", memory_dir=memory_dir)
    _recall(assistant, query)


@cli.command()
@click.argument("fact")
@click.option("--memory-dir", default=".memory", show_default=True)
def remember(fact, memory_dir):
    """Manually store a FACT in memory."""
    from assistant import AIMemoryAssistant
    api_key   = get_api_key()
    assistant = AIMemoryAssistant(api_key=api_key, session_id="cli", memory_dir=memory_dir)
    _, is_new = assistant.remember(fact)
    if is_new:
        console.print(f"\n  [{C_MEMTAG}]🧠  Stored:[/]  [italic]{fact}[/]\n")
    else:
        console.print(f"\n  [{C_DIM}]📌  Already saved — this memory exists.[/]\n")


if __name__ == "__main__":
    cli()
