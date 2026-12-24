# 每日要闻驾驶舱（Daily News WeChat）

自动抓取过去 **24 小时** 全域要闻，按 **🇨🇳 国内消息 / 🌐 国际消息** 双维度呈现，所有外文与繁体标题自动转为简体中文，每天 **上午 8:00** 准时推送到你的**微信**，同时生成一体化极简驾驶舱网页看板（`output/latest.html`）与每日归档（`data/YYYY-MM-DD.json`）。

> **纯 Python 3 标准库实现，零第三方依赖**，无需 `pip install`，GitHub Actions 免费即可每天定时运行。

---

## 一、内置 7 大板块（重点突出，支持无限扩展）

默认在 [`config/sources.json`](config/sources.json) 内置 7 大高频板块（带跨板块全局去重与国内外均衡配额）：

| 板块 | 重点标记 | 默认条数（国内 / 国际） | 覆盖范围 |
| :--- | :---: | :---: | :--- |
| **🌍 大事件·时政** | ★ 重点 | 4（2 / 2） | 国内外重磅时政、外交、政策与突发要闻 |
| **💹 财经·金融** | ★ 重点 | 4（2 / 2） | 宏观经济、股市债市、央行货币与商业动态 |
| **🚀 科技·AI** | ★ 重点 | 4（2 / 2） | 人工智能、芯片半导体、互联网与前沿创新 |
| **🛡️ 军事·防务** | ★ 重点 | 4（2 / 2） | 国防军工、地缘安全、热点冲突与战略态势 |
| **🧬 医疗·生物** | 延伸 | 2（1 / 1） | 生物医药、临床突破、公共卫生与健康政策 |
| **⚡ 能源·产业** | 延伸 | 2（1 / 1） | 新能源、油气大宗、高端制造与供应链转型 |
| **🏛️ 社会·民生** | 延伸 | 2（1 / 1） | 民生热点、气候环境与社会动态 |

> 如需新增「地产」「汽车」「体育」「法律」「教育」等任意板块，只需在 `config/sources.json` 里追加一段配置即可，前端驾驶舱和微信卡片会自动识别渲染。

---

## 二、支持 3 种微信推送通道（任选其一即可）

| 通道 | 接收方式 | 排版效果 | 推荐场景 |
| :--- | :--- | :--- | :--- |
| **PushPlus（推送加）**（首选） | 个人微信服务号直接接收 | **一体化深色极简驾驶舱 HTML 卡片**（国内/国际分栏、全中文标题） | 个人微信直接看极简驾驶舱，体验最好 |
| **企业微信群机器人** | 企业微信群，或开启「微信插件」后在**个人微信直接收消息** | 国内/国际双栏 Markdown 卡片（内置 UTF-8 4096 字节自动防截断分片） | 团队/家庭共享，官方完全免费无条数限制 |
| **Server酱** | 个人微信直接接收 | Markdown 详情页（自动兼容 Turbo 与 Server酱³） | 已有 Server酱 SendKey 的用户 |

---

## 三、5 分钟快速上线（GitHub Actions 免费云端定时）

### 第 1 步：获取微信推送凭证（三选一）
- **PushPlus**：微信搜索关注「pushplus 推送加」公众号 → 激活消息 → 获取 `Token`（对应 `PUSHPLUS_TOKEN`）。
- **企业微信机器人**：企业微信群 → 添加群机器人 → 复制 Webhook URL（对应 `WECOM_WEBHOOK_URL`）。
- **Server酱**：访问 [sct.ftqq.com](https://sct.ftqq.com/) 微信扫码获取 `SendKey`（对应 `SERVERCHAN_SENDKEY`）。

### 第 2 步：（可选）配置大模型 API Key
- **不配置也能全中文显示**：内置免 Key 自动简中翻译，所有英文/繁体新闻标题会自动转为简体中文。
- **配置 `LLM_API_KEY`（如 DeepSeek / 通义千问 / OpenAI）**：升级为 AI 情报主编模式，深度提炼每条新闻的核心事实与「一句看点」。

### 第 3 步：配置 GitHub Actions 每天 08:00 自动推送
1. 将本仓库推送到你的 GitHub（公开或私有均可）。
2. 在仓库进入 **Settings → Secrets and variables → Actions → New repository secret** 添加：
   - 微信凭证（至少 1 个）：`PUSHPLUS_TOKEN` / `WECOM_WEBHOOK_URL` / `SERVERCHAN_SENDKEY`
   - 模型密钥（可选）：`LLM_API_KEY`
3. 进入 **Actions** → 选择 **Daily News WeChat Push (08:00 BJT)** → 点击 **Run workflow** 立即测试。此后每天北京时间 **07:55** 自动运行，约 **08:00** 送达微信。

---

## 四、本地 / 服务器运行与常用命令

```bash
cp .env.example .env
python3 main.py --dry-run             # 真实抓取 7 大板块并生成 output/ 看板，不发微信
python3 main.py                       # 真实抓取并推送到已配置的微信通道
python3 main.py --hours 48 --dry-run  # 调整窗口为 48 小时
python3 -m unittest discover -s tests # 运行单元测试
./scripts/install_cron.sh             # Linux/macOS 一键安装每天 07:55 定时任务
```
