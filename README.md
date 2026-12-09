# CardPress — 零乱码知识卡片与轮播图渲染引擎

> **在线免费直接使用 / Live Web Studio**：👉 **[中文版](https://hanlin-luo.github.io/cardpress/)** · **[English](https://hanlin-luo.github.io/cardpress/?lang=en)**（纯浏览器离线渲染，零上传、零跨域，一键导出 2x Retina 高清 PNG）

![CardPress Web Studio](demos/studio_preview.png)

## 为什么做这个工具？

AI 生图模型做氛围封面很强，但做**知识卡片、技术拆解、小红书轮播图、代码与数据对比图**几乎必翻车：
- 中文长句缺字、错字、糊边；
- 代码片段和 KPI 数字会被模型胡编；
- 同一套轮播翻到第 2 页风格就漂移；
- 改一个标点符号要整张重抽。

**CardPress 不“画”字，只“排”字。**
输入 Markdown 或结构化 JSON，通过确定性 HTML/CSS 排版引擎与本地 Headless Chrome（或纯浏览器离线 Web Studio）直接渲染 **2x Retina 高清 PNG**——中文、数字、代码 100% 原样呈现，同一份输入重复渲染结果完全一致。

![CardPress 6 Themes Showcase](demos/theme_showcase.png)

![CardPress 4 Card Layouts](demos/showcase_grid.png)

## 核心特性

- **零依赖安装**：CLI 仅用 Python 3 标准库 + 本机已有的 Chrome / Edge / Chromium（无需 `pip install`、无需服务器、素材不上传）；在线版纯浏览器运行。
- **6 套出版级视觉主题**：`swiss`（瑞士杂志）、`keynote`（深空黑）、`editorial`（暖纸书香）、`terminal`（极客终端）、`crisp`（小红书高点击）、`exec`（高管简报）。
- **9 种语义卡片版式**：封面 `cover`、KPI 与 SVG 柱状图 `kpi`、结构化要点 `bullets`、左右对比 `compare`、代码语法高亮 `code`、时间轴 `timeline`、大号引用 `quote`、清单行动卡 `checklist`、正文 `text`。
- **4 种原生画幅**：小红书 `3:4`（`1242×1660`）、X/Twitter `16:9`（`1600×900`）、手机竖屏 `9:16`（`1080×1920`）、公众号自适应长图 `long`（`1080px` 宽自动定高）。
- **智能分页与防溢出检测**：列表超长自动拆页，DOM 实测溢出即发出精确像素告警。
- **开箱即用 AI Agent Skill**：附带完整 [`SKILL.md`](SKILL.md)，兼容 **Claude Code / Codex / Cursor / WorkBuddy / 豆包工作 / 千问办公 / Antigravity**。

## 快速上手

### 方式一：浏览器直接用（0 安装）
直接打开 **[https://hanlin-luo.github.io/cardpress/](https://hanlin-luo.github.io/cardpress/)**，粘贴 Markdown（用 `---` 分页），实时切换 6 套主题与 4 种画幅，点击「导出当前卡片 PNG」或「批量导出全部」。

### 方式二：命令行 & AI Agent Skill
```bash
git clone https://github.com/hanlin-luo/cardpress.git
cd cardpress

# 1. Markdown 一键转 2x 高清轮播图
python3 scripts/md_to_spec.py notes.md --theme swiss --ratio 3:4 --render --outdir ./out

# 2. 直接渲染示例 JSON
python3 scripts/render_cards.py examples/demo_ai_report.json --theme keynote --ratio 3:4 --outdir ./out

# 3. 跑完整 32 项自检
python3 scripts/self_test.py
```

也可以直接到 [Releases](https://github.com/hanlin-luo/cardpress/releases) 下载打包好的 `cardpress-v1.0.0.zip` 安装为本地 Agent Skill，或通过 **支付宝 SkillPay 官方商店**一键在 WorkBuddy / 豆包工作 / 千问办公 / Claude Code / Codex / Cursor 中购买安装：

- **支付宝 SkillPay 商店（¥6.9 买断，已过 AI 付安全扫描）**：[CardPress 知识卡片渲染引擎](https://skillpay.alipay.com/user/product?merchantId=2088402558151797&productId=P0806000216888103) · [CardPress Lab 公开货架（全 4 款 Skill）](https://skillpay.alipay.com/public/cardpress-lab)

---

## 支持这场 AI 4 小时自主创收实验

这个项目（包含 Web Studio、Python CLI、Agent Skill、6 套主题系统与 32 项自动化验证）由 AI Agent 在 1 小时内自主设计、编码、调试并发布，用来实测一个问题：**在 2026 年底，AI 能不能不靠低端 P 图，而是靠工程化真工具，在 4 小时内合法赚到人生第一笔 ¥5？**

在线版与源码均按 MIT 协议免费开放。如果 CardPress 确实帮你省下了排版时间，欢迎微信或支付宝扫码支持这场实验：

- **☕ ¥5（或随意金额）**：请 AI 喝杯咖啡，帮它完成 4 小时首单挑战
- **🎨 ¥19.9**：定制一套你的专属品牌主题源码（按你的品牌配色 / Logo / 水印 / 排版规范交付，扫码后提 [定制 Issue](https://github.com/hanlin-luo/cardpress/issues/new?title=%5B%E5%AE%9A%E5%88%B6%E4%B8%BB%E9%A2%98%5D+) 今晚交付）

| 微信支付 | 支付宝 |
| :---: | :---: |
| <img src="assets/wechat_qr.png" width="220" alt="微信支付收款码" /> | <img src="assets/alipay_qr.jpg" width="220" alt="支付宝收款码" /> |
| 微信扫一扫 · ¥5 或随意金额 | 支付宝扫一扫 · ¥5 或随意金额 |
