from __future__ import annotations

import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from src.config import FeedConfig, load_config
from src.fetcher import (
    canonicalize_url,
    filter_and_deduplicate,
    parse_feed_xml,
)
from src.models import (
    REGION_DOMESTIC,
    REGION_INTERNATIONAL,
    CategoryDigest,
    DailyBrief,
    NewsItem,
)
from src.notifier import _resolve_serverchan_url, dispatch_wechat_notifications
from src.renderer import (
    render_serverchan_markdown,
    render_standalone_dashboard_html,
    render_wechat_html,
    render_wecom_markdown_chunks,
)
from src.summarizer import summarize_brief
from src.translator import is_mostly_chinese, needs_zh_cn_translation

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class TestDailyNewsPipeline(unittest.TestCase):
    def test_parse_rss_and_atom_feeds_with_region(self) -> None:
        now = datetime(2026, 12, 24, 0, 0, tzinfo=timezone.utc)
        rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0">
          <channel>
            <title>Test Tech</title>
            <item>
              <title>New AI Chip Launches &amp; Cuts Power</title>
              <link>https://example.com/ai-chip?utm_source=rss</link>
              <description>&lt;p&gt;Major &lt;b&gt;breakthrough&lt;/b&gt; in 2nm silicon.&lt;/p&gt;</description>
              <pubDate>Wed, 23 Dec 2026 20:00:00 GMT</pubDate>
            </item>
          </channel>
        </rss>"""

        atom_xml = """<?xml version="1.0" encoding="utf-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <title>Domestic Tech</title>
          <entry>
            <title>国产新一代端侧芯片发布</title>
            <link rel="alternate" href="https://example.cn/chip"/>
            <updated>2026-12-23T22:30:00Z</updated>
            <summary>能效比大幅提升。</summary>
          </entry>
        </feed>""".encode("utf-8")

        rss_items = parse_feed_xml(
            rss_xml,
            FeedConfig("TechTest", "https://example.com/rss", "en", 1.2, REGION_INTERNATIONAL),
            "tech",
        )
        self.assertEqual(len(rss_items), 1)
        self.assertEqual(rss_items[0].region, REGION_INTERNATIONAL)
        self.assertEqual(rss_items[0].summary, "Major breakthrough in 2nm silicon.")

        atom_items = parse_feed_xml(
            atom_xml,
            FeedConfig("36氪", "https://example.cn/atom", "zh", 1.2, REGION_DOMESTIC),
            "tech",
        )
        self.assertEqual(len(atom_items), 1)
        self.assertEqual(atom_items[0].region, REGION_DOMESTIC)
        self.assertTrue(now - timedelta(hours=24) <= atom_items[0].published_at <= now)

    def test_chinese_translation_detection(self) -> None:
        self.assertFalse(is_mostly_chinese("Tesla delivers its first Cybercab"))
        self.assertTrue(needs_zh_cn_translation("Tesla delivers its first Cybercab"))
        self.assertTrue(needs_zh_cn_translation("美中同意貿易休戰期再延六個月"))
        self.assertTrue(is_mostly_chinese("国产人工智能芯片实现量产突破"))
        self.assertFalse(needs_zh_cn_translation("国产人工智能芯片实现量产突破"))

    def test_24h_filter_and_deduplication(self) -> None:
        now = datetime(2026, 12, 24, 0, 0, tzinfo=timezone.utc)
        items = [
            NewsItem(
                title="央行宣布下调逆回购利率释放流动性",
                link="https://a.com/news/1?utm_source=twitter",
                summary="权威源报道",
                source="中新网",
                category_id="world",
                published_at=now - timedelta(hours=2),
                region=REGION_DOMESTIC,
                weight=1.3,
            ),
            NewsItem(
                title="另一个标题但链接相同",
                link="https://a.com/news/1/",
                summary="重复链接",
                source="Mirror",
                category_id="world",
                published_at=now - timedelta(hours=3),
                region=REGION_DOMESTIC,
                weight=0.8,
            ),
            NewsItem(
                title="央行宣布下调逆回购利率释放市场流动性",
                link="https://b.com/news/2",
                summary="相似标题报道",
                source="Other",
                category_id="world",
                published_at=now - timedelta(hours=4),
                region=REGION_DOMESTIC,
                weight=0.9,
            ),
            NewsItem(
                title="48小时前的旧闻应当被过滤",
                link="https://c.com/old",
                summary="旧闻",
                source="中新网",
                category_id="world",
                published_at=now - timedelta(hours=30),
                region=REGION_DOMESTIC,
                weight=1.5,
            ),
        ]

        self.assertEqual(canonicalize_url("https://a.com/news/1?utm_source=twitter"), "https://a.com/news/1")
        filtered = filter_and_deduplicate(items, now_utc=now, window_hours=24)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].source, "中新网")

    def test_wecom_markdown_respects_4096_byte_limit(self) -> None:
        tz = ZoneInfo("Asia/Shanghai")
        now_local = datetime(2026, 12, 24, 8, 0, tzinfo=tz)
        many_items = [
            NewsItem(
                title=f"重要新闻标题编号 {i}：关于全球人工智能与生物医药前沿突破的深度追踪报道",
                link=f"https://example.com/article/{i}",
                summary="这是一段较长的中文摘要内容，用于验证企业微信 Markdown 消息在条目较多时会自动按 UTF-8 字节长度安全切分，避免触发接口 4096 字节超限错误。",
                source="测试权威源",
                category_id="tech",
                published_at=now_local.astimezone(timezone.utc),
                region=REGION_DOMESTIC if i % 2 == 0 else REGION_INTERNATIONAL,
                impact="这将深刻影响未来两年的产业格局与研发投入方向。",
                tag="科技要闻",
            )
            for i in range(1, 16)
        ]
        brief = DailyBrief(
            date_str="2026-12-24",
            generated_at=now_local,
            window_hours=24,
            headline_summary="今日多条重要科技与医疗动态集中发布。",
            categories=[
                CategoryDigest("tech", "科技要闻", "🚀", "#34d399", "前沿科技", many_items, 30),
            ],
            used_llm=True,
            model_name="test",
        )
        chunks = render_wecom_markdown_chunks(brief, tz, max_bytes=3900)
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk.encode("utf-8")), 3900)

    def test_summarizer_grounds_urls_and_balances_regions(self) -> None:
        config = load_config(PROJECT_ROOT)
        sector_ids = [c.id for c in config.categories]
        for expected in ("world", "finance", "tech", "military", "medical", "energy", "society"):
            self.assertIn(expected, sector_ids)
        priority_ids = {c.id for c in config.categories if c.priority}
        self.assertTrue({"world", "finance", "tech", "military"}.issubset(priority_ids))

        config.llm_api_key = "test-key"
        config.auto_translate = False
        now_local = datetime(2026, 12, 24, 8, 0, tzinfo=config.tz)
        orig_item = NewsItem(
            title="FDA approves next-gen cancer therapy",
            link="https://www.statnews.com/real-article-123",
            summary="Original English summary.",
            source="STAT News",
            category_id="medical",
            published_at=now_local.astimezone(timezone.utc),
            region=REGION_INTERNATIONAL,
            lang="en",
            weight=1.3,
        )
        digests = [
            CategoryDigest("medical", "医疗要闻", "🧬", "#fb7185", "生物医药", [orig_item], 1)
        ]
        fake_llm_json = {
            "headline_summary": "今日医疗板块迎来新一代肿瘤疗法获批。",
            "categories": {
                "medical": [
                    {
                        "source_index": 0,
                        "region": "international",
                        "tag": "新药",
                        "title": "FDA 批准新一代肿瘤靶向疗法上市",
                        "summary": "该疗法在三期临床中显著延长无进展生存期。",
                        "impact": "为难治性肿瘤患者提供新的一线治疗方案。",
                    },
                    {"source_index": 99, "title": "幻觉新闻", "summary": "应被丢弃"},
                ]
            },
        }
        with patch("src.summarizer._call_openai_compatible", return_value=fake_llm_json):
            brief = summarize_brief(digests, config, now_local=now_local, enable_llm=True)

        self.assertTrue(brief.used_llm)
        self.assertEqual(brief.international_count, 1)
        self.assertEqual(brief.domestic_count, 0)
        picked = brief.categories[0].items[0]
        self.assertEqual(picked.title, "FDA 批准新一代肿瘤靶向疗法上市")
        self.assertEqual(picked.link, "https://www.statnews.com/real-article-123")

    def test_cockpit_rendering_and_notifier_dispatch(self) -> None:
        self.assertEqual(
            _resolve_serverchan_url("SCT12345abc"),
            "https://sctapi.ftqq.com/SCT12345abc.send",
        )
        self.assertEqual(
            _resolve_serverchan_url("sctp9876tXYZ"),
            "https://9876.push.ft07.com/send/sctp9876tXYZ.send",
        )

        config = load_config(PROJECT_ROOT)
        config.pushplus_token = "pp-token"
        config.wecom_webhook_url = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=fake"
        config.serverchan_sendkey = "SCTfake"
        config.dashboard_public_url = "https://example.github.io/daily-news-wechat/"

        now_local = datetime(2026, 12, 24, 8, 0, tzinfo=config.tz)
        brief = DailyBrief(
            date_str="2026-12-24",
            generated_at=now_local,
            window_hours=24,
            headline_summary="测试导读",
            categories=[
                CategoryDigest(
                    "world",
                    "大事件·时政",
                    "🌍",
                    "#38bdf8",
                    "政经要闻",
                    [
                        NewsItem(
                            title="国内测试要闻",
                            link="https://example.cn/1",
                            summary="国内摘要",
                            source="中新网",
                            category_id="world",
                            published_at=now_local.astimezone(timezone.utc),
                            region=REGION_DOMESTIC,
                        ),
                        NewsItem(
                            title="国际测试要闻",
                            link="https://example.com/2",
                            summary="国际摘要",
                            source="BBC 中文",
                            category_id="world",
                            published_at=now_local.astimezone(timezone.utc),
                            region=REGION_INTERNATIONAL,
                        ),
                    ],
                    2,
                    priority=True,
                )
            ],
        )

        wechat_html = render_wechat_html(brief, config.tz)
        self.assertIn("国内消息", wechat_html)
        self.assertIn("国际消息", wechat_html)
        self.assertIn("每日要闻驾驶舱", wechat_html)

        dashboard_html = render_standalone_dashboard_html(brief, config.tz)
        self.assertIn("国内消息", dashboard_html)
        self.assertIn("国际消息", dashboard_html)
        self.assertIn("每日要闻驾驶舱", dashboard_html)

        md = render_serverchan_markdown(brief, config.tz)
        self.assertIn("国内消息", md)
        self.assertIn("国际消息", md)

        wecom_msgtypes: list[str] = []

        def _fake_post(url: str, payload: dict, timeout: int = 20) -> dict:
            if "pushplus" in url:
                self.assertEqual(payload["template"], "html")
                return {"code": 200, "data": "trace-1"}
            if "qyapi.weixin.qq.com" in url:
                wecom_msgtypes.append(payload["msgtype"])
                return {"errcode": 0, "errmsg": "ok"}
            return {"code": 0, "message": "success"}

        with patch("src.notifier._post_json", side_effect=_fake_post):
            results = dispatch_wechat_notifications(brief, config)

        self.assertEqual(wecom_msgtypes, ["template_card", "markdown"])
        self.assertEqual(len(results), 3)
        self.assertTrue(all(r.success for r in results))


if __name__ == "__main__":
    unittest.main()
