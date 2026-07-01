import os
import json
import uuid
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Optional

try:
    import chromadb
    CHROMA_AVAILABLE = True
except ImportError:
    CHROMA_AVAILABLE = False


class MemoryStore:
    """
    Persistent vector memory store using ChromaDB.
    Falls back to a simple JSON file store if ChromaDB is unavailable.
    """

    def __init__(self, persist_dir: str = ".memory"):
        self.persist_dir = Path(persist_dir)
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        self.json_path = self.persist_dir / "memories.json"

        if CHROMA_AVAILABLE:
            self._client = chromadb.PersistentClient(path=str(self.persist_dir / "chroma"))
            self._collection = self._client.get_or_create_collection(
                name="memories",
                metadata={"hnsw:space": "cosine"},
            )
            self._use_chroma = True
        else:
            self._use_chroma = False
            self._memories: list[dict] = self._load_json()

    def _load_json(self) -> list[dict]:
        if self.json_path.exists():
            with open(self.json_path) as f:
                return json.load(f)
        return []

    def _save_json(self):
        with open(self.json_path, "w") as f:
            json.dump(self._memories, f, indent=2)

    def add(self, text: str, metadata: Optional[dict] = None) -> str:
        memory_id = str(uuid.uuid4())
        ts = datetime.utcnow().isoformat()
        meta = {"timestamp": ts, **(metadata or {})}

        if self._use_chroma:
            self._collection.add(
                documents=[text],
                ids=[memory_id],
                metadatas=[meta],
            )
        else:
            self._memories.append({"id": memory_id, "text": text, "metadata": meta})
            self._save_json()

        return memory_id

    def search(self, query: str, n_results: int = 5) -> list[dict]:
        if self._use_chroma:
            results = self._collection.query(
                query_texts=[query],
                n_results=min(n_results, self._collection.count() or 1),
            )
            docs = results.get("documents", [[]])[0]
            metas = results.get("metadatas", [[]])[0]
            distances = results.get("distances", [[]])[0]
            return [
                {"text": doc, "metadata": meta, "distance": dist}
                for doc, meta, dist in zip(docs, metas, distances)
            ]
        else:
            query_lower = query.lower()
            scored = []
            for m in self._memories:
                score = sum(1 for w in query_lower.split() if w in m["text"].lower())
                scored.append((score, m))
            scored.sort(key=lambda x: -x[0])
            return [
                {"text": m["text"], "metadata": m["metadata"], "distance": 1.0 - score / 10}
                for score, m in scored[:n_results]
                if score > 0
            ]

    def get_recent(self, n: int = 10) -> list[dict]:
        if self._use_chroma:
            all_items = self._collection.get()
            docs = all_items.get("documents", [])
            metas = all_items.get("metadatas", [])
            combined = sorted(
                zip(docs, metas), key=lambda x: x[1].get("timestamp", ""), reverse=True
            )
            return [{"text": doc, "metadata": meta} for doc, meta in combined[:n]]
        else:
            sorted_mems = sorted(
                self._memories,
                key=lambda m: m["metadata"].get("timestamp", ""),
                reverse=True,
            )
            return [{"text": m["text"], "metadata": m["metadata"]} for m in sorted_mems[:n]]

    def count(self) -> int:
        if self._use_chroma:
            return self._collection.count()
        return len(self._memories)

    def clear(self):
        if self._use_chroma:
            self._client.delete_collection("memories")
            self._collection = self._client.get_or_create_collection(
                name="memories",
                metadata={"hnsw:space": "cosine"},
            )
        else:
            self._memories = []
            self._save_json()
