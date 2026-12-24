from __future__ import annotations

import json
import logging
import re
import ssl
import urllib.error
import urllib.request
from datetime import datetime

from .config import AppConfig
from .models import (
    REGION_DOMESTIC,
    REGION_INTERNATIONAL,
    CategoryDigest,
    DailyBrief,
    NewsItem,
)
from .translator import ensure_chinese_items

logger = logging.getLogger(__name__)

_CODE_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.MULTILINE)


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)].rstrip() + "…"


def _pick_balanced_by_region(items: list[NewsItem], max_items: int) -> list[NewsItem]:
    """Select an even mix of domestic and international items up to max_items."""
    domestic = [it for it in items if it.region == REGION_DOMESTIC]
    intl = [it for it in items if it.region != REGION_DOMESTIC]

    dom_quota = max_items // 2
    intl_quota = max_items - dom_quota

    picked_dom = domestic[:dom_quota]
    picked_intl = intl[:intl_quota]

    # Backfill if one region has fewer items than quota
    if len(picked_dom) < dom_quota:
        need = dom_quota - len(picked_dom)
        picked_intl.extend(intl[intl_quota : intl_quota + need])
    elif len(picked_intl) < intl_quota:
        need = intl_quota - len(picked_intl)
        picked_dom.extend(domestic[dom_quota : dom_quota + need])

    return picked_dom + picked_intl


def _cat_limit(cat: CategoryDigest, config: AppConfig) -> int:
    return cat.max_items if cat.max_items > 0 else config.max_items_per_category


def _fallback_brief(
    digests: list[CategoryDigest],
    config: AppConfig,
    now_local: datetime,
) -> DailyBrief:
    selected_categories: list[CategoryDigest] = []
    dom_total = 0
    intl_total = 0

    for cat in digests:
        limit = _cat_limit(cat, config)
        picked = _pick_balanced_by_region(cat.items, limit)
        if config.auto_translate and picked:
            picked = ensure_chinese_items(picked)

        top_items: list[NewsItem] = []
        for item in picked:
            if item.region == REGION_DOMESTIC:
                dom_total += 1
            else:
                intl_total += 1
            display_title = item.title
            display_source = item.source
            # Google News RSS titles often end with " - 媒体名" or " - https://..."
            if " - " in display_title and (
                display_source.startswith(("国内", "国际"))
                or "news.google.com" in item.link
            ):
                parts = display_title.rsplit(" - ", 1)
                suffix = parts[1].strip()
                if suffix.startswith(("http://", "https://")):
                    display_title = parts[0].strip()
                elif len(suffix) <= 16:
                    display_title, display_source = parts[0].strip(), suffix

            clean_summary = item.summary.strip()
            low_sum = clean_summary.lower()
            if (
                low_sum.startswith("article url:")
                or clean_summary.startswith("文章网址：")
                or clean_summary == item.title
                or clean_summary.startswith(display_title[:12])
            ):
                clean_summary = f"来自 {display_source} 的 24 小时内最新动态，点击标题查看完整原文。"
            top_items.append(
                NewsItem(
                    title=_truncate(display_title, 44),
                    link=item.link,
                    summary=_truncate(clean_summary or "点击原文查看完整报道。", 76),
                    source=display_source,
                    category_id=item.category_id,
                    published_at=item.published_at,
                    region=item.region,
                    lang="zh",
                    weight=item.weight,
                    impact="",
                    tag=cat.name,
                    original_title=item.original_title,
                )
            )
        selected_categories.append(
            CategoryDigest(
                id=cat.id,
                name=cat.name,
                emoji=cat.emoji,
                accent_color=cat.accent_color,
                description=cat.description,
                items=top_items,
                total_fetched=cat.total_fetched,
                failed_feeds=cat.failed_feeds,
                max_items=cat.max_items,
                priority=cat.priority,
            )
        )

    focus_names = [c.name for c in selected_categories if c.priority][:4]
    focus_str = "、".join(focus_names) if focus_names else "多板块"
    headline = (
        f"过去 {config.window_hours} 小时全域态势：国内 {dom_total} 条、国际 {intl_total} 条，"
        f"覆盖 {focus_str} 等共 {len(selected_categories)} 大板块，全中文标题已同步。"
    )
    return DailyBrief(
        date_str=now_local.strftime("%Y-%m-%d"),
        generated_at=now_local,
        window_hours=config.window_hours,
        headline_summary=headline,
        categories=selected_categories,
        used_llm=False,
        model_name="",
    )


