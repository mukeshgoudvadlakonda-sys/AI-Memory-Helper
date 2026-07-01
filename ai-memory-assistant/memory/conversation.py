import json
from pathlib import Path
from datetime import datetime
from typing import Optional


class ConversationHistory:
    """
    Manages in-session conversation messages and persists them to disk.
    """

    def __init__(self, session_id: str, history_dir: str = ".memory/sessions"):
        self.session_id = session_id
        self.history_dir = Path(history_dir)
        self.history_dir.mkdir(parents=True, exist_ok=True)
        self.path = self.history_dir / f"{session_id}.json"
        self._messages: list[dict] = self._load()

    def _load(self) -> list[dict]:
        if self.path.exists():
            with open(self.path) as f:
                return json.load(f)
        return []

    def _save(self):
        with open(self.path, "w") as f:
            json.dump(self._messages, f, indent=2)

    def add(self, role: str, content: str):
        self._messages.append({
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow().isoformat(),
        })
        self._save()

    def get_messages(self, max_tokens_approx: int = 6000) -> list[dict]:
        """Return recent messages within the approximate token budget."""
        result = []
        budget = max_tokens_approx
        for msg in reversed(self._messages):
            token_est = len(msg["content"]) // 4
            if budget - token_est < 0:
                break
            budget -= token_est
            result.insert(0, {"role": msg["role"], "content": msg["content"]})
        return result

    def clear(self):
        self._messages = []
        self._save()

    def __len__(self):
        return len(self._messages)

    @property
    def messages(self) -> list[dict]:
        return [{"role": m["role"], "content": m["content"]} for m in self._messages]
