from __future__ import annotations

import json
import logging
import re
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from .config import AppConfig
from .models import DailyBrief
from .renderer import (
    build_push_title,
    render_serverchan_markdown,
    render_wechat_html,
    render_wecom_markdown_chunks,
)

logger = logging.getLogger(__name__)

_SERVERCHAN3_RE = re.compile(r"^sctp(\d+)t", re.IGNORECASE)


@dataclass
class PushResult:
    channel: str
    success: bool
    detail: str


def _post_json(url: str, payload: dict, timeout: int = 20) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    ctx = ssl.create_default_context()
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
    return json.loads(raw)


def send_pushplus(
    token: str,
    title: str,
    html_content: str,
    topic: str = "",
) -> PushResult:
    payload: dict[str, str] = {
        "token": token,
        "title": title,
        "content": html_content,
        "template": "html",
    }
    if topic:
        payload["topic"] = topic
    try:
        res = _post_json("https://www.pushplus.plus/send", payload)
        if res.get("code") == 200:
            return PushResult("pushplus", True, f"推送成功（流水号：{res.get('data', 'ok')}）")
        return PushResult("pushplus", False, f"PushPlus 返回错误：{res}")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return PushResult("pushplus", False, f"请求失败：{exc}")


def send_wecom(webhook_url: str, markdown_chunks: list[str]) -> PushResult:
    sent_count = 0
    for idx, chunk in enumerate(markdown_chunks, start=1):
        payload = {
            "msgtype": "markdown",
            "markdown": {"content": chunk},
        }
        try:
            res = _post_json(webhook_url, payload)
            if res.get("errcode") != 0:
                return PushResult(
                    "wecom",
                    False,
                    f"第 {idx}/{len(markdown_chunks)} 条推送失败：{res}",
                )
            sent_count += 1
            if idx < len(markdown_chunks):
                time.sleep(0.4)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
            return PushResult(
                "wecom",
                False,
                f"第 {idx}/{len(markdown_chunks)} 条请求异常：{exc}",
            )
    return PushResult("wecom", True, f"企业微信推送成功（共 {sent_count} 条消息）")


def _resolve_serverchan_url(sendkey: str) -> str:
    match = _SERVERCHAN3_RE.match(sendkey)
    if match:
        uid = match.group(1)
        return f"https://{uid}.push.ft07.com/send/{sendkey}.send"
    return f"https://sctapi.ftqq.com/{sendkey}.send"


def send_serverchan(sendkey: str, title: str, markdown_content: str) -> PushResult:
    url = _resolve_serverchan_url(sendkey)
    payload = {
        "title": title[:32],
        "desp": markdown_content,
    }
    try:
        res = _post_json(url, payload)
        if res.get("code") == 0:
            return PushResult("serverchan", True, "Server酱推送成功")
        return PushResult("serverchan", False, f"Server酱返回错误：{res}")
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        return PushResult("serverchan", False, f"请求失败：{exc}")


def dispatch_wechat_notifications(
    brief: DailyBrief,
    config: AppConfig,
    only_channels: set[str] | None = None,
) -> list[PushResult]:
    title = build_push_title(brief)
    results: list[PushResult] = []

    def _enabled(ch: str) -> bool:
        return only_channels is None or ch in only_channels

    if config.pushplus_token and _enabled("pushplus"):
        html_body = render_wechat_html(brief, config.tz, config.dashboard_public_url)
        results.append(
            send_pushplus(
                token=config.pushplus_token,
                title=title,
                html_content=html_body,
                topic=config.pushplus_topic,
            )
        )

    if config.wecom_webhook_url and _enabled("wecom"):
        chunks = render_wecom_markdown_chunks(
            brief, config.tz, config.dashboard_public_url
        )
        results.append(send_wecom(config.wecom_webhook_url, chunks))

    if config.serverchan_sendkey and _enabled("serverchan"):
        md_body = render_serverchan_markdown(
            brief, config.tz, config.dashboard_public_url
        )
        results.append(send_serverchan(config.serverchan_sendkey, title, md_body))

    return results
