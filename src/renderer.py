from __future__ import annotations

import html
import json
from zoneinfo import ZoneInfo

from .models import (
    REGION_DOMESTIC,
    REGION_INTERNATIONAL,
    CategoryDigest,
    DailyBrief,
    NewsItem,
)

_WEEKDAYS_ZH = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def _esc(text: str) -> str:
    return html.escape(text or "", quote=True)


def _format_local_date(brief: DailyBrief) -> str:
    dt = brief.generated_at
    weekday = _WEEKDAYS_ZH[dt.weekday()]
    return f"{dt.year}.{dt.month:02d}.{dt.day:02d} {weekday}"


def _format_item_time(item: NewsItem, tz: ZoneInfo) -> str:
    return item.published_at.astimezone(tz).strftime("%H:%M")


def _format_item_datetime(item: NewsItem, tz: ZoneInfo) -> str:
    return item.published_at.astimezone(tz).strftime("%m-%d %H:%M")


def build_push_title(brief: DailyBrief) -> str:
    return f"每日要闻驾驶舱｜{brief.date_str}（国内 {brief.domestic_count} · 国际 {brief.international_count}）"


def _grouped_regions(
    brief: DailyBrief,
) -> list[tuple[str, str, str, list[tuple[CategoryDigest, NewsItem]]]]:
    return [
        (
            REGION_DOMESTIC,
            "🇨🇳",
            "国内消息",
            brief.items_by_region(REGION_DOMESTIC),
        ),
        (
            REGION_INTERNATIONAL,
            "🌐",
            "国际消息",
            brief.items_by_region(REGION_INTERNATIONAL),
        ),
    ]


def render_wechat_html(
    brief: DailyBrief,
    tz: ZoneInfo,
    dashboard_public_url: str = "",
) -> str:
    """Render an integrated minimalist cockpit HTML card optimized for PushPlus inside WeChat."""
    date_label = _format_local_date(brief)
    time_label = brief.generated_at.strftime("%H:%M")

    region_blocks: list[str] = []
    for region_id, flag, region_label, pairs in _grouped_regions(brief):
        accent = "#38bdf8" if region_id == REGION_INTERNATIONAL else "#ef4444"
        rows_html: list[str] = []
        if not pairs:
            rows_html.append(
                '<div style="padding:14px 16px;font-size:13px;color:#94a3b8;">过去 24 小时暂无新增要闻。</div>'
            )
        else:
            for idx, (cat, item) in enumerate(pairs, start=1):
                border_top = "" if idx == 1 else "border-top:1px solid #1e293b;"
                impact_line = ""
                if item.impact:
                    impact_line = (
                        f'<div style="margin-top:5px;font-size:12px;color:#fbbf24;line-height:1.5;">'
                        f'▸ {_esc(item.impact)}</div>'
                    )
                rows_html.append(
                    f'<div style="padding:12px 16px;{border_top}">'
                    f'<div style="font-size:11px;color:#94a3b8;margin-bottom:4px;">'
                    f'<span style="display:inline-block;padding:1px 6px;border-radius:3px;'
                    f'background:{_esc(cat.accent_color)}22;color:{_esc(cat.accent_color)};'
                    f'font-weight:600;margin-right:6px;">{_esc(cat.name)}</span>'
                    f'<span>{_esc(item.source)}</span> · '
                    f'<span style="font-family:monospace;">{_format_item_time(item, tz)}</span>'
                    f'</div>'
                    f'<div style="font-size:14.5px;font-weight:600;line-height:1.45;">'
                    f'<a href="{_esc(item.link)}" style="color:#f8fafc;text-decoration:none;">'
                    f'{idx:02d}. {_esc(item.title)}</a></div>'
                    f'<div style="margin-top:4px;font-size:12.5px;color:#cbd5e1;line-height:1.55;">'
                    f'{_esc(item.summary)}</div>'
                    f'{impact_line}'
                    f'</div>'
                )

        region_blocks.append(
            f'<div style="border-top:1px solid #1e293b;">'
            f'<div style="padding:10px 16px;background:#0b1120;border-bottom:1px solid #1e293b;'
            f'display:flex;justify-content:space-between;align-items:center;">'
            f'<span style="font-size:13px;font-weight:700;color:#f8fafc;letter-spacing:0.4px;">'
            f'<span style="display:inline-block;width:7px;height:7px;border-radius:50%;'
            f'background:{accent};margin-right:7px;vertical-align:middle;"></span>'
            f'{flag} {region_label}</span>'
            f'<span style="font-size:11.5px;color:#64748b;font-family:monospace;">{len(pairs)} 条</span>'
            f'</div>'
            f'{"".join(rows_html)}'
            f'</div>'
        )

    cat_stats = " · ".join(
        f"{_esc(cat.name)} {len(cat.items)}" for cat in brief.categories
    )

    dashboard_link_html = ""
    if dashboard_public_url:
        dashboard_link_html = (
            f'<div style="padding:12px 16px;border-top:1px solid #1e293b;text-align:center;">'
            f'<a href="{_esc(dashboard_public_url)}" style="display:inline-block;padding:7px 16px;'
            f'border-radius:6px;background:#1e293b;color:#38bdf8;font-size:12.5px;font-weight:600;'
            f'text-decoration:none;border:1px solid #334155;">打开完整交互式驾驶舱 ↗</a></div>'
        )

    return (
        '<div style="max-width:680px;margin:0 auto;background:#0f172a;color:#f8fafc;'
        'font-family:-apple-system,BlinkMacSystemFont,\'PingFang SC\',\'Helvetica Neue\',sans-serif;'
        'border-radius:12px;overflow:hidden;border:1px solid #1e293b;">'
        '<div style="padding:16px 16px 14px;background:#090d14;">'
        '<div style="font-size:11px;color:#64748b;letter-spacing:0.8px;font-family:monospace;">'
        f'● DAILY COCKPIT · {_esc(date_label)} {time_label} · 24H</div>'
        '<div style="margin-top:6px;font-size:19px;font-weight:800;color:#f8fafc;">'
        '每日要闻驾驶舱</div>'
        '<div style="margin-top:8px;font-size:12px;color:#94a3b8;font-family:monospace;">'
        f'国内 <strong style="color:#f8fafc;">{brief.domestic_count}</strong> ｜ '
        f'国际 <strong style="color:#f8fafc;">{brief.international_count}</strong> ｜ '
        f'{cat_stats}</div>'
        f'<div style="margin-top:10px;padding:9px 11px;background:#111827;border-left:2px solid #38bdf8;'
        f'border-radius:4px;font-size:12.5px;color:#cbd5e1;line-height:1.6;">'
        f'{_esc(brief.headline_summary)}</div>'
        '</div>'
        f'{"".join(region_blocks)}'
        f'{dashboard_link_html}'
        f'<div style="padding:10px 16px;background:#090d14;border-top:1px solid #1e293b;'
        f'text-align:center;font-size:11px;color:#475569;">'
        f'24 小时抓取池 {brief.total_fetched} 条 → 精选 {brief.total_items} 条 · 每日 08:00 自动送达</div>'
        '</div>'
    )


