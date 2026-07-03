import os
import time
import logging
import logging.handlers
from datetime import datetime
from pathlib import Path
from openai import OpenAI, APIConnectionError, APITimeoutError, RateLimitError, APIStatusError

from memory.store import MemoryStore
from memory.extractor import should_memorize, extract_facts, summarize_memories
from memory.conversation import ConversationHistory
from memory.intent import classify_intent

# Log to a rotating file — never to the terminal
_log_dir = Path(".memory/logs")
_log_dir.mkdir(parents=True, exist_ok=True)
_handler = logging.handlers.RotatingFileHandler(
    _log_dir / "assistant.log", maxBytes=1_000_000, backupCount=2
)
_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
logger = logging.getLogger(__name__)
logger.setLevel(logging.WARNING)
logger.addHandler(_handler)
logger.propagate = False  # prevent bubbling to root logger → stdout

# ── Custom exception ───────────────────────────────────────────────────────────

class AIServiceUnavailableError(Exception):
    """Raised when the OpenAI API is unreachable after retries."""
    pass


# ── Retry config ───────────────────────────────────────────────────────────────
_RETRYABLE = (APIConnectionError, APITimeoutError)
_MAX_RETRIES = 2
_RETRY_DELAYS = [1.0, 2.5]  # seconds between attempts


BASE_SYSTEM_PROMPT = """You are a helpful, thoughtful AI assistant with persistent memory.
You remember facts about the user across conversations and use them to give more personalized,
relevant responses. When you learn something important about the user, acknowledge it naturally.
Be concise and direct. Do not hallucinate memories — only rely on what is provided to you."""


