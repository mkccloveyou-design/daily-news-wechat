#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="$(command -v python3)"
LOG_DIR="${PROJECT_DIR}/logs"
mkdir -p "${LOG_DIR}"

CRON_TAG="# daily-news-wechat-8am"
# 每天本地时间 07:55 运行（建议服务器/电脑已设置为 Asia/Shanghai 时区）
CRON_LINE="55 7 * * * cd \"${PROJECT_DIR}\" && \"${PYTHON_BIN}\" main.py >> \"${LOG_DIR}/cron.log\" 2>&1 ${CRON_TAG}"

(crontab -l 2>/dev/null | grep -v "${CRON_TAG}" || true; echo "${CRON_LINE}") | crontab -

echo "✅ 已写入定时任务（每天 07:55 自动抓取并推送微信）："
echo "   ${CRON_LINE}"
echo "可使用 crontab -l 查看，日志将写入 ${LOG_DIR}/cron.log"
