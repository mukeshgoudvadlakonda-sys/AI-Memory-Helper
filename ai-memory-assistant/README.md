# AI Memory Assistant

A conversational AI chatbot that remembers facts about you across sessions using persistent vector memory.

## Features

- **Persistent memory** — facts are stored in ChromaDB and retrieved semantically at each conversation turn
- **Auto-extraction** — personal facts are automatically detected and stored from your messages
- **Session history** — full conversation logs persisted per session
- **Rich CLI** — clean terminal UI with markdown rendering, tables, and inline commands
- **Manual memory** — store and search memories directly via commands or CLI flags

## Setup

```bash
cd ai-memory-assistant

# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure your API key
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

## Usage

### Interactive chat

```bash
python main.py chat
```

### Named sessions (persistent across restarts)

```bash
python main.py chat --session my-work-session
```

### In-chat commands

| Command | Description |
|---|---|
| `/memories` | Show recent memories |
| `/recall <query>` | Search memories |
| `/remember <fact>` | Manually store a fact |
| `/clear-history` | Clear this session's conversation |
| `/clear-memory` | Delete all memories |
| `/quit` | Exit |

### CLI commands

```bash
# List all memories
python main.py memories

# Search memories
python main.py recall "where do I work"

# Store a fact directly
python main.py remember "I prefer Python over JavaScript"
```

### Options

```
python main.py chat --help

Options:
  -s, --session TEXT     Session ID (default: today's date)
  -m, --model TEXT       OpenAI model (default: gpt-4o-mini)
  --no-auto-memory       Disable automatic memory extraction
  --memory-dir TEXT      Directory to store memories (default: .memory)
```

## How Memory Works

1. Each user message is scanned for personal facts using pattern matching
2. Matching sentences are embedded and stored in ChromaDB
3. On each turn, the top-5 semantically similar memories are retrieved and injected into the system prompt
4. The assistant responds with full context of who you are

## Project Structure

```
ai-memory-assistant/
├── main.py              # CLI entry point
├── assistant.py         # Core AIMemoryAssistant class
├── memory/
│   ├── store.py         # ChromaDB / JSON persistent vector store
│   ├── extractor.py     # Fact detection & memory summarization
│   └── conversation.py  # Per-session conversation history
├── .env.example         # Environment variable template
└── requirements.txt     # Python dependencies
```
