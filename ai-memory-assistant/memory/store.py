import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional


class MemoryStore:
    """
    Lightweight persistent memory store backed by a single JSON file.
    Instant startup — no model downloads required.
    Keyword-scored search for relevant memory retrieval.
    """

    def __init__(self, persist_dir: str = ".memory"):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.json_path = self.persist_dir / "memories.json"
        self._memories: list[dict] = self._load()

    def _load(self) -> list[dict]:
        if self.json_path.exists():
            with open(self.json_path) as f:
                return json.load(f)
        return []

    def _save(self):
        with open(self.json_path, "w") as f:
            json.dump(self._memories, f, indent=2)

    def add(self, text: str, metadata: Optional[dict] = None) -> str:
        memory_id = str(uuid.uuid4())
        ts = datetime.utcnow().isoformat()
        meta = {"timestamp": ts, **(metadata or {})}
        self._memories.append({"id": memory_id, "text": text, "metadata": meta})
        self._save()
        return memory_id

    def search(self, query: str, n_results: int = 5) -> list[dict]:
        query_words = set(query.lower().split())
        scored = []
        for m in self._memories:
            text_words = set(m["text"].lower().split())
            score = len(query_words & text_words)
            if score > 0:
                scored.append((score, m))
        scored.sort(key=lambda x: -x[0])
        return [
            {"text": m["text"], "metadata": m["metadata"], "distance": 1.0 - score / 10}
            for score, m in scored[:n_results]
        ]

    def get_recent(self, n: int = 10) -> list[dict]:
        sorted_mems = sorted(
            self._memories,
            key=lambda m: m["metadata"].get("timestamp", ""),
            reverse=True,
        )
        return [{"text": m["text"], "metadata": m["metadata"]} for m in sorted_mems[:n]]

    def count(self) -> int:
        return len(self._memories)

    def clear(self):
        self._memories = []
        self._save()