def render_serverchan_markdown(
    brief: DailyBrief,
    tz: ZoneInfo,
    dashboard_public_url: str = "",
) -> str:
    """Render concise cockpit Markdown grouped by Domestic vs International for ServerChan."""
    lines: list[str] = [
        f"## 每日要闻驾驶舱 · {_format_local_date(brief)}",
        "",
        f"> {brief.headline_summary}",
        "",
        f"国内 **{brief.domestic_count}** 条 ｜ 国际 **{brief.international_count}** 条 ｜ 统计窗口：过去 {brief.window_hours} 小时",
        "",
    ]

    for _, flag, region_label, pairs in _grouped_regions(brief):
        lines.append(f"### {flag} {region_label}（{len(pairs)} 条）")
        lines.append("")
        if not pairs:
            lines.append("- 过去 24 小时暂无新增要闻。")
            lines.append("")
            continue
        for idx, (cat, item) in enumerate(pairs, start=1):
            lines.append(f"**{idx:02d}. [{cat.name}] [{item.title}]({item.link})**")
            lines.append(f"{item.summary}")
            if item.impact:
                lines.append(f"> ▸ {item.impact}")
            lines.append(f"*{item.source} · {_format_item_datetime(item, tz)}*")
            lines.append("")

    if dashboard_public_url:
        lines.append("---")
        lines.append(f"👉 [打开交互式每日驾驶舱]({dashboard_public_url})")

    return "\n".join(lines).strip()


def _render_wecom_region_blocks(
    flag: str,
    region_label: str,
    pairs: list[tuple[CategoryDigest, NewsItem]],
    tz: ZoneInfo,
) -> list[str]:
    header = f"### {flag} {region_label}（{len(pairs)} 条）"
    if not pairs:
        return [f"{header}\n> 过去 24 小时暂无新增要闻。"]

    blocks: list[str] = [header]
    for idx, (cat, item) in enumerate(pairs, start=1):
        lines = [
            f"**{idx:02d}.【{cat.name}】[{item.title}]({item.link})**",
            f"> {item.summary}",
        ]
        if item.impact:
            lines.append(f'> <font color="warning">▸ </font>{item.impact}')
        lines.append(
            f'<font color="comment">{item.source} · {_format_item_datetime(item, tz)}</font>'
        )
        blocks.append("\n".join(lines))
    return blocks


def render_wecom_markdown_chunks(
    brief: DailyBrief,
    tz: ZoneInfo,
    dashboard_public_url: str = "",
    max_bytes: int = 3900,
) -> list[str]:
    """Render WeCom Markdown grouped by Domestic/International and split safely under 4096 UTF-8 bytes."""
    header = (
        f"## 每日要闻驾驶舱｜{brief.date_str}\n"
        f'> <font color="info">态势：</font>{brief.headline_summary}\n'
        f'<font color="comment">国内 {brief.domestic_count} 条 · 国际 {brief.international_count} 条 · 过去 {brief.window_hours}H</font>'
    )
    footer = (
        f"\n---\n👉 [打开完整驾驶舱]({dashboard_public_url})"
        if dashboard_public_url
        else ""
    )

    chunks: list[str] = []
    current = header

    def _byte_len(text: str) -> int:
        return len(text.encode("utf-8"))

    for _, flag, region_label, pairs in _grouped_regions(brief):
        parts = _render_wecom_region_blocks(flag, region_label, pairs, tz)
        full_region = "\n\n".join(parts)

        candidate = f"{current}\n\n{full_region}" if current else full_region
        if _byte_len(candidate) <= max_bytes:
            current = candidate
            continue

        if current:
            chunks.append(current)
            current = ""

        if _byte_len(full_region) <= max_bytes:
            current = full_region
            continue

        reg_header = parts[0]
        sub = reg_header
        for item_block in parts[1:]:
            test = f"{sub}\n\n{item_block}"
            if _byte_len(test) <= max_bytes:
                sub = test
            else:
                if sub:
                    chunks.append(sub)
                sub = f"{reg_header}（续）\n\n{item_block}"
        current = sub

    if footer:
        if _byte_len(current + footer) <= max_bytes:
            current += footer
        else:
            if current:
                chunks.append(current)
            current = footer.strip()

    if current:
        chunks.append(current)

    return chunks


def _select_top_highlights(
    brief: DailyBrief,
    top_n: int = 5,
) -> list[tuple[CategoryDigest, NewsItem]]:
    """
    Pick up to `top_n` highest-signal headlines across priority sectors
    (World/Politics, Finance, Tech, Military), balancing domestic and international.
    """
    priority_cats = [c for c in brief.categories if c.priority and c.items]
    other_cats = [c for c in brief.categories if not c.priority and c.items]
    ordered_cats = priority_cats + other_cats

    selected: list[tuple[CategoryDigest, NewsItem]] = []
    seen_links: set[str] = set()

    # Round 1: pick 1 top domestic and 1 top international alternating across priority sectors
    preferred_regions = [
        REGION_DOMESTIC,
        REGION_INTERNATIONAL,
        REGION_DOMESTIC,
        REGION_INTERNATIONAL,
        REGION_INTERNATIONAL,
    ]
    for idx, cat in enumerate(ordered_cats):
        if len(selected) >= top_n:
            break
        want_region = preferred_regions[idx % len(preferred_regions)]
        candidate = next(
            (it for it in cat.items if it.region == want_region and it.link not in seen_links),
            None,
        ) or next((it for it in cat.items if it.link not in seen_links), None)
        if candidate is not None:
            selected.append((cat, candidate))
            seen_links.add(candidate.link)

    # Round 2: if still fewer than top_n (e.g. 4 priority sectors -> fill 5th slot with top world/finance item)
    if len(selected) < top_n:
        for cat in ordered_cats:
            for item in cat.items:
                if len(selected) >= top_n:
                    break
                if item.link in seen_links:
                    continue
                selected.append((cat, item))
                seen_links.add(item.link)
            if len(selected) >= top_n:
                break

    return selected