def _build_llm_prompt(
    digests: list[CategoryDigest],
    config: AppConfig,
    date_str: str,
) -> tuple[str, str, dict[str, list[NewsItem]]]:
    indexed_candidates: dict[str, list[NewsItem]] = {}
    payload_sections: list[dict] = []

    for cat in digests:
        candidates = cat.items[:20]
        indexed_candidates[cat.id] = candidates
        payload_sections.append(
            {
                "category_id": cat.id,
                "category_name": cat.name,
                "is_priority": cat.priority,
                "max_pick": _cat_limit(cat, config),
                "candidates": [
                    {
                        "index": idx,
                        "region": "国内" if item.region == REGION_DOMESTIC else "国际",
                        "source": item.source,
                        "published_at": item.published_at.astimezone(config.tz).strftime("%m-%d %H:%M"),
                        "title": item.title,
                        "snippet": _truncate(item.summary, 200),
                    }
                    for idx, item in enumerate(candidates)
                ],
            }
        )

    system_prompt = (
        "你是一位资深中文情报主编，负责制作每天早上 8:00 的「每日要闻驾驶舱看板」。\n"
        "请从候选新闻中按板块精选过去 24 小时最具价值的新闻，兼顾【国内】与【国际】双维度（每个板块尽量各占一半），并输出严格 JSON。\n\n"
        "核心规范：\n"
        "1. 所有 title、summary、impact 必须使用简洁、专业的简体中文（英文/繁体新闻必须意译为自然中文）。\n"
        "2. 严格去重：同一事件多家报道只保留最权威一条；剔除软文、广告、水文与低信息量内容。\n"
        "3. 每条必须通过 source_index 指向候选列表中的真实下标，严禁编造新闻或链接。\n"
        "4. region 只能填 \"domestic\"（国内消息）或 \"international\"（国际消息），可结合新闻主体所属地区精确归类。\n"
        "5. 极简驾驶舱风格字数要求：title ≤ 28 字；summary 35~68 字；impact ≤ 26 字；tag 2~4 字。\n"
        "6. 只返回合法 JSON，不要输出任何额外解释。"
    )

    schema_hint = {
        "headline_summary": "1~2句今日全局晨报态势（35~70字），提炼国内与国际最核心的主线",
        "categories": {
            "<category_id>": [
                {
                    "source_index": 0,
                    "region": "domestic",
                    "tag": "AI",
                    "title": "极简有力的中文新闻标题",
                    "summary": "一两句话交代核心事实与关键数字。",
                    "impact": "一句话点出关键影响。",
                }
            ]
        },
    }

    user_prompt = (
        f"日期：{date_str}（过去 {config.window_hours} 小时候选新闻）\n"
        f"请严格按以下 JSON 结构返回：\n{json.dumps(schema_hint, ensure_ascii=False, indent=2)}\n\n"
        f"候选新闻列表：\n{json.dumps(payload_sections, ensure_ascii=False)}"
    )
    return system_prompt, user_prompt, indexed_candidates


def _call_openai_compatible(
    config: AppConfig,
    system_prompt: str,
    user_prompt: str,
) -> dict:
    url = f"{config.llm_base_url}/chat/completions"
    body = {
        "model": config.llm_model,
        "temperature": 0.2,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    }
    data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {config.llm_api_key}",
        },
        method="POST",
    )
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=90, context=ctx) as resp:
        raw_resp = json.loads(resp.read().decode("utf-8"))

    content = raw_resp["choices"][0]["message"]["content"].strip()
    cleaned = _CODE_FENCE_RE.sub("", content).strip()
    return json.loads(cleaned)


