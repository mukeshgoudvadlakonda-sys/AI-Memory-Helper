import json
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional


class MemoryStore:
    """
    Lightweight persistent memory store backed by a single JSON file.
    Instant startup — no model downloads required.
    Keyword-scored search for relevant memory retrieval.
    Duplicate detection and malformed-entry cleanup built in.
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

    # ── Text utilities ──────────────────────────────────────────────────────

    @staticmethod
    def clean_text(text: str) -> str:
        """
        Remove /remember command artifacts and normalize whitespace.

        If the text contains '/remember', only the last meaningful chunk
        after the final '/remember' prefix is kept.
        """
        text = text.strip()
        if "/remember" in text.lower():
            parts = re.split(r'/remember\s*', text, flags=re.IGNORECASE)
            meaningful = [p.strip() for p in parts if p.strip()]
            if meaningful:
                text = meaningful[-1]
        text = re.sub(r'\s+', ' ', text).strip()
        return text

    @staticmethod
    def _normalize(text: str) -> str:
        """
        Normalize text for deduplication comparison.
        Lowercases, removes punctuation, collapses whitespace.
        """
        text = text.lower().strip()
        text = re.sub(r'[^\w\s]', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text

    # ── Core operations ─────────────────────────────────────────────────────

    def is_duplicate(self, text: str) -> bool:
        """Return True if a memory with the same normalized text already exists."""
        text = self.clean_text(text)
        if not text:
            return False
        norm = self._normalize(text)
        return any(self._normalize(m["text"]) == norm for m in self._memories)

    def add(self, text: str, metadata: Optional[dict] = None) -> str:
        """
        Clean, deduplicate, then persist a memory.

        Returns the memory ID (existing ID if it was a duplicate, new ID
        if it was actually inserted). Callers that need to know whether
        the entry is new should call is_duplicate() before calling add().
        """
        text = self.clean_text(text)
        if not text:
            return ""

        norm = self._normalize(text)
        for m in self._memories:
            if self._normalize(m["text"]) == norm:
                return m["id"]

        memory_id = str(uuid.uuid4())
        ts = datetime.utcnow().isoformat()
        meta = {"timestamp": ts, **(metadata or {})}
        self._memories.append({"id": memory_id, "text": text, "metadata": meta})
        self._save()
        return memory_id

    def search(self, query: str, n_results: int = 5) -> list[dict]:
        """Keyword-scored search. Results are deduplicated by normalized text."""
        query_words = set(query.lower().split())
        scored: list[tuple[int, dict]] = []
        seen: set[str] = set()

        for m in self._memories:
            norm = self._normalize(m["text"])
            if norm in seen:
                continue
            seen.add(norm)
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
        """Return the n most recent memories, deduplicated by normalized text."""
        sorted_mems = sorted(
            self._memories,
            key=lambda m: m["metadata"].get("timestamp", ""),
            reverse=True,
        )
        seen: set[str] = set()
        result: list[dict] = []
        for m in sorted_mems:
            norm = self._normalize(m["text"])
            if norm not in seen:
                seen.add(norm)
                result.append({"text": m["text"], "metadata": m["metadata"]})
            if len(result) >= n:
                break
        return result

    def count(self) -> int:
        return len(self._memories)

    def clear(self):
        self._memories = []
        self._save()

    # ── Maintenance ─────────────────────────────────────────────────────────

    def clean_malformed(self) -> int:
        """
        Fix existing entries in-place:
          • Strip /remember command artifacts from memory text.
          • Remove entries that are blank after cleaning.
          • Remove exact/near-exact duplicates (keeps the earliest copy).

        Returns the number of entries modified or removed.
        Only writes to disk when at least one change is made.
        """
        changed = 0
        cleaned: list[dict] = []
        seen: set[str] = set()

        for m in self._memories:
            original = m["text"]
            text = self.clean_text(original)

            if not text:
                changed += 1
                continue

            norm = self._normalize(text)
            if norm in seen:
                changed += 1
                continue

            seen.add(norm)
            if text != original:
                m = {**m, "text": text}
                changed += 1
            cleaned.append(m)

        if changed:
            self._memories = cleaned
            self._save()

        return changed