def build_wecom_cockpit_payloads(
    brief: DailyBrief,
    tz: ZoneInfo,
    dashboard_public_url: str = "",
    top_n: int = 5,
) -> list[dict]:
    """
    Build ONE single unified WeCom executive cockpit board message combining:
      - Cockpit header + 24H telemetry (domestic/international/7 sectors)
      - Top 5 major Chinese headlines (with direct source links)
      - Prominent cache-busted link to open the full interactive cockpit dashboard
    """
    date_label = _format_local_date(brief)
    version_tag = brief.generated_at.strftime("%Y%m%d%H%M")
    live_url = ""
    if dashboard_public_url:
        sep = "&" if "?" in dashboard_public_url else "?"
        live_url = f"{dashboard_public_url}{sep}v={version_tag}"

    focus_names = " · ".join(
        c.name.split("·")[0] for c in brief.categories if c.priority
    ) or "时政 · 财经 · 科技 · 军事"
    other_names = " · ".join(
        c.name.split("·")[0] for c in brief.categories if not c.priority
    )

    lines: list[str] = [
        f"## 📰 每日要闻驾驶舱｜{date_label}",
        f'> <font color="info">24小时概览：</font>国内 **{brief.domestic_count}** 条 ｜ 国际 **{brief.international_count}** 条 ｜ 共 **{len(brief.categories)}** 大板块（{brief.total_fetched} 条去重）',
        f'> <font color="comment">重点：{focus_names}'
        + (f" ｜ 延伸：{other_names}" if other_names else "")
        + "</font>",
        "",
        "### 🔥 今日最重要大事件",
    ]

    highlights = _select_top_highlights(brief, top_n=top_n)
    if not highlights:
        lines.append("> 过去 24 小时暂无新增要闻。")
    else:
        for idx, (cat, item) in enumerate(highlights, start=1):
            reg_label = "国内" if item.region == REGION_DOMESTIC else "国际"
            cat_short = cat.name.split("·")[0]
            lines.append(
                f"**{idx}.** 【{reg_label}·{cat_short}】[{item.title}]({item.link}) "
                f'<font color="comment">{item.source}</font>'
            )

    remaining = max(0, brief.total_items - len(highlights))
    lines.append("")
    if live_url:
        lines.append(
            f"🚀 **[点击打开完整每日要闻驾驶舱（全部 {brief.total_items} 条） ↗]({live_url})**"
        )
        lines.append(
            f'<font color="comment">其余 {remaining} 条要闻与详细摘要已同步至上方驾驶舱，全中文展示</font>'
        )
    else:
        lines.append(
            f'<font color="comment">其余 {remaining} 条要闻请查看每日要闻驾驶舱</font>'
        )

    return [
        {
            "msgtype": "markdown",
            "markdown": {"content": "\n".join(lines)},
        }
    ]


