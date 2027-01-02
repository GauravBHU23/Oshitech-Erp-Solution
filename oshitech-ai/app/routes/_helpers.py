from __future__ import annotations

import json
import re
from typing import Any, Dict, Optional

LANGUAGE_INSTRUCTION = {
    "en": "Respond in clear, professional English.",
    "hi": "Respond in simple, polite Hindi using Devanagari script.",
    "hinglish": (
        "Respond in friendly, clear Hinglish written STRICTLY in Latin/English letters ONLY "
        "(for example: 'Aap /fees section mein receipt dekh sakte hain'). "
        "DO NOT use Devanagari/Hindi script."
    ),
}

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


def extract_json(text: str) -> Optional[Any]:
    """Parse JSON from a raw LLM response, tolerating markdown code fences."""
    if not text:
        return None
    cleaned = text.strip()
    try:
        return json.loads(cleaned)
    except ValueError:
        pass
    fence = _JSON_BLOCK_RE.search(cleaned)
    if fence:
        try:
            return json.loads(fence.group(1).strip())
        except ValueError:
            pass
    # Last resort: slice between outermost braces or brackets
    for open_ch, close_ch in (("{", "}"), ("[", "]")):
        start = cleaned.find(open_ch)
        end = cleaned.rfind(close_ch)
        if start != -1 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except ValueError:
                continue
    return None


def language_rule(language: str) -> str:
    return LANGUAGE_INSTRUCTION.get(language, LANGUAGE_INSTRUCTION["hinglish"])


def safe_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}
