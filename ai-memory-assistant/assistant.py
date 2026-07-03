import os
from datetime import datetime
from openai import OpenAI

from memory.store import MemoryStore
from memory.extractor import should_memorize, extract_facts, summarize_memories
from memory.conversation import ConversationHistory
from memory.intent import classify_intent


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
        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.auto_memorize = auto_memorize
        self.memory = MemoryStore(persist_dir=memory_dir)
        self.history = ConversationHistory(session_id=session_id, history_dir=f"{memory_dir}/sessions")

    def _build_system_prompt(self, user_message: str) -> str:
        relevant = self.memory.search(user_message, n_results=5)
        memory_block = summarize_memories(relevant)
        if memory_block:
            return f"{BASE_SYSTEM_PROMPT}\n\n{memory_block}"
        return BASE_SYSTEM_PROMPT

    def _maybe_memorize(self, user_message: str):
        if not self.auto_memorize:
            return []
        facts = extract_facts(user_message)
        stored = []
        for fact in facts:
            mem_id = self.memory.add(fact, metadata={"source": "user", "session": self.history.session_id})
            stored.append(fact)
        return stored

    def chat(self, user_message: str) -> tuple[str, list[str]]:
        """
        Send a message to the assistant.
        Returns (assistant_reply, newly_stored_memories).
        """
        stored_memories = self._maybe_memorize(user_message)
        system_prompt = self._build_system_prompt(user_message)
        self.history.add("user", user_message)

        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(self.history.get_messages())

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=0.7,
            max_tokens=1024,
        )
        reply = response.choices[0].message.content or ""
        self.history.add("assistant", reply)
        return reply, stored_memories

    def quick_store(self, text: str) -> list[str]:
        """
        Extract and store facts from text. Returns list of stored facts.
        Used for natural-language store intent (no AI reply needed).
        """
        facts = extract_facts(text)
        if not facts:
            # store the whole sentence if extractor found nothing specific
            facts = [text.strip()]
        stored = []
        for fact in facts:
            self.memory.add(fact, metadata={"source": "auto", "session": self.history.session_id})
            stored.append(fact)
        return stored

    def recall_answer(self, query: str) -> tuple[str, list[dict]]:
        """
        Search memories and answer a recall question in natural language.
        Returns (answer_text, memories_used).
        """
        memories = self.memory.search(query, n_results=8)
        if not memories:
            return "", []

        memory_block = summarize_memories(memories)
        prompt = (
            f'The user asked: "{query}"\n\n'
            f"{memory_block}\n\n"
            "Answer the user's question naturally and concisely using only the information "
            "from their stored memories. If the memories only partially answer the question, "
            "say so honestly. Do not invent facts."
        )
        response = self.client.chat.completions.create(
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
        return response.choices[0].message.content or "", memories

    def remember(self, fact: str) -> str:
        """Manually store a fact in memory."""
        mem_id = self.memory.add(fact, metadata={"source": "manual", "session": self.history.session_id})
        return mem_id

    def recall(self, query: str, n: int = 5) -> list[dict]:
        """Search memories matching a query."""
        return self.memory.search(query, n_results=n)

    def recent_memories(self, n: int = 10) -> list[dict]:
        """Get the most recently stored memories."""
        return self.memory.get_recent(n=n)

    def memory_count(self) -> int:
        return self.memory.count()

    def clear_history(self):
        self.history.clear()

    def clear_memories(self):
        self.memory.clear()

    def summarize(self) -> str | None:
        """
        Generate an AI-powered structured user profile from all stored memories.
        Returns the profile string, or None if there are no memories.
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

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.4,
            max_tokens=1200,
        )
        return response.choices[0].message.content or ""