def render_standalone_dashboard_html(brief: DailyBrief, tz: ZoneInfo) -> str:
    """
    Render a mobile-first executive luxury cockpit dashboard.
    Obsidian Titanium & Warm Champagne Gold (plus 1-tap Morning Ivory light mode),
    sticky frosted-glass navigation, single-row swipeable sector chips,
    thumb-friendly Domestic/International switching on mobile, dual-wing split on desktop,
    and an iOS-style bottom-sheet reader drawer.
    """
    dt = brief.generated_at
    weekday = _WEEKDAYS_ZH[dt.weekday()]
    short_date = f"{dt.month}月{dt.day}日 {weekday}"
    time_label = dt.strftime("%H:%M")

    has_priority = any(cat.priority for cat in brief.categories)
    cat_chips: list[str] = [
        '<button class="chip active" data-cat="all" type="button">全部</button>'
    ]
    if has_priority:
        cat_chips.append(
            '<button class="chip chip-priority" data-cat="priority" type="button">'
            '<span class="chip-star">★</span>重点</button>'
        )
    for cat in brief.categories:
        short_name = cat.name.split("·")[0]
        cat_chips.append(
            f'<button class="chip" data-cat="{_esc(cat.id)}" type="button">'
            f'<span class="chip-dot" style="background:{_esc(cat.accent_color)}"></span>'
            f'{_esc(short_name)}</button>'
        )

    reader_items: dict[str, dict[str, str]] = {}
    wings_html: list[str] = []
    item_seq = 0

    for region_id, _, region_label, pairs in _grouped_regions(brief):
        region_sub = "国内频道" if region_id == REGION_DOMESTIC else "国际频道"
        region_var = "var(--cn)" if region_id == REGION_DOMESTIC else "var(--intl)"

        rows: list[str] = []
        if not pairs:
            rows.append('<div class="empty-state">过去 24 小时暂无新增要闻</div>')
        else:
            for idx, (cat, item) in enumerate(pairs, start=1):
                item_seq += 1
                item_key = f"n{item_seq}"
                local_dt = _format_item_datetime(item, tz)
                local_hm = _format_item_time(item, tz)
                reader_items[item_key] = {
                    "id": item_key,
                    "title": item.title,
                    "summary": item.summary,
                    "impact": item.impact,
                    "source": item.source,
                    "time": local_dt,
                    "link": item.link,
                    "catName": cat.name,
                    "catColor": cat.accent_color,
                    "regionLabel": region_label,
                    "region": region_id,
                }
                search_blob = _esc(
                    f"{item.title} {item.summary} {item.impact} {item.source} {cat.name}".lower()
                )
                impact_html = (
                    f'<div class="impact-pill"><span class="impact-dot"></span>{_esc(item.impact)}</div>'
                    if item.impact
                    else ""
                )
                priority_mark = (
                    '<span class="focus-mark" title="重点板块">重点</span>'
                    if cat.priority
                    else ""
                )
                rows.append(
                    f'<article class="story" tabindex="0" role="button" '
                    f'data-id="{item_key}" data-cat="{_esc(cat.id)}" '
                    f'data-priority="{"1" if cat.priority else "0"}" '
                    f'data-region="{_esc(region_id)}" data-search="{search_blob}">'
                    f'<div class="story-eyebrow">'
                    f'<span class="story-cat">'
                    f'<span class="story-dot" style="background:{_esc(cat.accent_color)}"></span>'
                    f'{_esc(cat.name)}</span>'
                    f'{priority_mark}'
                    f'<span class="story-sep">·</span>'
                    f'<span class="story-source">{_esc(item.source)}</span>'
                    f'<span class="story-time">{local_hm}</span>'
                    f'</div>'
                    f'<h3 class="story-title">{_esc(item.title)}</h3>'
                    f'<p class="story-summary">{_esc(item.summary)}</p>'
                    f'{impact_html}'
                    f'</article>'
                )

        wings_html.append(
            f'<section class="wing" data-region="{_esc(region_id)}">'
            f'<div class="wing-head">'
            f'<div class="wing-title-group">'
            f'<span class="wing-indicator" style="background:{region_var}"></span>'
            f'<h2>{_esc(region_label)}</h2>'
            f'<span class="wing-sub">{region_sub}</span>'
            f'</div>'
            f'<span class="wing-badge" data-wing-count="{_esc(region_id)}">{len(pairs)}</span>'
            f'</div>'
            f'<div class="story-list">{"".join(rows)}</div>'
            f'</section>'
        )

    reader_json = json.dumps(reader_items, ensure_ascii=False).replace("</", "<\\/")
    mode_label = f"AI 主编 · {_esc(brief.model_name)}" if brief.used_llm else "全中文自动同步"
    meta_desc = _esc(
        f"每日要闻驾驶舱 {brief.date_str}：国内 {brief.domestic_count} 条、国际 {brief.international_count} 条，覆盖 {len(brief.categories)} 大板块全中文要闻。"
    )

    return f"""<!DOCTYPE html>
<html lang="zh-CN" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover" />
  <meta name="description" content="{meta_desc}" />
  <meta name="theme-color" content="#080a0f" />
  <meta http-equiv="Cache-Control" content="no-cache, no-store, must-revalidate" />
  <meta http-equiv="Pragma" content="no-cache" />
  <meta http-equiv="Expires" content="0" />
  <title>每日要闻驾驶舱 · {_esc(brief.date_str)}</title>
  <style>
    :root {{
      --bg: #080a0f;
      --bg-atmosphere: radial-gradient(120% 48% at 50% -6%, rgba(217, 164, 65, 0.11), rgba(76, 134, 184, 0.04) 46%, transparent 74%);
      --surface: #10131b;
      --surface-2: #161b26;
      --surface-hover: #1a202d;
      --glass: rgba(11, 14, 20, 0.82);
      --sheet: #121620;
      --hairline: rgba(255, 255, 255, 0.075);
      --hairline-2: rgba(255, 255, 255, 0.14);
      --specular: inset 0 1px 0 rgba(255, 255, 255, 0.06);
      --ink: #f3f4f6;
      --ink-2: #a0a7b4;
      --ink-3: #687080;
      --gold: #d9a441;
      --gold-ink: #120e06;
      --gold-soft: rgba(217, 164, 65, 0.13);
      --cn: #df6b73;
      --intl: #5ea3d0;
      --shadow-shell: 0 28px 70px rgba(0, 0, 0, 0.55);
      --shadow-sheet: 0 -16px 48px rgba(0, 0, 0, 0.65);
      --backdrop: rgba(4, 6, 10, 0.72);
    }}

    [data-theme="light"] {{
      --bg: #f4f2ec;
      --bg-atmosphere: radial-gradient(120% 45% at 50% -6%, rgba(176, 125, 36, 0.09), transparent 70%);
      --surface: #ffffff;
      --surface-2: #f6f4ee;
      --surface-hover: #f9f7f2;
      --glass: rgba(244, 242, 236, 0.86);
      --sheet: #ffffff;
      --hairline: rgba(20, 23, 30, 0.08);
      --hairline-2: rgba(20, 23, 30, 0.16);
      --specular: inset 0 1px 0 rgba(255, 255, 255, 0.9);
      --ink: #15171c;
      --ink-2: #525866;
      --ink-3: #838a98;
      --gold: #a87416;
      --gold-ink: #ffffff;
      --gold-soft: rgba(168, 116, 22, 0.11);
      --cn: #c4434d;
      --intl: #236ca1;
      --shadow-shell: 0 18px 46px rgba(20, 23, 30, 0.08);
      --shadow-sheet: 0 -12px 40px rgba(20, 23, 30, 0.16);
      --backdrop: rgba(15, 18, 25, 0.44);
    }}

    * {{
      box-sizing: border-box;
      -webkit-tap-highlight-color: transparent;
    }}

    html, body {{
      margin: 0;
      padding: 0;
      min-height: 100%;
      background-color: var(--bg);
      background-image: var(--bg-atmosphere);
      background-attachment: fixed;
      color: var(--ink);
      font-family: "PingFang SC", "Hiragino Sans GB", "HarmonyOS Sans SC", "MiSans", "Noto Sans SC", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      -webkit-font-smoothing: antialiased;
      text-rendering: optimizeLegibility;
      overflow-x: hidden;
    }}

    /* Layout Container */
    .app {{
      max-width: 1320px;
      margin: 0 auto;
      padding-bottom: calc(28px + env(safe-area-inset-bottom, 0px));
    }}

    /* Sticky Frosted-Glass Command Bar */
    .topbar {{
      position: sticky;
      top: 0;
      z-index: 40;
      background: var(--glass);
      backdrop-filter: blur(22px) saturate(165%);
      -webkit-backdrop-filter: blur(22px) saturate(165%);
      border-bottom: 1px solid var(--hairline);
      padding-top: env(safe-area-inset-top, 0px);
    }}

    .topbar-inner {{
      max-width: 1320px;
      margin: 0 auto;
      padding: 10px 16px 10px;
    }}

    .nav-row {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      min-height: 36px;
    }}

    .brand {{
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
    }}

    .brand-mark {{
      width: 3px;
      height: 18px;
      border-radius: 3px;
      background: var(--gold);
      flex-shrink: 0;
    }}

    .brand-text {{
      display: flex;
      align-items: baseline;
      gap: 8px;
      min-width: 0;
    }}

    .brand h1 {{
      margin: 0;
      font-size: 17px;
      font-weight: 700;
      letter-spacing: -0.01em;
      white-space: nowrap;
    }}

    .brand-date {{
      font-size: 12px;
      color: var(--ink-3);
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }}

    .nav-actions {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-shrink: 0;
    }}

    .icon-btn {{
      width: 34px;
      height: 34px;
      border-radius: 10px;
      border: 1px solid var(--hairline);
      background: var(--surface);
      box-shadow: var(--specular);
      color: var(--ink-2);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: color 0.15s ease, border-color 0.15s ease, transform 0.12s ease;
    }}

    .icon-btn:hover {{
      color: var(--ink);
      border-color: var(--hairline-2);
    }}

    .icon-btn:active {{
      transform: scale(0.95);
    }}

    .icon-btn.active {{
      color: var(--gold);
      border-color: rgba(217, 164, 65, 0.35);
      background: var(--gold-soft);
    }}

    .icon-btn svg {{
      width: 16px;
      height: 16px;
      stroke: currentColor;
      fill: none;
      stroke-width: 1.8;
      stroke-linecap: round;
      stroke-linejoin: round;
    }}

    /* Collapsible Search Drawer */
    .search-drawer {{
      display: grid;
      grid-template-rows: 0fr;
      transition: grid-template-rows 0.22s cubic-bezier(0.22, 1, 0.36, 1);
    }}

    .search-drawer.open {{
      grid-template-rows: 1fr;
    }}

    .search-drawer-inner {{
      overflow: hidden;
    }}

    .search-wrap {{
      position: relative;
      padding-top: 10px;
    }}

    .search-input {{
      width: 100%;
      height: 38px;
      padding: 0 36px 0 14px;
      border-radius: 10px;
      border: 1px solid var(--hairline-2);
      background: var(--surface);
      color: var(--ink);
      font-size: 14px;
      outline: none;
      transition: border-color 0.15s ease;
    }}

    .search-input::placeholder {{
      color: var(--ink-3);
    }}

    .search-input:focus {{
      border-color: var(--gold);
    }}

    .search-clear {{
      position: absolute;
      right: 6px;
      top: 15px;
      width: 28px;
      height: 28px;
      border: 0;
      background: transparent;
      color: var(--ink-3);
      font-size: 16px;
      cursor: pointer;
      display: none;
      align-items: center;
      justify-content: center;
      border-radius: 6px;
    }}

    .search-clear.visible {{
      display: inline-flex;
    }}

    /* Region Segmented Control */
    .control-bar {{
      display: flex;
      flex-direction: column;
      gap: 9px;
      margin-top: 10px;
    }}

    .segmented {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      padding: 3px;
      border-radius: 11px;
      background: var(--surface);
      border: 1px solid var(--hairline);
      box-shadow: var(--specular);
      gap: 3px;
    }}

    .seg-btn {{
      border: 0;
      background: transparent;
      color: var(--ink-2);
      font-size: 13.5px;
      font-weight: 600;
      height: 34px;
      border-radius: 8px;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      transition: background 0.18s ease, color 0.18s ease, box-shadow 0.18s ease;
    }}

    .seg-btn.desktop-only {{
      display: none;
    }}

    .seg-btn.active {{
      background: var(--surface-2);
      color: var(--ink);
      box-shadow: 0 2px 8px rgba(0, 0, 0, 0.18), var(--specular);
    }}

    [data-theme="light"] .seg-btn.active {{
      background: #ffffff;
      box-shadow: 0 2px 8px rgba(20, 23, 30, 0.08);
    }}

    .seg-dot {{
      width: 6px;
      height: 6px;
      border-radius: 50%;
    }}

    .seg-count {{
      font-size: 11.5px;
      font-weight: 600;
      color: var(--ink-3);
      font-variant-numeric: tabular-nums;
    }}

    .seg-btn.active .seg-count {{
      color: var(--gold);
    }}

    /* Single-Row Horizontal Swipeable Sector Rail */
    .chip-rail-wrap {{
      position: relative;
      margin: 0 -16px;
      -webkit-mask-image: linear-gradient(to right, transparent 0, #000 12px, #000 calc(100% - 26px), transparent 100%);
      mask-image: linear-gradient(to right, transparent 0, #000 12px, #000 calc(100% - 26px), transparent 100%);
    }}

    .chip-rail {{
      display: flex;
      flex-wrap: nowrap;
      align-items: center;
      gap: 7px;
      overflow-x: auto;
      -webkit-overflow-scrolling: touch;
      scrollbar-width: none;
      padding: 1px 16px 2px;
      scroll-snap-type: x proximity;
    }}

    .chip-rail::-webkit-scrollbar {{
      display: none;
    }}

    .chip {{
      flex: 0 0 auto;
      scroll-snap-align: start;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      height: 30px;
      padding: 0 12px;
      border-radius: 999px;
      border: 1px solid var(--hairline);
      background: transparent;
      color: var(--ink-2);
      font-size: 12.5px;
      font-weight: 500;
      cursor: pointer;
      white-space: nowrap;
      transition: all 0.15s ease;
    }}

    .chip:hover {{
      color: var(--ink);
      border-color: var(--hairline-2);
    }}

    .chip.active {{
      background: var(--gold);
      border-color: var(--gold);
      color: var(--gold-ink);
      font-weight: 600;
    }}

    .chip-dot {{
      width: 6px;
      height: 6px;
      border-radius: 50%;
      flex-shrink: 0;
    }}

    .chip.active .chip-dot {{
      background: var(--gold-ink) !important;
    }}

    .chip-star {{
      font-size: 11px;
      color: var(--gold);
    }}

    .chip.active .chip-star {{
      color: var(--gold-ink);
    }}

    /* Scrollable Telemetry Overview (Scrolls Away Cleanly on Mobile) */
    .telemetry {{
      padding: 14px 16px 6px;
    }}

    .telemetry-card {{
      background: var(--surface);
      border: 1px solid var(--hairline);
      border-radius: 14px;
      padding: 13px 15px;
      box-shadow: var(--specular);
    }}

    .kpi-row {{
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
      padding-bottom: 10px;
      border-bottom: 1px solid var(--hairline);
    }}

    .kpi {{
      display: flex;
      flex-direction: column;
      gap: 2px;
    }}

    .kpi-val {{
      font-size: 19px;
      font-weight: 700;
      line-height: 1.15;
      letter-spacing: -0.02em;
      font-variant-numeric: tabular-nums;
      color: var(--ink);
    }}

    .kpi-val.cn {{ color: var(--cn); }}
    .kpi-val.intl {{ color: var(--intl); }}

    .kpi-label {{
      font-size: 11px;
      color: var(--ink-3);
    }}

    .brief-note {{
      margin: 10px 0 0;
      font-size: 12.5px;
      line-height: 1.6;
      color: var(--ink-2);
    }}

    /* Cockpit Wings */
    .board-shell {{
      padding: 8px 16px 0;
    }}

    .wings {{
      display: grid;
      grid-template-columns: 1fr;
      gap: 14px;
    }}

    .wing {{
      background: var(--surface);
      border: 1px solid var(--hairline);
      border-radius: 16px;
      overflow: hidden;
      box-shadow: var(--specular);
      min-width: 0;
    }}

    .wing.hidden {{
      display: none;
    }}

    .wing-head {{
      display: none;
      align-items: center;
      justify-content: space-between;
      padding: 13px 16px;
      border-bottom: 1px solid var(--hairline);
      background: linear-gradient(180deg, rgba(255, 255, 255, 0.02) 0%, transparent 100%);
    }}

    .wing-title-group {{
      display: flex;
      align-items: center;
      gap: 9px;
    }}

    .wing-indicator {{
      width: 3px;
      height: 15px;
      border-radius: 3px;
    }}

    .wing-head h2 {{
      margin: 0;
      font-size: 15px;
      font-weight: 700;
      letter-spacing: 0.01em;
    }}

    .wing-sub {{
      font-size: 11.5px;
      color: var(--ink-3);
    }}

    .wing-badge {{
      font-size: 12px;
      font-weight: 600;
      font-variant-numeric: tabular-nums;
      color: var(--ink-2);
      background: var(--surface-2);
      border: 1px solid var(--hairline);
      padding: 2px 9px;
      border-radius: 999px;
    }}

    /* Editorial News Stories */
    .story-list {{
      display: flex;
      flex-direction: column;
    }}

    .story {{
      padding: 16px 16px 15px;
      border-bottom: 1px solid var(--hairline);
      cursor: pointer;
      transition: background 0.14s ease;
      outline: none;
    }}

    .story:last-child {{
      border-bottom: 0;
    }}

    .story:hover, .story:focus-visible {{
      background: var(--surface-hover);
    }}

    .story:active {{
      background: var(--surface-2);
    }}

    .story.hidden {{
      display: none;
    }}

    .story-eyebrow {{
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 12px;
      color: var(--ink-3);
      margin-bottom: 7px;
      min-width: 0;
    }}

    .story-cat {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-weight: 600;
      color: var(--ink-2);
      flex-shrink: 0;
    }}

    .story-dot {{
      width: 6px;
      height: 6px;
      border-radius: 50%;
    }}

    .focus-mark {{
      font-size: 10.5px;
      font-weight: 600;
      color: var(--gold);
      background: var(--gold-soft);
      padding: 1px 6px;
      border-radius: 4px;
      flex-shrink: 0;
    }}

    .story-sep {{
      opacity: 0.45;
      flex-shrink: 0;
    }}

    .story-source {{
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
      color: var(--ink-3);
    }}

    .story-time {{
      margin-left: auto;
      padding-left: 8px;
      font-variant-numeric: tabular-nums;
      font-size: 11.5px;
      color: var(--ink-3);
      flex-shrink: 0;
    }}

    .story-title {{
      margin: 0;
      font-size: 16px;
      font-weight: 600;
      line-height: 1.52;
      letter-spacing: 0.005em;
      color: var(--ink);
    }}

    .story-summary {{
      margin: 7px 0 0;
      font-size: 13.5px;
      line-height: 1.65;
      color: var(--ink-2);
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }}

    .impact-pill {{
      margin-top: 9px;
      display: flex;
      align-items: flex-start;
      gap: 7px;
      padding: 7px 10px;
      border-radius: 8px;
      background: var(--gold-soft);
      color: var(--gold);
      font-size: 12px;
      line-height: 1.5;
    }}

    .impact-dot {{
      width: 5px;
      height: 5px;
      border-radius: 50%;
      background: var(--gold);
      margin-top: 6px;
      flex-shrink: 0;
    }}

    .empty-state {{
      padding: 42px 20px;
      text-align: center;
      font-size: 13.5px;
      color: var(--ink-3);
    }}

    /* Footer */
    .footer {{
      margin-top: 18px;
      padding: 0 18px;
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 6px;
      font-size: 11.5px;
      color: var(--ink-3);
      font-variant-numeric: tabular-nums;
    }}

    /* Native-Feel Bottom Sheet Reader (Mobile) / Glass Modal (Desktop) */
    .sheet-backdrop {{
      position: fixed;
      inset: 0;
      z-index: 80;
      background: var(--backdrop);
      backdrop-filter: blur(8px);
      -webkit-backdrop-filter: blur(8px);
      opacity: 0;
      pointer-events: none;
      transition: opacity 0.22s ease;
      display: flex;
      align-items: flex-end;
      justify-content: center;
    }}

    .sheet-backdrop.open {{
      opacity: 1;
      pointer-events: auto;
    }}

    .sheet {{
      width: 100%;
      max-width: 600px;
      max-height: 84vh;
      overflow-y: auto;
      background: var(--sheet);
      border-top: 1px solid var(--hairline-2);
      border-radius: 22px 22px 0 0;
      box-shadow: var(--shadow-sheet);
      padding: 10px 20px calc(22px + env(safe-area-inset-bottom, 0px));
      transform: translateY(100%);
      transition: transform 0.28s cubic-bezier(0.22, 1, 0.36, 1);
    }}

    .sheet-backdrop.open .sheet {{
      transform: translateY(0);
    }}

    .sheet-handle {{
      width: 38px;
      height: 4px;
      border-radius: 99px;
      background: var(--hairline-2);
      margin: 0 auto 14px;
    }}

    .sheet-top {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 12px;
    }}

    .sheet-tags {{
      display: flex;
      align-items: center;
      gap: 7px;
      flex-wrap: wrap;
    }}

    .sheet-pill {{
      font-size: 11.5px;
      font-weight: 600;
      padding: 3px 9px;
      border-radius: 6px;
      background: var(--surface-2);
      border: 1px solid var(--hairline);
      color: var(--ink-2);
    }}

    .sheet-close {{
      width: 30px;
      height: 30px;
      border-radius: 999px;
      border: 1px solid var(--hairline);
      background: var(--surface-2);
      color: var(--ink-2);
      font-size: 18px;
      line-height: 1;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      flex-shrink: 0;
    }}

    .sheet-title {{
      margin: 0;
      font-size: 19px;
      font-weight: 700;
      line-height: 1.48;
      color: var(--ink);
    }}

    .sheet-meta {{
      margin-top: 10px;
      font-size: 12.5px;
      color: var(--ink-3);
      font-variant-numeric: tabular-nums;
    }}

    .sheet-summary {{
      margin: 16px 0 0;
      font-size: 15px;
      line-height: 1.75;
      color: var(--ink-2);
    }}

    .sheet-impact {{
      margin-top: 14px;
      padding: 11px 13px;
      border-radius: 10px;
      background: var(--gold-soft);
      color: var(--gold);
      font-size: 13.5px;
      line-height: 1.6;
      display: none;
    }}

    .sheet-impact.visible {{
      display: block;
    }}

    .sheet-actions {{
      margin-top: 22px;
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 10px;
    }}

    .btn-primary {{
      height: 46px;
      border-radius: 12px;
      background: var(--gold);
      color: var(--gold-ink);
      font-size: 14.5px;
      font-weight: 700;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      transition: opacity 0.15s ease, transform 0.12s ease;
    }}

    .btn-primary:active {{
      transform: scale(0.98);
      opacity: 0.92;
    }}

    .btn-secondary {{
      height: 46px;
      padding: 0 16px;
      border-radius: 12px;
      border: 1px solid var(--hairline-2);
      background: var(--surface-2);
      color: var(--ink);
      font-size: 13.5px;
      font-weight: 600;
      cursor: pointer;
    }}

    /* Toast */
    .toast {{
      position: fixed;
      left: 50%;
      bottom: calc(28px + env(safe-area-inset-bottom, 0px));
      transform: translate(-50%, 16px);
      background: var(--ink);
      color: var(--bg);
      padding: 9px 16px;
      border-radius: 999px;
      font-size: 12.5px;
      font-weight: 600;
      opacity: 0;
      pointer-events: none;
      z-index: 100;
      transition: opacity 0.2s ease, transform 0.2s ease;
    }}

    .toast.show {{
      opacity: 1;
      transform: translate(-50%, 0);
    }}

    /* Desktop Upgrade (>= 920px): Executive Dual-Wing Cockpit */
    @media (min-width: 920px) {{
      .topbar-inner {{
        padding: 12px 24px;
      }}
      .brand h1 {{
        font-size: 18px;
      }}
      .control-bar {{
        flex-direction: row;
        align-items: center;
        justify-content: space-between;
        gap: 16px;
      }}
      .segmented {{
        grid-template-columns: repeat(3, auto);
        flex-shrink: 0;
      }}
      .seg-btn {{
        padding: 0 14px;
      }}
      .seg-btn.desktop-only {{
        display: inline-flex;
      }}
      .chip-rail-wrap {{
        margin: 0;
        flex: 1;
        min-width: 0;
        -webkit-mask-image: none;
        mask-image: none;
      }}
      .wing-head {{
        display: flex;
      }}
      .chip-rail {{
        padding: 1px 0;
        justify-content: flex-end;
      }}
      .telemetry {{
        padding: 18px 24px 10px;
      }}
      .telemetry-card {{
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 24px;
        padding: 14px 20px;
      }}
      .kpi-row {{
        padding-bottom: 0;
        border-bottom: 0;
        gap: 24px;
        flex-shrink: 0;
      }}
      .brief-note {{
        margin: 0;
        text-align: right;
        max-width: 640px;
      }}
      .board-shell {{
        padding: 8px 24px 0;
      }}
      .wings {{
        grid-template-columns: 1fr 1fr;
        gap: 18px;
      }}
      .wings.single {{
        grid-template-columns: minmax(0, 860px);
        justify-content: center;
      }}
      .story {{
        padding: 18px 20px;
      }}
      .story-title {{
        font-size: 15.5px;
      }}
      .footer {{
        padding: 0 24px;
      }}
      .sheet-backdrop {{
        align-items: center;
        padding: 24px;
      }}
      .sheet {{
        border-radius: 20px;
        border: 1px solid var(--hairline-2);
        padding: 20px 26px 26px;
        transform: translateY(18px) scale(0.98);
      }}
      .sheet-backdrop.open .sheet {{
        transform: translateY(0) scale(1);
      }}
      .sheet-handle {{
        display: none;
      }}
    }}
  </style>
</head>
<body>
  <header class="topbar">
    <div class="topbar-inner">
      <div class="nav-row">
        <div class="brand">
          <span class="brand-mark" aria-hidden="true"></span>
          <div class="brand-text">
            <h1>每日要闻驾驶舱</h1>
            <span class="brand-date">{_esc(short_date)} · {time_label}</span>
          </div>
        </div>
        <div class="nav-actions">
          <button id="searchToggle" class="icon-btn" type="button" aria-label="搜索新闻">
            <svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>
          </button>
          <button id="themeToggle" class="icon-btn" type="button" aria-label="切换明暗主题">
            <svg id="themeIcon" viewBox="0 0 24 24"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>
          </button>
        </div>
      </div>

      <div id="searchDrawer" class="search-drawer">
        <div class="search-drawer-inner">
          <div class="search-wrap">
            <input id="searchInput" class="search-input" type="search" placeholder="搜索中文标题、关键词或媒体..." autocomplete="off" />
            <button id="searchClear" class="search-clear" type="button" aria-label="清空搜索">×</button>
          </div>
        </div>
      </div>

      <div class="control-bar">
        <div class="segmented" role="tablist" aria-label="国内国际切换">
          <button class="seg-btn desktop-only" data-region="all" type="button">双栏总览</button>
          <button class="seg-btn" data-region="domestic" type="button">
            <span class="seg-dot" style="background:var(--cn)"></span>国内消息
            <span class="seg-count" data-seg-count="domestic">{brief.domestic_count}</span>
          </button>
          <button class="seg-btn" data-region="international" type="button">
            <span class="seg-dot" style="background:var(--intl)"></span>国际消息
            <span class="seg-count" data-seg-count="international">{brief.international_count}</span>
          </button>
        </div>

        <div class="chip-rail-wrap">
          <div class="chip-rail" role="tablist" aria-label="板块筛选">
            {"".join(cat_chips)}
          </div>
        </div>
      </div>
    </div>
  </header>

  <div class="app">
    <section class="telemetry" aria-label="今日态势概览">
      <div class="telemetry-card">
        <div class="kpi-row">
          <div class="kpi">
            <span class="kpi-val">{brief.total_fetched}</span>
            <span class="kpi-label">24小时抓取池</span>
          </div>
          <div class="kpi">
            <span class="kpi-val cn">{brief.domestic_count}</span>
            <span class="kpi-label">国内精选</span>
          </div>
          <div class="kpi">
            <span class="kpi-val intl">{brief.international_count}</span>
            <span class="kpi-label">国际精选</span>
          </div>
        </div>
        <p class="brief-note">{_esc(brief.headline_summary)}</p>
      </div>
    </section>

    <main class="board-shell">
      <div id="wings" class="wings">
        {"".join(wings_html)}
      </div>
    </main>

    <footer class="footer">
      <span>模式：{mode_label} · 点击任意标题查看详情</span>
      <span>更新：{brief.generated_at.strftime("%Y-%m-%d %H:%M")} · 每日 08:00 自动刷新</span>
    </footer>
  </div>

  <!-- Bottom Sheet / Modal Reader -->
  <div id="sheetBackdrop" class="sheet-backdrop" aria-hidden="true">
    <div class="sheet" role="dialog" aria-modal="true" aria-labelledby="sheetTitle">
      <div class="sheet-handle"></div>
      <div class="sheet-top">
        <div class="sheet-tags">
          <span id="sheetRegion" class="sheet-pill"></span>
          <span id="sheetCat" class="sheet-pill"></span>
        </div>
        <button id="sheetClose" class="sheet-close" type="button" aria-label="关闭">×</button>
      </div>
      <h2 id="sheetTitle" class="sheet-title"></h2>
      <div id="sheetMeta" class="sheet-meta"></div>
      <p id="sheetSummary" class="sheet-summary"></p>
      <div id="sheetImpact" class="sheet-impact"></div>
      <div class="sheet-actions">
        <a id="sheetLink" class="btn-primary" href="#" target="_blank" rel="noopener noreferrer">阅读完整原文 ↗</a>
        <button id="sheetCopy" class="btn-secondary" type="button">复制链接</button>
      </div>
    </div>
  </div>

  <div id="toast" class="toast" role="status" aria-live="polite"></div>

  <script id="cockpit-data" type="application/json">{reader_json}</script>
  <script>
    (function () {{
      const DATA = JSON.parse(document.getElementById('cockpit-data').textContent || '{{}}');
      const isDesktop = () => window.innerWidth >= 920;
      const state = {{
        region: isDesktop() ? 'all' : 'domestic',
        cat: 'all',
        q: '',
        activeLink: ''
      }};

      const rootEl = document.documentElement;
      const wingsEl = document.getElementById('wings');
      const wingSections = Array.from(document.querySelectorAll('.wing'));
      const stories = Array.from(document.querySelectorAll('.story'));
      const segButtons = Array.from(document.querySelectorAll('.seg-btn'));
      const chipButtons = Array.from(document.querySelectorAll('.chip'));
      const searchToggle = document.getElementById('searchToggle');
      const searchDrawer = document.getElementById('searchDrawer');
      const searchInput = document.getElementById('searchInput');
      const searchClear = document.getElementById('searchClear');
      const themeToggle = document.getElementById('themeToggle');
      const themeIcon = document.getElementById('themeIcon');
      const backdrop = document.getElementById('sheetBackdrop');
      const toastEl = document.getElementById('toast');

      function showToast(msg) {{
        toastEl.textContent = msg;
        toastEl.classList.add('show');
        clearTimeout(showToast._t);
        showToast._t = setTimeout(() => toastEl.classList.remove('show'), 1800);
      }}

      function setTheme(theme) {{
        rootEl.setAttribute('data-theme', theme);
        const metaTheme = document.querySelector('meta[name="theme-color"]');
        if (metaTheme) metaTheme.setAttribute('content', theme === 'light' ? '#f4f2ec' : '#080a0f');
        themeIcon.innerHTML = theme === 'light'
          ? '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>'
          : '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>';
        try {{ localStorage.setItem('cockpit-theme', theme); }} catch (_) {{}}
      }}

      try {{
        const savedTheme = localStorage.getItem('cockpit-theme');
        if (savedTheme === 'light' || savedTheme === 'dark') setTheme(savedTheme);
      }} catch (_) {{}}

      themeToggle.addEventListener('click', () => {{
        const next = rootEl.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
        setTheme(next);
      }});

      function syncRegionButtons() {{
        segButtons.forEach(btn => {{
          btn.classList.toggle('active', btn.dataset.region === state.region);
        }});
      }}

      function applyFilters() {{
        if (!isDesktop() && state.region === 'all') {{
          state.region = 'domestic';
        }}
        syncRegionButtons();
        wingsEl.classList.toggle('single', state.region !== 'all');
        wingSections.forEach(sec => {{
          const hide = state.region !== 'all' && sec.dataset.region !== state.region;
          sec.classList.toggle('hidden', hide);
        }});

        const counts = {{ domestic: 0, international: 0 }};
        stories.forEach(el => {{
          const matchCat =
            state.cat === 'all' ||
            (state.cat === 'priority' ? el.dataset.priority === '1' : el.dataset.cat === state.cat);
          const matchQ = !state.q || (el.dataset.search || '').includes(state.q);
          const visible = matchCat && matchQ;
          el.classList.toggle('hidden', !visible);
          if (visible && counts[el.dataset.region] !== undefined) {{
            counts[el.dataset.region] += 1;
          }}
        }});

        ['domestic', 'international'].forEach(reg => {{
          const wingEl = document.querySelector(`[data-wing-count="${{reg}}"]`);
          const segEl = document.querySelector(`[data-seg-count="${{reg}}"]`);
          if (wingEl) wingEl.textContent = counts[reg];
          if (segEl) segEl.textContent = counts[reg];
          const list = document.querySelector(`.wing[data-region="${{reg}}"] .story-list`);
          if (!list) return;
          let empty = list.querySelector('.empty-filter');
          if (counts[reg] === 0) {{
            if (!empty) {{
              empty = document.createElement('div');
              empty.className = 'empty-state empty-filter';
              empty.textContent = '当前筛选条件下暂无要闻';
              list.appendChild(empty);
            }}
          }} else if (empty) {{
            empty.remove();
          }}
        }});
      }}

      segButtons.forEach(btn => {{
        btn.addEventListener('click', () => {{
          state.region = btn.dataset.region;
          applyFilters();
          if (!isDesktop()) window.scrollTo({{ top: 0, behavior: 'smooth' }});
        }});
      }});

      chipButtons.forEach(btn => {{
        btn.addEventListener('click', () => {{
          chipButtons.forEach(c => c.classList.remove('active'));
          btn.classList.add('active');
          state.cat = btn.dataset.cat;
          applyFilters();
        }});
      }});

      searchToggle.addEventListener('click', () => {{
        const open = searchDrawer.classList.toggle('open');
        searchToggle.classList.toggle('active', open);
        if (open) {{
          setTimeout(() => searchInput.focus(), 160);
        }} else if (state.q) {{
          searchInput.value = '';
          state.q = '';
          searchClear.classList.remove('visible');
          applyFilters();
        }}
      }});

      searchInput.addEventListener('input', e => {{
        state.q = e.target.value.trim().toLowerCase();
        searchClear.classList.toggle('visible', state.q.length > 0);
        applyFilters();
      }});

      searchClear.addEventListener('click', () => {{
        searchInput.value = '';
        state.q = '';
        searchClear.classList.remove('visible');
        applyFilters();
        searchInput.focus();
      }});

      function openReader(id) {{
        const item = DATA[id];
        if (!item) return;
        state.activeLink = item.link;
        document.getElementById('sheetRegion').textContent = item.regionLabel;
        const catEl = document.getElementById('sheetCat');
        catEl.textContent = item.catName;
        catEl.style.color = item.catColor;
        document.getElementById('sheetTitle').textContent = item.title;
        document.getElementById('sheetMeta').textContent = `${{item.source}} · ${{item.time}}`;
        document.getElementById('sheetSummary').textContent = item.summary || '点击下方按钮阅读完整报道。';
        const impactEl = document.getElementById('sheetImpact');
        if (item.impact) {{
          impactEl.textContent = `看点：${{item.impact}}`;
          impactEl.classList.add('visible');
        }} else {{
          impactEl.classList.remove('visible');
        }}
        document.getElementById('sheetLink').href = item.link;
        backdrop.classList.add('open');
        backdrop.setAttribute('aria-hidden', 'false');
        document.body.style.overflow = 'hidden';
      }}

      function closeReader() {{
        backdrop.classList.remove('open');
        backdrop.setAttribute('aria-hidden', 'true');
        document.body.style.overflow = '';
      }}

      stories.forEach(el => {{
        el.addEventListener('click', () => openReader(el.dataset.id));
        el.addEventListener('keydown', e => {{
          if (e.key === 'Enter' || e.key === ' ') {{
            e.preventDefault();
            openReader(el.dataset.id);
          }}
        }});
      }});

      document.getElementById('sheetClose').addEventListener('click', closeReader);
      backdrop.addEventListener('click', e => {{
        if (e.target === backdrop) closeReader();
      }});

      document.getElementById('sheetCopy').addEventListener('click', async () => {{
        if (!state.activeLink) return;
        try {{
          await navigator.clipboard.writeText(state.activeLink);
          showToast('链接已复制');
        }} catch (_) {{
          showToast('请长按「阅读完整原文」复制链接');
        }}
      }});

      document.addEventListener('keydown', e => {{
        if (e.key === 'Escape') closeReader();
        if (e.key === '/' && document.activeElement !== searchInput) {{
          e.preventDefault();
          searchDrawer.classList.add('open');
          searchToggle.classList.add('active');
          searchInput.focus();
        }}
      }});

      window.addEventListener('resize', () => {{
        if (isDesktop() && state.region !== 'all') return;
        if (!isDesktop() && state.region === 'all') {{
          state.region = 'domestic';
          applyFilters();
        }}
      }});

      applyFilters();
    }})();
  </script>
</body>
</html>
"""

