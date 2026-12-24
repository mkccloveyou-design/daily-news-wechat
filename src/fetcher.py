from __future__ import annotations

import difflib
import email.utils
import html
import logging
import re
import ssl
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timedelta, timezone

from .config import AppConfig, CategoryConfig, FeedConfig
from .models import CategoryDigest, NewsItem

logger = logging.getLogger(__name__)

USER_AGENT = (
    "Mozilla/5.0 (compatible; DailyNewsWeChatBot/1.0; +https://github.com/daily-news-wechat)"
)

_TAG_RE = re.compile(r"<[^>]+>")
_WS_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[^\w\u4e00-\u9fff]+")
_TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "ref",
    "spm",
}


def strip_html(text: str) -> str:
    if not text:
        return ""
    cleaned = html.unescape(text)
    cleaned = _TAG_RE.sub(" ", cleaned)
    cleaned = _WS_RE.sub(" ", cleaned).strip()
    return cleaned


def canonicalize_url(url: str) -> str:
    if not url:
        return ""
    parsed = urllib.parse.urlsplit(url.strip())
    query_pairs = [
        (k, v)
        for k, v in urllib.parse.parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in _TRACKING_PARAMS
    ]
    clean_query = urllib.parse.urlencode(query_pairs)
    clean_path = parsed.path.rstrip("/") or "/"
    return urllib.parse.urlunsplit(
        (parsed.scheme.lower(), parsed.netloc.lower(), clean_path, clean_query, "")
    )


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1].lower()
    return tag.lower()


def _find_child_text(elem: ET.Element, candidate_names: tuple[str, ...]) -> str:
    wanted = set(candidate_names)
    for child in elem:
        if _local_name(child.tag) in wanted:
            text = "".join(child.itertext()).strip()
            if text:
                return text
    return ""


def _extract_link(elem: ET.Element) -> str:
    # Atom <link href="..." rel="alternate"/> or RSS <link>url</link>
    fallback = ""
    for child in elem:
        if _local_name(child.tag) != "link":
            continue
        href = child.attrib.get("href", "").strip()
        rel = child.attrib.get("rel", "alternate").strip().lower()
        if href:
            if rel == "alternate":
                return href
            if not fallback:
                fallback = href
        elif child.text and child.text.strip():
            return child.text.strip()
    if fallback:
        return fallback
    guid = _find_child_text(elem, ("guid", "id"))
    if guid.startswith(("http://", "https://")):
        return guid
    return ""


def parse_datetime(raw: str) -> datetime | None:
    if not raw:
        return None
    text = raw.strip()
    # 1. RFC 2822 (most RSS 2.0 feeds)
    try:
        dt = email.utils.parsedate_to_datetime(text)
        if dt is not None:
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
    except (TypeError, ValueError, IndexError):
        pass

    # 2. ISO 8601 (Atom / dc:date)
    iso_candidate = text.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso_candidate)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        pass

    # 3. Common fallback formats
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y/%m/%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(text[:19], fmt).replace(tzinfo=timezone.utc)
            return dt
        except ValueError:
            continue
    return None


def parse_feed_xml(
    xml_bytes: bytes,
    feed: FeedConfig,
    category_id: str,
) -> list[NewsItem]:
    """Parse RSS 2.0, RSS 1.0/RDF, or Atom XML bytes into NewsItem objects."""
    # Some feeds include leading whitespace or BOM before <?xml
    cleaned_bytes = xml_bytes.lstrip(b"\xef\xbb\xbf \t\r\n")
    root = ET.fromstring(cleaned_bytes)

    entries: list[ET.Element] = []
    for elem in root.iter():
        name = _local_name(elem.tag)
        if name in ("item", "entry"):
            entries.append(elem)

    items: list[NewsItem] = []
    for entry in entries:
        title = strip_html(_find_child_text(entry, ("title",)))
        link = _extract_link(entry)
        if not title or not link:
            continue
        low_title = title.lower()
        if any(kw in low_title for kw in ("is hiring", "we're hiring", "正在招聘", "诚聘")):
            continue

        raw_date = _find_child_text(
            entry, ("pubdate", "published", "updated", "date", "created", "issued")
        )
        published_at = parse_datetime(raw_date)
        if published_at is None:
            continue

        raw_summary = _find_child_text(
            entry, ("description", "summary", "encoded", "content")
        )
        summary = strip_html(raw_summary)
        if len(summary) > 400:
            summary = summary[:397].rstrip() + "..."

        items.append(
            NewsItem(
                title=title,
                link=link,
                summary=summary,
                source=feed.name,
                category_id=category_id,
                published_at=published_at,
                region=feed.region,
                lang=feed.lang,
                weight=feed.weight,
            )
        )
    return items