def summarize_brief(
    digests: list[CategoryDigest],
    config: AppConfig,
    now_local: datetime,
    enable_llm: bool = True,
) -> DailyBrief:
    total_candidates = sum(len(d.items) for d in digests)
    if not enable_llm or not config.llm_api_key or total_candidates == 0:
        return _fallback_brief(digests, config, now_local)

    date_str = now_local.strftime("%Y-%m-%d")
    system_prompt, user_prompt, indexed = _build_llm_prompt(digests, config, date_str)

    try:
        parsed = _call_openai_compatible(config, system_prompt, user_prompt)
    except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError, OSError) as exc:
        logger.error("LLM summarization failed (%s); falling back to balanced auto-translated brief.", exc)
        return _fallback_brief(digests, config, now_local)

    cat_map = parsed.get("categories", {})
    final_categories: list[CategoryDigest] = []

    for cat in digests:
        limit = _cat_limit(cat, config)
        candidates = indexed.get(cat.id, [])
        picked_entries = cat_map.get(cat.id, [])
        used_indices: set[int] = set()
        items: list[NewsItem] = []

        if isinstance(picked_entries, list):
            for entry in picked_entries:
                if len(items) >= limit:
                    break
                if not isinstance(entry, dict):
                    continue
                idx = entry.get("source_index")
                if not isinstance(idx, int) or idx < 0 or idx >= len(candidates):
                    continue
                if idx in used_indices:
                    continue
                used_indices.add(idx)
                orig = candidates[idx]
                region = str(entry.get("region") or orig.region).strip().lower()
                if region not in (REGION_DOMESTIC, REGION_INTERNATIONAL):
                    region = orig.region
                items.append(
                    NewsItem(
                        title=str(entry.get("title") or orig.title).strip(),
                        link=orig.link,  # Always grounded in fetched URL
                        summary=str(entry.get("summary") or orig.summary).strip(),
                        source=orig.source,
                        category_id=cat.id,
                        published_at=orig.published_at,
                        region=region,
                        lang="zh",
                        weight=orig.weight,
                        impact=str(entry.get("impact") or "").strip(),
                        tag=str(entry.get("tag") or cat.name).strip(),
                        original_title=orig.title,
                    )
                )

        # Backfill gracefully if LLM returned empty for a category that had candidates
        if not items and candidates:
            backfill = _pick_balanced_by_region(candidates, limit)
            if config.auto_translate:
                backfill = ensure_chinese_items(backfill)
            for orig in backfill:
                items.append(
                    NewsItem(
                        title=_truncate(orig.title, 44),
                        link=orig.link,
                        summary=_truncate(orig.summary or "点击原文查看详情。", 76),
                        source=orig.source,
                        category_id=cat.id,
                        published_at=orig.published_at,
                        region=orig.region,
                        lang="zh",
                        weight=orig.weight,
                        tag=cat.name,
                        original_title=orig.original_title,
                    )
                )
        elif config.auto_translate and items:
            # Safety net: guarantee every title is Chinese even if LLM left one untranslated
            items = ensure_chinese_items(items)

        final_categories.append(
            CategoryDigest(
                id=cat.id,
                name=cat.name,
                emoji=cat.emoji,
                accent_color=cat.accent_color,
                description=cat.description,
                items=items,
                total_fetched=cat.total_fetched,
                failed_feeds=cat.failed_feeds,
                max_items=cat.max_items,
                priority=cat.priority,
            )
        )

    headline = str(parsed.get("headline_summary") or "").strip()
    if not headline:
        headline = f"{date_str} 过去 {config.window_hours} 小时国内与国际全域要闻已同步。"

    return DailyBrief(
        date_str=date_str,
        generated_at=now_local,
        window_hours=config.window_hours,
        headline_summary=headline,
        categories=final_categories,
        used_llm=True,
        model_name=config.llm_model,
    )
