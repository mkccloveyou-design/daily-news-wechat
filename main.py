#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.config import AppConfig, load_config
from src.fetcher import fetch_all_categories
from src.models import (
    REGION_DOMESTIC,
    REGION_INTERNATIONAL,
    CategoryDigest,
    DailyBrief,
    NewsItem,
)
from src.notifier import dispatch_wechat_notifications
from src.renderer import (
    render_serverchan_markdown,
    render_standalone_dashboard_html,
    render_wechat_html,
    render_wecom_markdown_chunks,
)
from src.summarizer import summarize_brief

PROJECT_ROOT = Path(__file__).resolve().parent


def _build_mock_digests(config: AppConfig, now_utc: datetime) -> list[CategoryDigest]:
    # Tuple: (title, summary, impact, source, region, hours_ago)
    samples: dict[str, list[tuple[str, str, str, str, str, int]]] = {
        "world": [
            (
                "外资持续加码长三角研发中心，高端制造投资占比创年内新高",
                "多地发布外商投资研发便利化细则，跨国企业在新能源与精密制造领域加速本土化布局。",
                "先进制造产业链集聚效应进一步强化。",
                "中新网",
                REGION_DOMESTIC,
                2,
            ),
            (
                "多部门部署冬季保供稳价与跨境物流畅通保障措施",
                "围绕能源调度、重要民生商品储备及重点港口作业效率推出协同机制，确保岁末供应平稳。",
                "物流与能源价格波动风险可控。",
                "界面新闻",
                REGION_DOMESTIC,
                5,
            ),
            (
                "美中同意将贸易休战期延长半年至明年七月，暂缓新一轮关税升级",
                "双方工作层就经贸磋商机制保持沟通，市场对短期供应链扰动的担忧明显降温。",
                "出口链条获得关键缓冲窗口，但芯片管制议题仍存博弈。",
                "BBC 中文",
                REGION_INTERNATIONAL,
                3,
            ),
            (
                "欧洲电网运营商启动跨国高压直流互联扩容，总投资超百亿欧元",
                "项目将打通北海海上风电与中欧工业负荷中心之间的输电通道，以应对冬季峰值负荷。",
                "特高压与储能配套设备海外需求延续景气。",
                "The Guardian",
                REGION_INTERNATIONAL,
                8,
            ),
        ],
        "tech": [
            (
                "国产办公软件全面接入新一代推理模型，自动化数据分析效率大幅提升",
                "新版本支持多表联动建模与一键生成经营简报，企业级私有化部署同步开放。",
                "AI 办公助手正从文本润色转向结构化业务决策。",
                "量子位",
                REGION_DOMESTIC,
                1,
            ),
            (
                "国内消费电子厂商发布新一代端侧 AI 芯片，推理能效比提升近四成",
                "针对本地语音、视觉与多模态检索做专用加速，预计明年上半年搭载于旗舰终端。",
                "端侧离线 AI 体验门槛进一步降低。",
                "36氪",
                REGION_DOMESTIC,
                4,
            ),
            (
                "特斯拉向私人客户交付首辆无方向盘自动驾驶出租车 Cybercab",
                "该车型采用双座全自动驾驶设计，标志着车企无人驾驶商业化进入个人交付新节点。",
                "L4 级自动驾驶法规与保险体系将面临加速落地考验。",
                "TechCrunch",
                REGION_INTERNATIONAL,
                6,
            ),
            (
                "OpenAI 首席执行官呼吁设立联邦级 AI 安全评估机构",
                "称前沿模型在多项专业评测中已超越人类基准，建议在模型发布前建立统一安全审查标准。",
                "全球 AI 监管框架正由行业自律转向制度化审查。",
                "MIT科技评论",
                REGION_INTERNATIONAL,
                9,
            ),
        ],
        "medical": [
            (
                "国家卫健委提示加强冬季呼吸道多病原监测，推进基层快速联检普及",
                "医疗机构针对高风险老年群体优化早筛与抗病毒干预流程，降低重症转化率。",
                "基层呼吸道联检与家庭健康监测需求持续升温。",
                "人民网健康",
                REGION_DOMESTIC,
                3,
            ),
            (
                "多地三甲医院推广眼科眼底 AI 早筛，提升老年慢性眼病检出效率",
                "结合社区初筛与专科转诊网络，帮助糖尿病及高血压人群更早发现隐匿性视网膜病变。",
                "医学影像 AI 在慢病筛查中体现显著临床降本价值。",
                "中新网健康",
                REGION_DOMESTIC,
                7,
            ),
            (
                "新型双靶点口服代谢新药三期临床达标，48 周平均减重近 15%",
                "多中心试验显示口服小分子制剂耐受性与注射方案接近，有望简化长期慢病给药方式。",
                "口服给药将显著提升患者依从性并重塑代谢药市场。",
                "STAT News",
                REGION_INTERNATIONAL,
                4,
            ),
            (
                "自然医学：多中心前瞻性研究证实病理 AI 将早期微小病灶检出率提高 19%",
                "研究纳入逾四万例临床样本，系统显著降低了基层医院人工初筛的漏诊率。",
                "临床级数字病理系统审批与商业化进程提速。",
                "Nature Medicine",
                REGION_INTERNATIONAL,
                10,
            ),
        ],
    }

    digests: list[CategoryDigest] = []
    for cat in config.categories:
        cat_samples = samples.get(cat.id, [])
        items: list[NewsItem] = []
        for idx, (title, summary, impact, source, region, hours_ago) in enumerate(
            cat_samples, start=1
        ):
            items.append(
                NewsItem(
                    title=title,
                    link=f"https://example.com/news/{cat.id}/{idx}",
                    summary=summary,
                    source=source,
                    category_id=cat.id,
                    published_at=now_utc - timedelta(hours=hours_ago),
                    region=region,
                    lang="zh",
                    weight=1.2,
                    impact=impact,
                    tag=cat.name,
                )
            )
        digests.append(
            CategoryDigest(
                id=cat.id,
                name=cat.name,
                emoji=cat.emoji,
                accent_color=cat.accent_color,
                description=cat.description,
                items=items,
                total_fetched=len(items) * 12,
            )
        )
    return digests