def fetch_single_feed(
    feed: FeedConfig,
    category_id: str,
    timeout: int = 15,
) -> tuple[str, list[NewsItem], str | None]:
    req = urllib.request.Request(
        feed.url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
        },
    )
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            data = resp.read()
        items = parse_feed_xml(data, feed, category_id)
        return feed.name, items, None
    except (urllib.error.URLError, TimeoutError, ET.ParseError, OSError, ValueError) as exc:
        logger.warning("Failed to fetch feed '%s' (%s): %s", feed.name, feed.url, exc)
        return feed.name, [], str(exc)


def _normalize_title(title: str) -> str:
    return _PUNCT_RE.sub("", title.lower())


def filter_and_deduplicate(
    items: list[NewsItem],
    now_utc: datetime,
    window_hours: int = 24,
    similarity_threshold: float = 0.72,
) -> list[NewsItem]:
    """Filter strictly to the last `window_hours` and deduplicate by URL & title similarity."""
    cutoff = now_utc - timedelta(hours=window_hours)
    max_future = now_utc + timedelta(hours=1)

    in_window = [
        item for item in items if cutoff <= item.published_at <= max_future
    ]

    # Sort highest quality + newest first so deduplication preserves the best version
    def _rank_key(it: NewsItem) -> float:
        age_hours = max(0.0, (now_utc - it.published_at).total_seconds() / 3600.0)
        recency_score = max(0.0, 1.0 - age_hours / max(window_hours, 1))
        return it.weight * 1.4 + recency_score

    in_window.sort(key=_rank_key, reverse=True)

    seen_urls: set[str] = set()
    kept_norm_titles: list[str] = []
    deduped: list[NewsItem] = []

    for item in in_window:
        canon_url = canonicalize_url(item.link)
        if canon_url in seen_urls:
            continue

        norm_title = _normalize_title(item.title)
        is_dup = False
        for existing in kept_norm_titles:
            if not norm_title or not existing:
                continue
            if norm_title == existing:
                is_dup = True
                break
            ratio = difflib.SequenceMatcher(None, norm_title, existing).ratio()
            if ratio >= similarity_threshold:
                is_dup = True
                break
        if is_dup:
            continue

        seen_urls.add(canon_url)
        kept_norm_titles.append(norm_title)
        deduped.append(item)

    return deduped


def _select_balanced_candidates(items: list[NewsItem], limit: int = 24) -> list[NewsItem]:
    """Keep balanced domestic and international candidates so neither side crowds out the other."""
    domestic = [it for it in items if it.region == "domestic"]
    intl = [it for it in items if it.region != "domestic"]
    half = limit // 2
    picked = domestic[:half] + intl[:half]
    if len(picked) < limit:
        remaining = domestic[half:] + intl[half:]
        picked.extend(remaining[: limit - len(picked)])
    return picked


def fetch_all_categories(
    config: AppConfig,
    now_utc: datetime | None = None,
) -> list[CategoryDigest]:
    now = now_utc or datetime.now(timezone.utc)
    digests_by_id: dict[str, CategoryDigest] = {}
    raw_items_by_id: dict[str, list[NewsItem]] = {}

    tasks: list[tuple[CategoryConfig, FeedConfig]] = []
    for cat in config.categories:
        digests_by_id[cat.id] = CategoryDigest(
            id=cat.id,
            name=cat.name,
            emoji=cat.emoji,
            accent_color=cat.accent_color,
            description=cat.description,
            max_items=cat.max_items,
            priority=cat.priority,
        )
        raw_items_by_id[cat.id] = []
        for feed in cat.feeds:
            tasks.append((cat, feed))

    with ThreadPoolExecutor(max_workers=config.max_workers) as pool:
        future_map = {
            pool.submit(
                fetch_single_feed, feed, cat.id, config.fetch_timeout_seconds
            ): (cat.id, feed.name)
            for cat, feed in tasks
        }
        for future in as_completed(future_map):
            cat_id, _ = future_map[future]
            feed_name, items, err = future.result()
            if err:
                digests_by_id[cat_id].failed_feeds.append(feed_name)
            else:
                raw_items_by_id[cat_id].extend(items)

    # Deduplicate across categories (keeping highest-priority category first)
    global_seen_urls: set[str] = set()
    global_seen_titles: list[str] = []

    ordered_digests: list[CategoryDigest] = []
    for cat in config.categories:
        digest = digests_by_id[cat.id]
        filtered = filter_and_deduplicate(
            raw_items_by_id[cat.id],
            now_utc=now,
            window_hours=config.window_hours,
        )
        unique_across: list[NewsItem] = []
        for item in filtered:
            canon = canonicalize_url(item.link)
            norm = _normalize_title(item.title)
            if canon in global_seen_urls:
                continue
            if any(
                norm and existing and difflib.SequenceMatcher(None, norm, existing).ratio() >= 0.78
                for existing in global_seen_titles
            ):
                continue
            global_seen_urls.add(canon)
            if norm:
                global_seen_titles.append(norm)
            unique_across.append(item)

        digest.total_fetched = len(unique_across)
        digest.items = _select_balanced_candidates(unique_across, limit=20)
        ordered_digests.append(digest)

    return ordered_digests
