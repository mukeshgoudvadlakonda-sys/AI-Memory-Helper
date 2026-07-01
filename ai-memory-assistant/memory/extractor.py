import re
from typing import Optional


# Simple heuristics for what's worth remembering from a conversation turn.
MEMORY_TRIGGERS = [
    r"\bmy name is\b",
    r"\bI am\b",
    r"\bI'm\b",
    r"\bI work\b",
    r"\bI live\b",
    r"\bI like\b",
    r"\bI love\b",
    r"\bI hate\b",
    r"\bI prefer\b",
    r"\bremember (that|this|me)\b",
    r"\bdon't forget\b",
    r"\bkeep in mind\b",
    r"\bI have\b",
    r"\bI use\b",
    r"\bI want\b",
    r"\bmy (goal|project|company|dog|cat|pet|hobby|job|role)\b",
    r"\bI'm working on\b",
    r"\bI'm building\b",
    r"\bI'm learning\b",
    r"\btoday (I|we)\b",
    r"\balways\b",
    r"\busually\b",
    r"\btypically\b",
]

_TRIGGER_RE = re.compile("|".join(MEMORY_TRIGGERS), re.IGNORECASE)


def should_memorize(text: str) -> bool:
    """Quick heuristic check — does this text likely contain personal info worth storing?"""
    return bool(_TRIGGER_RE.search(text))


def extract_facts(text: str) -> list[str]:
    """
    Split a block of text into fact-sized chunks worth individually storing.
    Splits on sentence boundaries and returns non-empty chunks.
    """
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    facts = []
    for sentence in sentences:
        sentence = sentence.strip()
        if sentence and _TRIGGER_RE.search(sentence):
            facts.append(sentence)
    if not facts and should_memorize(text):
        facts = [text.strip()]
    return facts


def summarize_memories(memories: list[dict]) -> str:
    """Format retrieved memories into a block for the system prompt."""
    if not memories:
        return ""
    lines = ["[Relevant memories about the user:]"]
    for i, m in enumerate(memories, 1):
        ts = m.get("metadata", {}).get("timestamp", "")[:10]
        date_str = f" ({ts})" if ts else ""
        lines.append(f"{i}. {m['text']}{date_str}")
    return "\n".join(lines)
