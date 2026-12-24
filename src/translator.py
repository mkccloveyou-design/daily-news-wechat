from __future__ import annotations

import json
import logging
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from .models import NewsItem

logger = logging.getLogger(__name__)

_CJK_RE = re.compile(r"[\u4e00-\u9fff]")
_LATIN_RE = re.compile(r"[A-Za-z]")
# Common Traditional Chinese characters that differ from Simplified Chinese
_TRAD_HINT_RE = re.compile(
    r"[國會貿易戰術萬與為從這點開關門長車馬飛體學醫藥際網電機數據場廣東臺灣香港歐亞經評報稱將讓說還給對實業發動過擊斃輛傷療無險頭號處區線總聯運產價創勢]"
)

_CACHE: dict[str, str] = {}


def is_mostly_chinese(text: str) -> bool:
    if not text:
        return True
    cjk = len(_CJK_RE.findall(text))
    latin = len(_LATIN_RE.findall(text))
    if cjk == 0:
        return False
    return cjk >= 4 and cjk >= latin * 0.45


def needs_zh_cn_translation(text: str) -> bool:
    if not text or not text.strip():
        return False
    if not is_mostly_chinese(text):
        return True
    # Also normalize Traditional Chinese headlines/summaries to Simplified Chinese
    if len(_TRAD_HINT_RE.findall(text)) >= 2:
        return True
    return False


def translate_to_zh_cn(text: str, timeout: int = 8) -> str:
    """Translate foreign or Traditional Chinese text into Simplified Chinese (zero-dependency)."""
    cleaned = (text or "").strip()
    if not cleaned or not needs_zh_cn_translation(cleaned):
        return cleaned

    if cleaned in _CACHE:
        return _CACHE[cleaned]

    source_lang = "zh-TW" if is_mostly_chinese(cleaned) else "auto"
    params = urllib.parse.urlencode(
        {
            "client": "gtx",
            "sl": source_lang,
            "tl": "zh-CN",
            "dt": "t",
            "q": cleaned[:600],
        }
    )
    url = f"https://translate.googleapis.com/translate_a/single?{params}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; DailyNewsWeChatBot/1.0)"},
    )
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        translated = "".join(
            segment[0] for segment in (data[0] or []) if segment and segment[0]
        ).replace("\u200b", "").strip()
        if translated:
            _CACHE[cleaned] = translated
            return translated
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, IndexError, TypeError) as exc:
        logger.debug("Primary auto-translation skipped for '%s...': %s", cleaned[:24], exc)

    # Secondary fallback: MyMemory public translation API (for English -> Simplified Chinese)
    if not is_mostly_chinese(cleaned):
        try:
            mm_params = urllib.parse.urlencode({"q": cleaned[:480], "langpair": "en|zh-CN"})
            mm_req = urllib.request.Request(
                f"https://api.mymemory.translated.net/get?{mm_params}",
                headers={"User-Agent": "Mozilla/5.0 (compatible; DailyNewsWeChatBot/1.0)"},
            )
            with urllib.request.urlopen(mm_req, timeout=timeout, context=ctx) as resp:
                mm_data = json.loads(resp.read().decode("utf-8"))
            translated = str(mm_data.get("responseData", {}).get("translatedText") or "").strip()
            if translated and is_mostly_chinese(translated):
                _CACHE[cleaned] = translated
                return translated
        except Exception as exc:
            logger.debug("Fallback auto-translation skipped: %s", exc)
    return cleaned


def _translate_single_item(item: NewsItem, timeout: int) -> NewsItem:
    new_title = translate_to_zh_cn(item.title, timeout=timeout)
    new_summary = translate_to_zh_cn(item.summary, timeout=timeout) if item.summary else ""
    original_title = item.original_title or (item.title if new_title != item.title else "")
    return NewsItem(
        title=new_title,
        link=item.link,
        summary=new_summary,
        source=item.source,
        category_id=item.category_id,
        published_at=item.published_at,
        region=item.region,
        lang="zh",
        weight=item.weight,
        impact=item.impact,
        tag=item.tag,
        original_title=original_title,
    )


def ensure_chinese_items(
    items: list[NewsItem],
    max_workers: int = 8,
    timeout: int = 8,
) -> list[NewsItem]:
    """Ensure every item's title and summary are in Simplified Chinese concurrently."""
    if not items:
        return []
    to_translate = [
        idx
        for idx, it in enumerate(items)
        if needs_zh_cn_translation(it.title) or needs_zh_cn_translation(it.summary)
    ]
    if not to_translate:
        return items

    result = list(items)
    with ThreadPoolExecutor(max_workers=min(max_workers, len(to_translate))) as pool:
        futures = {
            pool.submit(_translate_single_item, items[idx], timeout): idx
            for idx in to_translate
        }
        for future, idx in futures.items():
            try:
                result[idx] = future.result()
            except Exception as exc:  # pragma: no cover - defensive fallback
                logger.debug("Translation worker failed at index %d: %s", idx, exc)
    return result
