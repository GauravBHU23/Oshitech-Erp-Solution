from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Dict, List, Set

_DOCS_PATH = Path(__file__).parent / "docs.json"
_TOKEN_RE = re.compile(r"[\w\u0900-\u097F]+", re.UNICODE)
_STOPWORDS = {
    "the", "is", "am", "are", "a", "an", "in", "on", "to", "for", "of", "and", "or",
    "me", "my", "i", "we", "you", "ka", "ki", "ke", "ko", "se", "hai", "hain", "ho",
    "kya", "kaise", "mera", "meri", "mere", "karo", "batao", "bata", "please", "pls",
}


class KnowledgeRetriever:
    """Fast, zero-dependency RAG retriever over Oshitech ERP & STRE docs."""

    def __init__(self, docs_path: Path = _DOCS_PATH) -> None:
        self.docs: List[dict] = json.loads(docs_path.read_text(encoding="utf-8"))
        self._doc_tokens: List[Set[str]] = []
        self._df: Dict[str, int] = {}

        for doc in self.docs:
            text = f"{doc['title']} {' '.join(doc.get('tags', []))} {doc['content']}"
            tokens = self._tokenize(text)
            self._doc_tokens.append(tokens)
            for tok in tokens:
                self._df[tok] = self._df.get(tok, 0) + 1

    @staticmethod
    def _tokenize(text: str) -> Set[str]:
        return {
            t.lower()
            for t in _TOKEN_RE.findall(text or "")
            if len(t) > 1 and t.lower() not in _STOPWORDS
        }

    def search(self, query: str, *, scope: str = "all", top_k: int = 3) -> List[dict]:
        q_tokens = self._tokenize(query)
        if not q_tokens:
            return []

        n_docs = max(len(self.docs), 1)
        scored: List[dict] = []

        for doc, d_tokens in zip(self.docs, self._doc_tokens):
            if scope != "all" and doc.get("scope") not in {scope, "public"}:
                continue
            tags = {t.lower() for t in doc.get("tags", [])}
            overlap = q_tokens & d_tokens
            if not overlap:
                continue
            score = 0.0
            for tok in overlap:
                idf = math.log((n_docs + 1) / (self._df.get(tok, 0) + 1)) + 1.0
                weight = 2.2 if tok in tags else 1.0
                score += idf * weight
            scored.append({**doc, "score": round(score, 2)})

        scored.sort(key=lambda d: d["score"], reverse=True)
        return scored[:top_k]


retriever = KnowledgeRetriever()