def save_outputs(brief: DailyBrief, config: AppConfig, root: Path) -> dict[str, Path]:
    out_dir = root / "output"
    data_dir = root / "data"
    out_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    json_path = data_dir / f"{brief.date_str}.json"
    json_path.write_text(
        json.dumps(brief.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
    )

    dashboard_html = render_standalone_dashboard_html(brief, config.tz)
    latest_dashboard = out_dir / "latest.html"
    dated_dashboard = out_dir / f"{brief.date_str}.html"
    latest_dashboard.write_text(dashboard_html, encoding="utf-8")
    dated_dashboard.write_text(dashboard_html, encoding="utf-8")

    wechat_html = render_wechat_html(brief, config.tz, config.dashboard_public_url)
    wechat_html_path = out_dir / "latest_wechat_card.html"
    wechat_html_path.write_text(wechat_html, encoding="utf-8")

    wecom_chunks = render_wecom_markdown_chunks(
        brief, config.tz, config.dashboard_public_url
    )
    wechat_md_path = out_dir / "latest_wecom.md"
    wechat_md_path.write_text(
        "\n\n<!-- NEXT_WECOM_MESSAGE -->\n\n".join(wecom_chunks), encoding="utf-8"
    )

    serverchan_md = render_serverchan_markdown(
        brief, config.tz, config.dashboard_public_url
    )
    serverchan_md_path = out_dir / "latest_serverchan.md"
    serverchan_md_path.write_text(serverchan_md, encoding="utf-8")

    return {
        "json": json_path,
        "dashboard": latest_dashboard,
        "dated_dashboard": dated_dashboard,
        "wechat_html": wechat_html_path,
        "wecom_md": wechat_md_path,
        "serverchan_md": serverchan_md_path,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="每日要闻驾驶舱与微信自动推送工具（国内 / 国际 · 大事件 / 科技 / 医疗）"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="仅抓取、生成并保存到 output/ 与 data/，不实际推送到微信",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="使用内置示例新闻运行全流程，便于本地快速预览驾驶舱和微信排版",
    )
    parser.add_argument(
        "--no-llm",
        action="store_true",
        help="跳过大模型摘要，直接使用自动汉化直出模式",
    )
    parser.add_argument(
        "--no-translate",
        action="store_true",
        help="关闭自动中文翻译（仅调试使用）",
    )
    parser.add_argument(
        "--hours",
        type=int,
        default=0,
        help="覆盖默认抓取时间窗口（小时），例如 --hours 48",
    )
    parser.add_argument(
        "--channels",
        type=str,
        default="",
        help="仅推送指定微信通道（逗号分隔：pushplus,wecom,serverchan）",
    )
    parser.add_argument(
        "--sources",
        type=Path,
        default=None,
        help="自定义新闻源配置文件路径（默认 config/sources.json）",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%H:%M:%S",
    )
    args = parse_args(argv)
    config = load_config(PROJECT_ROOT, sources_path=args.sources)
    if args.hours > 0:
        config.window_hours = args.hours
    if args.no_translate:
        config.auto_translate = False

    now_utc = datetime.now(timezone.utc)
    now_local = now_utc.astimezone(config.tz)

    if args.mock:
        logging.info("运行模拟数据模式（--mock）...")
        digests = _build_mock_digests(config, now_utc)
        brief = DailyBrief(
            date_str=now_local.strftime("%Y-%m-%d"),
            generated_at=now_local,
            window_hours=config.window_hours,
            headline_summary=(
                "国内端侧 AI 与冬季民生医疗保障同步提速；国际方面美中贸易休战延期、无人驾驶商业交付与代谢新药三期突破成为焦点。"
            ),
            categories=digests,
            used_llm=True,
            model_name="mock-demo",
        )
    else:
        logging.info(
            "开始并发抓取过去 %d 小时新闻（共 %d 个板块，含国内与国际源）...",
            config.window_hours,
            len(config.categories),
        )
        digests = fetch_all_categories(config, now_utc=now_utc)
        for cat in digests:
            dom = sum(1 for i in cat.items if i.region == REGION_DOMESTIC)
            intl = len(cat.items) - dom
            logging.info(
                "  %s %s：24h 去重 %d 条（候选 国内 %d / 国际 %d）%s",
                cat.emoji,
                cat.name,
                cat.total_fetched,
                dom,
                intl,
                f"（{len(cat.failed_feeds)} 源失败：{', '.join(cat.failed_feeds)}）"
                if cat.failed_feeds
                else "",
            )
        brief = summarize_brief(
            digests, config, now_local=now_local, enable_llm=not args.no_llm
        )

    files = save_outputs(brief, config, PROJECT_ROOT)
    logging.info(
        "已生成驾驶舱看板（国内 %d 条 / 国际 %d 条）：",
        brief.domestic_count,
        brief.international_count,
    )
    for label, path in files.items():
        logging.info("  - %-15s %s", label, path)

    if args.dry_run:
        logging.info("Dry-run 模式已开启，跳过实际微信推送。")
        return 0

    only_channels = (
        {c.strip().lower() for c in args.channels.split(",") if c.strip()}
        if args.channels
        else None
    )
    active = config.active_wechat_channels()
    if not active:
        logging.warning(
            "未检测到已配置的微信推送通道（PUSHPLUS_TOKEN / WECOM_WEBHOOK_URL / SERVERCHAN_SENDKEY）。"
            "已保留本地输出文件，请在 .env 中配置后再次运行。"
        )
        return 0

    results = dispatch_wechat_notifications(brief, config, only_channels=only_channels)
    any_failed = False
    for res in results:
        if res.success:
            logging.info("✅ [%s] %s", res.channel, res.detail)
        else:
            logging.error("❌ [%s] %s", res.channel, res.detail)
            any_failed = True

    return 1 if any_failed else 0


if __name__ == "__main__":
    sys.exit(main())