class AIMemoryAssistant:
    def __init__(
        self,
        api_key: str,
        session_id: str,
        model: str = "gpt-4o-mini",
        memory_dir: str = ".memory",
        auto_memorize: bool = True,
    ):
        # Set an explicit timeout so connections never hang indefinitely
        self.client = OpenAI(api_key=api_key, timeout=20.0)
        self.model = model
        self.auto_memorize = auto_memorize
        self.memory = MemoryStore(persist_dir=memory_dir)
        self.history = ConversationHistory(
            session_id=session_id,
            history_dir=f"{memory_dir}/sessions",
        )
        self.memory.clean_malformed()

    # ── Internal helpers ───────────────────────────────────────────────────────

    def _call_openai(self, **kwargs) -> str:
        """
        Call chat.completions.create with retry logic.
        Returns the assistant message content.
        Raises AIServiceUnavailableError if all attempts fail.
        """
        last_err: Exception | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                response = self.client.chat.completions.create(**kwargs)
                return response.choices[0].message.content or ""
            except _RETRYABLE as e:
                last_err = e
                logger.warning(
                    "OpenAI connection error (attempt %d/%d): %s",
                    attempt + 1, _MAX_RETRIES + 1, e,
                )
                if attempt < _MAX_RETRIES:
                    time.sleep(_RETRY_DELAYS[attempt])
            except RateLimitError as e:
                logger.warning("OpenAI rate limit: %s", e)
                raise AIServiceUnavailableError(
                    "Rate limit reached. Please wait a moment before trying again."
                ) from e
            except APIStatusError as e:
                logger.error("OpenAI API error %d: %s", e.status_code, e.message)
                raise AIServiceUnavailableError(
                    f"AI service returned an error (HTTP {e.status_code}). "
                    "Please try again shortly."
                ) from e

        raise AIServiceUnavailableError(
            "AI service is temporarily unavailable (connection failed after retries)."
        ) from last_err

    def _build_system_prompt(self, user_message: str) -> str:
        relevant = self.memory.search(user_message, n_results=5)
        memory_block = summarize_memories(relevant)
        if memory_block:
            return f"{BASE_SYSTEM_PROMPT}\n\n{memory_block}"
        return BASE_SYSTEM_PROMPT

    def _maybe_memorize(self, user_message: str) -> list[str]:
        if not self.auto_memorize:
            return []
        facts = extract_facts(user_message)
        stored = []
        for fact in facts:
            if not self.memory.is_duplicate(fact):
                self.memory.add(
                    fact,
                    metadata={"source": "user", "session": self.history.session_id},
                )
                stored.append(fact)
        return stored

    # ── Stats & status ─────────────────────────────────────────────────────────

    def check_ai_status(self) -> bool:
        """Return True if OpenAI is reachable right now, False otherwise."""
        try:
            self.client.models.list()
            return True
        except Exception:
            return False

    def get_stats(self) -> dict:
        """
        Return a snapshot of memory statistics for the current session.

        Keys:
            total       — total stored memories
            today       — memories added on the current UTC day
            last_text   — text of the most recently saved memory (or "")
            last_ts     — ISO timestamp of that memory (or "")
            session_id  — active session identifier
        """
        today = datetime.utcnow().strftime("%Y-%m-%d")
        all_mems = self.memory._memories

        today_count = sum(
            1 for m in all_mems
            if m.get("metadata", {}).get("timestamp", "").startswith(today)
        )

        last_text = last_ts = ""
        if all_mems:
            newest = max(
                all_mems,
                key=lambda m: m.get("metadata", {}).get("timestamp", ""),
            )
            last_text = newest.get("text", "")
            last_ts   = newest.get("metadata", {}).get("timestamp", "")

        return {
            "total":      len(all_mems),
            "today":      today_count,
            "last_text":  last_text,
            "last_ts":    last_ts,
            "session_id": self.history.session_id,
        }

    # ── Public API ─────────────────────────────────────────────────────────────

    def chat(self, user_message: str) -> tuple[str, list[str]]:
        """
        Send a message and get a reply.
        Returns (reply, newly_stored_facts).
        Raises AIServiceUnavailableError if the API is down.
        """
        stored_memories = self._maybe_memorize(user_message)
        system_prompt = self._build_system_prompt(user_message)
        self.history.add("user", user_message)

        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(self.history.get_messages())

        reply = self._call_openai(
            model=self.model,
            messages=messages,
            temperature=0.7,
            max_tokens=1024,
        )
        self.history.add("assistant", reply)
        return reply, stored_memories

    def quick_store(self, text: str) -> list[str]:
        """
        Extract and store facts from plain text. Returns list of newly stored facts.
        Silently skips duplicates. Pure local operation — never fails on connectivity.
        """
        facts = extract_facts(text)
        if not facts:
            facts = [text.strip()]
        stored = []
        for fact in facts:
            if not self.memory.is_duplicate(fact):
                self.memory.add(
                    fact,
                    metadata={"source": "auto", "session": self.history.session_id},
                )
                stored.append(fact)
        return stored

    def recall_answer(self, query: str) -> tuple[str, list[dict], bool]:
        """
        Search memories and answer a recall question.

        Returns (answer, memories_used, ai_used).
          ai_used=True  → GPT formulated the answer
          ai_used=False → local memory search fallback was used
        Raises AIServiceUnavailableError only if you need to propagate it upstream
        (currently this method always returns a local fallback instead).
        """
        memories = self.memory.search(query, n_results=8)
        if not memories:
            return "", [], True

        memory_block = summarize_memories(memories)
        prompt = (
            f'The user asked: "{query}"\n\n'
            f"{memory_block}\n\n"
            "Answer the user's question naturally and concisely using only the information "
            "from their stored memories. If the memories only partially answer the question, "
            "say so honestly. Do not invent facts."
        )
        try:
            answer = self._call_openai(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "You are a helpful assistant answering questions about the user "
                            "based solely on their stored memories."
                        ),
                    },
                    {"role": "user", "content": prompt},
                ],
                temperature=0.4,
                max_tokens=512,
            )
            return answer, memories, True
        except AIServiceUnavailableError:
            logger.warning("recall_answer: AI unavailable, falling back to local memory display")
            # Build a plain-text local answer from raw memories
            lines = ["Here's what I found in your memories:"]
            for m in memories:
                lines.append(f"  • {m['text']}")
            return "\n".join(lines), memories, False

    def remember(self, fact: str) -> tuple[str, bool]:
        """
        Manually store a fact.
        Returns (memory_id, is_new) — is_new is False when the fact was already stored.
        """
        is_dup = self.memory.is_duplicate(fact)
        mem_id = self.memory.add(
            fact,
            metadata={"source": "manual", "session": self.history.session_id},
        )
        return mem_id, not is_dup

    def recall(self, query: str, n: int = 5) -> list[dict]:
        """Keyword search over stored memories."""
        return self.memory.search(query, n_results=n)

    def recent_memories(self, n: int = 10) -> list[dict]:
        return self.memory.get_recent(n=n)

    def memory_count(self) -> int:
        return self.memory.count()

    def clear_history(self):
        self.history.clear()

    def clear_memories(self):
        self.memory.clear()

    def summarize(self) -> str | None:
        """
        Generate an AI-powered user profile from all stored memories.
        Returns profile string, or None if no memories.
        Raises AIServiceUnavailableError if the API is down.
        """
        all_memories = self.memory.get_recent(n=200)
        if not all_memories:
            return None

        memory_lines = "\n".join(
            f"- {m['text']} (saved: {m['metadata'].get('timestamp', '')[:10]})"
            for m in all_memories
        )

        prompt = f"""You are an expert at analyzing personal notes and memories to build insightful user profiles.

Below are all the facts and memories stored about this user:

{memory_lines}

Generate a structured user profile with EXACTLY these 7 sections. Use the exact section headers below (with their emoji). Under each header write 2-5 concise bullet points. If a section has no relevant data, write "  • Not enough data yet."

🎯 Goals
💡 Interests
🧠 Skills
📌 Important Facts
🕒 Recent Memories
📈 Personality Insights
✅ Suggested Next Actions

Be specific, insightful, and concise. Do not invent facts not present in the memories."""

        return self._call_openai(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=1200,
        )
