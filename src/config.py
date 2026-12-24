from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

from .models import REGION_DOMESTIC, REGION_INTERNATIONAL


@dataclass
class FeedConfig:
    name: str
    url: str
    lang: str = "en"
    weight: float = 1.0
    region: str = REGION_INTERNATIONAL  # "domestic" | "international"


@dataclass
class CategoryConfig:
    id: str
    name: str
    emoji: str
    accent_color: str
    description: str
    feeds: list[FeedConfig] = field(default_factory=list)
    max_items: int = 0
    priority: bool = False


@dataclass
class AppConfig:
    window_hours: int
    max_items_per_category: int
    fetch_timeout_seconds: int
    max_workers: int
    timezone_name: str
    categories: list[CategoryConfig]

    # WeChat channels
    pushplus_token: str = ""
    pushplus_topic: str = ""
    wecom_webhook_url: str = ""
    serverchan_sendkey: str = ""

    # LLM config (OpenAI-compatible)
    llm_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_model: str = "deepseek-chat"

    # Automatic zh-CN translation when LLM is not configured
    auto_translate: bool = True

    # Optional public dashboard link appended to WeChat push
    dashboard_public_url: str = ""

    @property
    def tz(self) -> ZoneInfo:
        return ZoneInfo(self.timezone_name)

    def active_wechat_channels(self) -> list[str]:
        channels: list[str] = []
        if self.pushplus_token:
            channels.append("pushplus")
        if self.wecom_webhook_url:
            channels.append("wecom")
        if self.serverchan_sendkey:
            channels.append("serverchan")
        return channels


def load_dotenv(env_path: Path) -> None:
    """Minimal zero-dependency .env loader (does not overwrite existing env vars)."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        if key and key not in os.environ:
            os.environ[key] = value


def _env_int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        val = int(raw)
        return val if val > 0 else default
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name, "").strip().lower()
    if not raw:
        return default
    if raw in ("1", "true", "yes", "on"):
        return True
    if raw in ("0", "false", "no", "off"):
        return False
    return default


def load_config(project_root: Path, sources_path: Path | None = None) -> AppConfig:
    load_dotenv(project_root / ".env")
    cfg_path = sources_path or (project_root / "config" / "sources.json")
    raw = json.loads(cfg_path.read_text(encoding="utf-8"))

    settings = raw.get("settings", {})
    categories: list[CategoryConfig] = []
    for cat in raw.get("categories", []):
        feeds = []
        for f in cat.get("feeds", []):
            region = str(f.get("region", REGION_INTERNATIONAL)).strip().lower()
            if region not in (REGION_DOMESTIC, REGION_INTERNATIONAL):
                region = REGION_INTERNATIONAL
            feeds.append(
                FeedConfig(
                    name=f["name"],
                    url=f["url"],
                    lang=f.get("lang", "en"),
                    weight=float(f.get("weight", 1.0)),
                    region=region,
                )
            )
        categories.append(
            CategoryConfig(
                id=cat["id"],
                name=cat["name"],
                emoji=cat.get("emoji", "📰"),
                accent_color=cat.get("accent_color", "#2563eb"),
                description=cat.get("description", ""),
                feeds=feeds,
                max_items=int(cat.get("max_items", 0) or 0),
                priority=bool(cat.get("priority", False)),
            )
        )

    return AppConfig(
        window_hours=_env_int("NEWS_WINDOW_HOURS", int(settings.get("window_hours", 24))),
        max_items_per_category=_env_int(
            "MAX_ITEMS_PER_CATEGORY", int(settings.get("max_items_per_category", 8))
        ),
        fetch_timeout_seconds=int(settings.get("fetch_timeout_seconds", 15)),
        max_workers=int(settings.get("max_workers", 10)),
        timezone_name=os.environ.get("TZ", "").strip() or settings.get("timezone", "Asia/Shanghai"),
        categories=categories,
        pushplus_token=os.environ.get("PUSHPLUS_TOKEN", "").strip(),
        pushplus_topic=os.environ.get("PUSHPLUS_TOPIC", "").strip(),
        wecom_webhook_url=os.environ.get("WECOM_WEBHOOK_URL", "").strip(),
        serverchan_sendkey=os.environ.get("SERVERCHAN_SENDKEY", "").strip(),
        llm_api_key=os.environ.get("LLM_API_KEY", "").strip(),
        llm_base_url=os.environ.get("LLM_BASE_URL", "https://api.deepseek.com/v1").strip().rstrip("/"),
        llm_model=os.environ.get("LLM_MODEL", "deepseek-chat").strip(),
        auto_translate=_env_bool("AUTO_TRANSLATE", True),
        dashboard_public_url=os.environ.get("DASHBOARD_PUBLIC_URL", "").strip(),
    )
