"""
Intent classifier — determines whether a user message is a store request,
a recall/question, general chat, or ambiguous.
Uses fast regex patterns; no API call required.
"""
import re

# ── Recall patterns (questions about stored info) ─────────────────────────────
_RECALL_PATTERNS = [
    r"\bwhat (is|are|was|were) my\b",
    r"\bwhat do I\b",
    r"\bwhat did I\b",
    r"\bdo I (like|love|hate|prefer|have|use|want|know)\b",
    r"\bwhat('s| is) (my|the)\b",
    r"\btell me (about )?(my|what)\b",
    r"\bremind me\b",
    r"\bwhat have I\b",
    r"\bwho am I\b",
    r"\bwhere do I (live|work|go|study)\b",
    r"\bwhere did I\b",
    r"\bwhat (goal|goals|interest|interests|skill|skills|hobby|hobbies)\b",
    r"\bmy goal\?",
    r"\bdo you (know|remember) (my|what|who|where|when)\b",
    r"\?$",
]

# ── Store patterns (user sharing facts about themselves) ──────────────────────
_STORE_PATTERNS = [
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
    r"\bmy (goal|project|company|dog|cat|pet|hobby|job|role|dream|plan)\b",
    r"\bI'm working on\b",
    r"\bI'm building\b",
    r"\bI'm learning\b",
    r"\bI'm studying\b",
    r"\bI always\b",
    r"\bI usually\b",
    r"\bI typically\b",
    r"\bmy goal is\b",
    r"\bI enjoy\b",
    r"\bI dislike\b",
]

_RECALL_RE = re.compile("|".join(_RECALL_PATTERNS), re.IGNORECASE)
_STORE_RE  = re.compile("|".join(_STORE_PATTERNS),  re.IGNORECASE)

# Phrases that look like store but are actually questions
_QUESTION_OVERRIDE = re.compile(
    r"\bwhat (do|did|is|are|was|were)\b|\bdo you\b|\bcan you\b", re.IGNORECASE
)


def classify_intent(text: str) -> str:
    """
    Classify user intent from natural language text.

    Returns one of:
      "store"   — user is sharing a personal fact to be saved
      "recall"  — user is asking about something in their memories
      "chat"    — general conversation, no memory action needed
      "unclear" — ambiguous; caller should ask for clarification
    """
    text = text.strip()

    is_recall = bool(_RECALL_RE.search(text))
    is_store  = bool(_STORE_RE.search(text))

    # If both patterns fire, question mark (or question words) tips us to recall
    if is_recall and is_store:
        return "recall"

    if is_recall:
        return "recall"

    if is_store:
        return "store"

    return "chat"
