from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


REGION_DOMESTIC = "domestic"
REGION_INTERNATIONAL = "international"


@dataclass
class NewsItem:
    title: str
    link: str
    summary: str
    source: str
    category_id: str
    published_at: datetime
    region: str = REGION_INTERNATIONAL  # "domestic" (国内消息) | "international" (国际消息)
    lang: str = "zh"
    weight: float = 1.0
    impact: str = ""
    tag: str = ""
    original_title: str = ""

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["published_at"] = self.published_at.isoformat()
        return data


@dataclass
class CategoryDigest:
    id: str
    name: str
    emoji: str
    accent_color: str
    description: str
    items: list[NewsItem] = field(default_factory=list)
    total_fetched: int = 0
    failed_feeds: list[str] = field(default_factory=list)
    max_items: int = 0
    priority: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "emoji": self.emoji,
            "accent_color": self.accent_color,
            "description": self.description,
            "priority": self.priority,
            "total_fetched": self.total_fetched,
            "failed_feeds": self.failed_feeds,
            "items": [item.to_dict() for item in self.items],
        }


@dataclass
class DailyBrief:
    date_str: str
    generated_at: datetime
    window_hours: int
    headline_summary: str
    categories: list[CategoryDigest] = field(default_factory=list)
    used_llm: bool = False
    model_name: str = ""

    @property
    def all_items(self) -> list[NewsItem]:
        return [item for cat in self.categories for item in cat.items]

    @property
    def total_items(self) -> int:
        return sum(len(cat.items) for cat in self.categories)

    @property
    def domestic_count(self) -> int:
        return sum(1 for item in self.all_items if item.region == REGION_DOMESTIC)

    @property
    def international_count(self) -> int:
        return sum(1 for item in self.all_items if item.region != REGION_DOMESTIC)

    @property
    def total_fetched(self) -> int:
        return sum(cat.total_fetched for cat in self.categories)

    def items_by_region(self, region: str) -> list[tuple[CategoryDigest, NewsItem]]:
        pairs: list[tuple[CategoryDigest, NewsItem]] = []
        for cat in self.categories:
            for item in cat.items:
                if item.region == region:
                    pairs.append((cat, item))
        pairs.sort(key=lambda pair: pair[1].published_at, reverse=True)
        return pairs

    def to_dict(self) -> dict[str, Any]:
        return {
            "date_str": self.date_str,
            "generated_at": self.generated_at.isoformat(),
            "window_hours": self.window_hours,
            "headline_summary": self.headline_summary,
            "used_llm": self.used_llm,
            "model_name": self.model_name,
            "total_items": self.total_items,
            "domestic_count": self.domestic_count,
            "international_count": self.international_count,
            "total_fetched": self.total_fetched,
            "categories": [cat.to_dict() for cat in self.categories],
        }
