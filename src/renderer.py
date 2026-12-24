from __future__ import annotations

import html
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
    Build the minimalist 2-card WeCom push:
      1) Cockpit entry card (native template_card clickable straight to dashboard URL)
      2) Top major events card (compact Markdown with only the top 5 headlines)
    """
    payloads: list[dict] = []
    date_label = _format_local_date(brief)

    focus_names = " · ".join(
        c.name.split("·")[0] for c in brief.categories if c.priority
    ) or "时政 · 财经 · 科技 · 军事"
    other_names = " · ".join(
        c.name.split("·")[0] for c in brief.categories if not c.priority
    )

    if dashboard_public_url:
        horizontal_items = [
            {"keyname": "重点板块", "value": focus_names},
            {"keyname": "24H抓取池", "value": f"{brief.total_fetched} 条去重精选"},
        ]
        if other_names:
            horizontal_items.insert(1, {"keyname": "延伸板块", "value": other_names})

        payloads.append(
            {
                "msgtype": "template_card",
                "template_card": {
                    "card_type": "text_notice",
                    "source": {
                        "desc": f"每日要闻驾驶舱 · {date_label}",
                        "desc_color": 1,
                    },
                    "main_title": {
                        "title": "每日要闻驾驶舱已更新",
                        "desc": "过去 24 小时国内外全中文要闻，点击打开完整看板",
                    },
                    "emphasis_content": {
                        "title": f"{brief.total_items} 条",
                        "desc": f"国内 {brief.domestic_count} 条 · 国际 {brief.international_count} 条 · {len(brief.categories)} 大板块",
                    },
                    "horizontal_content_list": horizontal_items[:6],
                    "jump_list": [
                        {
                            "type": 1,
                            "url": dashboard_public_url,
                            "title": "打开完整每日要闻驾驶舱",
                        }
                    ],
                    "card_action": {
                        "type": 1,
                        "url": dashboard_public_url,
                    },
                },
            }
        )
    else:
        payloads.append(
            {
                "msgtype": "markdown",
                "markdown": {
                    "content": (
                        f"## 每日要闻驾驶舱｜{brief.date_str}\n"
                        f'<font color="info">国内 {brief.domestic_count} 条 · 国际 {brief.international_count} 条 · {len(brief.categories)} 大板块</font>'
                    )
                },
            }
        )

    highlights = _select_top_highlights(brief, top_n=top_n)
    lines: list[str] = [f"### 🔥 今日最重要大事件｜{brief.date_str}", ""]
    if not highlights:
        lines.append("> 过去 24 小时暂无新增要闻。")
    else:
        for idx, (cat, item) in enumerate(highlights, start=1):
            reg_label = "国内" if item.region == REGION_DOMESTIC else "国际"
            cat_short = cat.name.split("·")[0]
            lines.append(
                f"**{idx}.** 【{reg_label}·{cat_short}】[{item.title}]({item.link}) "
                f'<font color="comment">({item.source})</font>'
            )

    remaining = max(0, brief.total_items - len(highlights))
    lines.append("")
    if dashboard_public_url:
        lines.append(
            f'> <font color="comment">其余 {remaining} 条及详细摘要请</font>'
            f"[打开每日要闻驾驶舱 ↗]({dashboard_public_url})"
        )
    else:
        lines.append(
            f'> <font color="comment">其余 {remaining} 条要闻请查看每日要闻驾驶舱</font>'
        )

    payloads.append(
        {
            "msgtype": "markdown",
            "markdown": {"content": "\n".join(lines)},
        }
    )
    return payloads


def render_standalone_dashboard_html(brief: DailyBrief, tz: ZoneInfo) -> str:
    """
    Render an integrated, minimalist cockpit dashboard HTML page.
    Unified dark obsidian command-center shell, split cleanly into Domestic (国内消息)
    and International (国际消息), with all titles displayed in Simplified Chinese.
    """
    date_label = _format_local_date(brief)
    time_label = brief.generated_at.strftime("%H:%M")

    has_priority = any(cat.priority for cat in brief.categories)
    cat_pills: list[str] = [
        '<button class="cat-btn active" data-cat="all">全部板块</button>'
    ]
    if has_priority:
        cat_pills.append(
            '<button class="cat-btn" data-cat="priority">★ 重点板块</button>'
        )
    for cat in brief.categories:
        cat_pills.append(
            f'<button class="cat-btn" data-cat="{_esc(cat.id)}">'
            f'<span class="dot" style="background:{_esc(cat.accent_color)}"></span>'
            f'{_esc(cat.name)} <span class="num">{len(cat.items)}</span></button>'
        )

    wings_html: list[str] = []
    for region_id, flag, region_label, pairs in _grouped_regions(brief):
        region_tag = "CN · DOMESTIC" if region_id == REGION_DOMESTIC else "GLOBAL · INTL"
        region_color = "#f43f5e" if region_id == REGION_DOMESTIC else "#38bdf8"

        rows: list[str] = []
        if not pairs:
            rows.append('<div class="empty-row">过去 24 小时暂无新增要闻</div>')
        else:
            for idx, (cat, item) in enumerate(pairs, start=1):
                search_blob = _esc(
                    f"{item.title} {item.summary} {item.impact} {item.source} {cat.name}".lower()
                )
                impact_html = (
                    f'<div class="impact-line"><span>▸</span>{_esc(item.impact)}</div>'
                    if item.impact
                    else ""
                )
                rows.append(
                    f'<article class="feed-row" data-cat="{_esc(cat.id)}" '
                    f'data-priority="{"1" if cat.priority else "0"}" '
                    f'data-region="{_esc(region_id)}" data-search="{search_blob}">'
                    f'<div class="row-index">{idx:02d}</div>'
                    f'<div class="row-main">'
                    f'<div class="row-meta">'
                    f'<span class="cat-chip" style="color:{_esc(cat.accent_color)};'
                    f'border-color:{_esc(cat.accent_color)}33;background:{_esc(cat.accent_color)}12">'
                    f'{_esc(cat.name)}</span>'
                    f'<span class="source">{_esc(item.source)}</span>'
                    f'<span class="time">{_format_item_time(item, tz)}</span>'
                    f'</div>'
                    f'<h3 class="row-title">'
                    f'<a href="{_esc(item.link)}" target="_blank" rel="noopener noreferrer">'
                    f'{_esc(item.title)}</a></h3>'
                    f'<p class="row-summary">{_esc(item.summary)}</p>'
                    f'{impact_html}'
                    f'</div>'
                    f'<a class="row-arrow" href="{_esc(item.link)}" target="_blank" '
                    f'rel="noopener noreferrer" aria-label="打开原文">↗</a>'
                    f'</article>'
                )

        wings_html.append(
            f'<section class="wing" data-region="{_esc(region_id)}">'
            f'<div class="wing-head">'
            f'<div class="wing-title-wrap">'
            f'<span class="wing-bar" style="background:{region_color}"></span>'
            f'<h2>{flag} {region_label}</h2>'
            f'<span class="wing-code">{region_tag}</span>'
            f'</div>'
            f'<span class="wing-count" data-wing-count="{_esc(region_id)}">{len(pairs)}</span>'
            f'</div>'
            f'<div class="feed-list">{"".join(rows)}</div>'
            f'</section>'
        )

    mode_label = f"AI 编译 · {_esc(brief.model_name)}" if brief.used_llm else "自动汉化 · 免 Key 模式"

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>每日要闻驾驶舱 · {_esc(brief.date_str)}</title>
  <style>
    :root {{
      --bg: #070b12;
      --shell: #0c121e;
      --panel: #101827;
      --hover: #152033;
      --line: rgba(148, 163, 184, 0.14);
      --line-strong: rgba(148, 163, 184, 0.24);
      --ink: #f1f5f9;
      --ink-soft: #94a3b8;
      --ink-dim: #64748b;
      --accent: #38bdf8;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--ink);
      font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Noto Sans SC", "Inter", sans-serif;
      -webkit-font-smoothing: antialiased;
    }}
    .page {{
      max-width: 1380px;
      margin: 0 auto;
      padding: 16px;
    }}
    .cockpit {{
      background: var(--shell);
      border: 1px solid var(--line);
      border-radius: 14px;
      overflow: hidden;
      box-shadow: 0 24px 60px rgba(0, 0, 0, 0.45);
    }}
    /* Top HUD Telemetry Bar */
    .hud {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px 20px;
      padding: 14px 20px;
      background: linear-gradient(180deg, #0f172a 0%, #0c121e 100%);
      border-bottom: 1px solid var(--line);
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }}
    .pulse {{
      width: 9px;
      height: 9px;
      border-radius: 50%;
      background: #22c55e;
      box-shadow: 0 0 0 4px rgba(34, 197, 94, 0.18);
      flex-shrink: 0;
    }}
    .brand h1 {{
      margin: 0;
      font-size: 17px;
      font-weight: 700;
      letter-spacing: 0.3px;
      white-space: nowrap;
    }}
    .brand-sub {{
      font-size: 12px;
      color: var(--ink-dim);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      white-space: nowrap;
    }}
    .metrics {{
      display: flex;
      align-items: center;
      gap: 18px;
      flex-wrap: wrap;
    }}
    .metric {{
      display: flex;
      align-items: baseline;
      gap: 6px;
    }}
    .metric-label {{
      font-size: 11.5px;
      color: var(--ink-dim);
    }}
    .metric-val {{
      font-size: 15px;
      font-weight: 700;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-variant-numeric: tabular-nums;
      color: var(--ink);
    }}
    .metric-val.cn {{ color: #fb7185; }}
    .metric-val.intl {{ color: #38bdf8; }}
    .metric-divider {{
      width: 1px;
      height: 16px;
      background: var(--line);
    }}

    /* Brief Strip */
    .brief-strip {{
      display: flex;
      align-items: center;
      gap: 10px;
      padding: 10px 20px;
      background: rgba(56, 189, 248, 0.04);
      border-bottom: 1px solid var(--line);
      font-size: 13px;
      color: #cbd5e1;
      line-height: 1.5;
    }}
    .brief-tag {{
      flex-shrink: 0;
      font-size: 11px;
      font-weight: 700;
      letter-spacing: 0.5px;
      color: var(--accent);
      border: 1px solid rgba(56, 189, 248, 0.3);
      background: rgba(56, 189, 248, 0.1);
      padding: 2px 7px;
      border-radius: 4px;
    }}

    /* Integrated Control Rail */
    .controls {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px 14px;
      padding: 10px 20px;
      background: var(--panel);
      border-bottom: 1px solid var(--line);
    }}
    .control-group {{
      display: flex;
      align-items: center;
      gap: 6px;
      flex-wrap: wrap;
    }}
    .seg {{
      display: inline-flex;
      background: var(--bg);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 2px;
    }}
    .seg-btn {{
      border: 0;
      background: transparent;
      color: var(--ink-soft);
      font-size: 12.5px;
      font-weight: 600;
      padding: 5px 11px;
      border-radius: 6px;
      cursor: pointer;
      transition: all 0.15s ease;
    }}
    .seg-btn:hover {{ color: var(--ink); }}
    .seg-btn.active {{
      background: #1e293b;
      color: #fff;
    }}
    .cat-btn {{
      display: inline-flex;
      align-items: center;
      gap: 6px;
      border: 1px solid var(--line);
      background: transparent;
      color: var(--ink-soft);
      font-size: 12.5px;
      font-weight: 500;
      padding: 5px 11px;
      border-radius: 7px;
      cursor: pointer;
      transition: all 0.15s ease;
    }}
    .cat-btn:hover {{ border-color: var(--line-strong); color: var(--ink); }}
    .cat-btn.active {{
      background: rgba(241, 245, 249, 0.1);
      border-color: rgba(241, 245, 249, 0.3);
      color: #fff;
    }}
    .cat-btn .dot {{
      width: 6px;
      height: 6px;
      border-radius: 50%;
    }}
    .cat-btn .num {{
      font-size: 11px;
      color: var(--ink-dim);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }}
    .search-box {{
      background: var(--bg);
      border: 1px solid var(--line);
      color: var(--ink);
      border-radius: 8px;
      padding: 6px 12px;
      font-size: 12.5px;
      min-width: 210px;
      outline: none;
    }}
    .search-box::placeholder {{ color: var(--ink-dim); }}
    .search-box:focus {{ border-color: var(--accent); }}

    /* Unified Two-Wing Split Pane */
    .wings {{
      display: grid;
      grid-template-columns: 1fr 1fr;
    }}
    .wings.single {{
      grid-template-columns: 1fr;
    }}
    .wing {{
      min-width: 0;
    }}
    .wing + .wing {{
      border-left: 1px solid var(--line);
    }}
    .wing.hidden {{
      display: none;
    }}
    .wings.single .wing + .wing {{
      border-left: 0;
    }}
    .wing-head {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 12px 20px;
      background: rgba(15, 23, 42, 0.55);
      border-bottom: 1px solid var(--line);
    }}
    .wing-title-wrap {{
      display: flex;
      align-items: center;
      gap: 9px;
    }}
    .wing-bar {{
      width: 3px;
      height: 15px;
      border-radius: 2px;
    }}
    .wing-head h2 {{
      margin: 0;
      font-size: 14.5px;
      font-weight: 700;
      letter-spacing: 0.3px;
    }}
    .wing-code {{
      font-size: 10.5px;
      color: var(--ink-dim);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      letter-spacing: 0.6px;
    }}
    .wing-count {{
      font-size: 12px;
      font-weight: 700;
      color: var(--ink-soft);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      background: rgba(148, 163, 184, 0.1);
      padding: 2px 8px;
      border-radius: 999px;
    }}

    /* Sleek Cockpit Ticker Rows */
    .feed-list {{
      display: flex;
      flex-direction: column;
    }}
    .feed-row {{
      display: grid;
      grid-template-columns: 26px minmax(0, 1fr) 22px;
      gap: 10px;
      align-items: start;
      padding: 13px 20px;
      border-bottom: 1px solid var(--line);
      transition: background 0.12s ease;
    }}
    .feed-row:last-child {{ border-bottom: 0; }}
    .feed-row:hover {{ background: var(--hover); }}
    .feed-row.hidden {{ display: none; }}
    .row-index {{
      font-size: 12px;
      font-weight: 700;
      color: var(--ink-dim);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      padding-top: 2px;
    }}
    .row-main {{ min-width: 0; }}
    .row-meta {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 5px;
      font-size: 11.5px;
    }}
    .cat-chip {{
      font-size: 11px;
      font-weight: 600;
      padding: 1px 6px;
      border-radius: 4px;
      border: 1px solid transparent;
      line-height: 1.4;
    }}
    .source {{ color: var(--ink-soft); }}
    .time {{
      color: var(--ink-dim);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }}
    .row-title {{
      margin: 0;
      font-size: 14.5px;
      font-weight: 600;
      line-height: 1.45;
    }}
    .row-title a {{
      color: var(--ink);
      text-decoration: none;
    }}
    .row-title a:hover {{
      color: var(--accent);
    }}
    .row-summary {{
      margin: 5px 0 0;
      font-size: 12.5px;
      color: var(--ink-soft);
      line-height: 1.55;
      display: -webkit-box;
      -webkit-line-clamp: 2;
      -webkit-box-orient: vertical;
      overflow: hidden;
    }}
    .feed-row.expanded .row-summary {{
      -webkit-line-clamp: unset;
    }}
    .impact-line {{
      margin-top: 6px;
      font-size: 12px;
      color: #fbbf24;
      line-height: 1.45;
    }}
    .impact-line span {{ margin-right: 5px; }}
    .row-arrow {{
      color: var(--ink-dim);
      text-decoration: none;
      font-size: 13px;
      padding-top: 2px;
      text-align: right;
      transition: color 0.12s ease;
    }}
    .feed-row:hover .row-arrow {{ color: var(--accent); }}
    .empty-row {{
      padding: 28px 20px;
      text-align: center;
      color: var(--ink-dim);
      font-size: 13px;
    }}

    /* Footer Status Strip */
    .statusbar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      gap: 8px;
      padding: 9px 20px;
      background: #090d14;
      border-top: 1px solid var(--line);
      font-size: 11.5px;
      color: var(--ink-dim);
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }}

    @media (max-width: 920px) {{
      .page {{ padding: 0; }}
      .cockpit {{ border-radius: 0; border-left: 0; border-right: 0; }}
      .wings {{ grid-template-columns: 1fr; }}
      .wing + .wing {{ border-left: 0; border-top: 1px solid var(--line); }}
      .search-box {{ width: 100%; min-width: 0; }}
      .hud, .controls, .brief-strip, .wing-head, .feed-row, .statusbar {{ padding-left: 14px; padding-right: 14px; }}
    }}
  </style>
</head>
<body>
  <div class="page">
    <div class="cockpit">
      <header class="hud">
        <div class="brand">
          <span class="pulse" aria-hidden="true"></span>
          <h1>每日要闻驾驶舱</h1>
          <span class="brand-sub">{_esc(date_label)} · {time_label} · 24H</span>
        </div>
        <div class="metrics">
          <div class="metric"><span class="metric-label">总要闻</span><span class="metric-val">{brief.total_items}</span></div>
          <span class="metric-divider"></span>
          <div class="metric"><span class="metric-label">国内</span><span class="metric-val cn">{brief.domestic_count}</span></div>
          <span class="metric-divider"></span>
          <div class="metric"><span class="metric-label">国际</span><span class="metric-val intl">{brief.international_count}</span></div>
          <span class="metric-divider"></span>
          <div class="metric"><span class="metric-label">24H 抓取池</span><span class="metric-val">{brief.total_fetched}</span></div>
        </div>
      </header>

      <div class="brief-strip">
        <span class="brief-tag">态势导读</span>
        <span>{_esc(brief.headline_summary)}</span>
      </div>

      <div class="controls">
        <div class="control-group">
          <div class="seg" role="tablist" aria-label="区域视图">
            <button class="seg-btn active" data-region="all">双栏总览</button>
            <button class="seg-btn" data-region="domestic">🇨🇳 国内</button>
            <button class="seg-btn" data-region="international">🌐 国际</button>
          </div>
          {"".join(cat_pills)}
        </div>
        <input id="searchInput" class="search-box" type="search" placeholder="筛选关键词 / 媒体..." />
      </div>

      <main id="wings" class="wings">
        {"".join(wings_html)}
      </main>

      <footer class="statusbar">
        <span>MODE: {mode_label}</span>
        <span>SYNC: {brief.generated_at.strftime("%Y-%m-%d %H:%M:%S")} · 每日 08:00 微信自动推送</span>
      </footer>
    </div>
  </div>

  <script>
    const state = {{ region: 'all', cat: 'all', q: '' }};
    const wingsEl = document.getElementById('wings');
    const wingSections = document.querySelectorAll('.wing');
    const rows = document.querySelectorAll('.feed-row');

    function applyFilters() {{
      wingsEl.classList.toggle('single', state.region !== 'all');
      wingSections.forEach(sec => {{
        const reg = sec.dataset.region;
        const hideWing = state.region !== 'all' && reg !== state.region;
        sec.classList.toggle('hidden', hideWing);
      }});

      const counts = {{ domestic: 0, international: 0 }};
      rows.forEach(row => {{
        const matchCat =
          state.cat === 'all' ||
          (state.cat === 'priority' ? row.dataset.priority === '1' : row.dataset.cat === state.cat);
        const matchQ = !state.q || (row.dataset.search || '').includes(state.q);
        const visible = matchCat && matchQ;
        row.classList.toggle('hidden', !visible);
        if (visible && counts[row.dataset.region] !== undefined) {{
          counts[row.dataset.region] += 1;
        }}
      }});

      document.querySelectorAll('[data-wing-count]').forEach(el => {{
        const key = el.dataset.wingCount;
        el.textContent = counts[key] ?? 0;
      }});
    }}

    document.querySelectorAll('.seg-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        document.querySelectorAll('.seg-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.region = btn.dataset.region;
        applyFilters();
      }});
    }});

    document.querySelectorAll('.cat-btn').forEach(btn => {{
      btn.addEventListener('click', () => {{
        document.querySelectorAll('.cat-btn').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        state.cat = btn.dataset.cat;
        applyFilters();
      }});
    }});

    document.getElementById('searchInput').addEventListener('input', e => {{
      state.q = e.target.value.trim().toLowerCase();
      applyFilters();
    }});

    rows.forEach(row => {{
      row.addEventListener('click', e => {{
        if (e.target.tagName === 'A') return;
        row.classList.toggle('expanded');
      }});
    }});
  </script>
</body>
</html>
"""
