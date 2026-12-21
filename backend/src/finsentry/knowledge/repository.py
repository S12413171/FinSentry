"""Small deterministic, freshness-aware local banking knowledge repository."""

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field


class KnowledgeEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1)
    intent: str = Field(min_length=1)
    category: str = Field(min_length=1)
    patterns: tuple[str, ...] = Field(min_length=1)
    answer: str = Field(min_length=1)
    source_title: str = Field(min_length=1)
    source_url: str | None = None
    effective_date: date | None = None
    last_verified: date
    review_after_days: int = Field(gt=0, le=3650)
    institution: str | None = None
    personalization_required: bool

    def is_fresh(self, today: date) -> bool:
        age_days = (today - self.last_verified).days
        return age_days >= 0 and age_days <= self.review_after_days and (
            self.effective_date is None or self.effective_date <= today
        )


@dataclass(frozen=True)
class KnowledgeMatch:
    entry: KnowledgeEntry
    confidence: float


def _normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9%]+", " ", value.casefold()).strip()


class KnowledgeRepository:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else Path(__file__).with_name("entries.json")
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            entries = tuple(KnowledgeEntry.model_validate(item) for item in raw)
        except Exception as exc:
            raise RuntimeError("local knowledge repository unavailable or invalid") from exc
        if len({entry.id for entry in entries}) != len(entries):
            raise RuntimeError("local knowledge IDs must be unique")
        self.entries = entries

    def categories(self, today: date | None = None) -> tuple[str, ...]:
        current = today or datetime.now(timezone.utc).date()
        return tuple(sorted({entry.category for entry in self.entries if entry.is_fresh(current)}))

    def get(self, entry_id: str, today: date | None = None) -> KnowledgeEntry | None:
        current = today or datetime.now(timezone.utc).date()
        return next((item for item in self.entries if item.id == entry_id and item.is_fresh(current)), None)

    def lookup(
        self,
        query: str,
        intent: str | None = None,
        today: date | None = None,
        threshold: float = 0.58,
    ) -> KnowledgeMatch | None:
        current = today or datetime.now(timezone.utc).date()
        normalized = _normalize(query)
        tokens = set(normalized.split())
        scored: list[KnowledgeMatch] = []
        for entry in self.entries:
            if not entry.is_fresh(current) or (intent and entry.intent != intent):
                continue
            best = 0.0
            for phrase in entry.patterns:
                pattern = _normalize(phrase)
                if pattern and pattern in normalized:
                    best = max(best, 1.0 if pattern == normalized else 0.88)
                else:
                    pattern_tokens = set(pattern.split())
                    if pattern_tokens and tokens:
                        overlap = len(tokens & pattern_tokens)
                        similarity = overlap / (len(tokens) * len(pattern_tokens)) ** 0.5
                        best = max(best, similarity * 0.72)
            if best >= threshold:
                scored.append(KnowledgeMatch(entry, min(best, 1.0)))
        if not scored:
            return None
        return sorted(scored, key=lambda item: (-item.confidence, item.entry.id))[0]
