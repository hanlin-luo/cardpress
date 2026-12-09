---
name: cardpress
description: 爆款图文卡片与轮播图渲染引擎。当用户要求做小红书图文、轮播图、知识卡片、X/Twitter 长图卡片、公众号长图、抖音图文、社媒配图、carousel、info cards，或需要把报告/文章/清单变成可发布的图片时使用。Use when the user asks for social media image cards, carousels, Xiaohongshu/小红书 graphics, X/Twitter card images, WeChat long images, or turning text content into publishable editorial PNG slides. Deterministic HTML→PNG rendering with 6 editorial themes, 8 semantic card types, exact platform pixel dimensions, overflow detection and smart pagination — zero pip dependencies, renders via the local Chrome-family browser.
---

# cardpress — 图文卡片渲染引擎

把结构化的 JSON/Markdown 变成**像素精准、出版级排版**的 PNG 轮播图/长图。
核心优势：文字 100% 准确（代码排版而非 AI 生图）、多页风格零漂移、2x Retina 高清、零依赖。

## 何时使用

- 小红书图文/轮播图（3:4，1242×1660）
- X/Twitter 配图（16:9，1600×900）
- 微信公众号长图（1080 宽自动高）
- 抖音/手机竖屏图文（9:16，1080×1920）
- 把报告、清单、教程、对比、数据变成可发布的图片

**不要用于**：海报级艺术创作、照片处理、需要真实配图的营销图（那是图像生成模型的活）。

## 工作流（严格按此执行）

### 1. 明确三要素
向用户确认（或从上下文推断）：
- **平台/画幅**：小红书 `3:4` / X `16:9` / 公众号 `long` / 抖音 `9:16`
- **主题**：`swiss` `keynote` `editorial` `terminal` `crisp` `exec`（拿不准时按 `references/themes.md` 的速查表选；小红书干货默认 `crisp`，技术内容默认 `terminal` 或 `swiss`）
- **内容**：用户给的原文/大纲/数据

### 2. 编写 deck spec JSON
- 完整 schema 见 `references/schema.md`，示例见 `examples/demo_ai_report.json`
- 第一卡通常是 `cover`，最后一卡通常是 `checklist`（带 CTA）
- 中间按内容选 `kpi` `bullets` `compare` `code` `timeline` `quote`
- **密度纪律**：
  - bullets/timeline/checklist 每张 ≤ 5 条；**16:9 画幅 ≤ 3 条且 desc ≤ 16 字**（竖向空间只有一半，引擎已自动缩小字号，密度纪律仍需遵守）
  - 对比每列 ≤ 6 个 points（16:9 ≤ 4 个），每条 ≤ 22 字
  - 代码 ≤ 14 行（16:9 ≤ 8 行）；quote ≤ 42 字；cover title ≤ 20 字观感最佳
  - kicker/eyebrow 用英文大写短词
- 也可以直接给用户一份 Markdown：用 `scripts/md_to_spec.py` 自动推断卡片类型转换

### 3. 校验并渲染
```bash
python3 scripts/render_cards.py deck.json --check     # 先校验（exit 0 = 合法）
python3 scripts/render_cards.py deck.json --outdir output/
```
- 输出 `output/slide-01.png ...` + `output/index.html` 预览页
- 长图模式输出单个 `output/long-image.png`

### 4. 质量验收循环（必须执行）
1. 阅读渲染输出的 **⚠ 警告**：
   - `content overflows` → 精简文案或拆成两张卡，重新渲染
   - `horizontal overflow` → 缩短行宽（代码/图表）
2. 用 read 工具查看至少封面 + 一张内容页 PNG，检查：
   - 无文字被裁切、无溢出、无挤压
   - 标题换行是否难看（若难看：缩短标题或手动在两语义段间拆分）
3. 确认像素尺寸：3:4 必须 1242×1660，16:9 必须 1600×900，9:16 必须 1080×1920
4. 有问题 → 修改 JSON → 重渲 → 复查。**不要交付带溢出警告的图。**

### 5. 交付
- 列出所有 PNG 路径与尺寸，提示用户 `index.html` 可一键预览全套

## Markdown 快速通道

用户只给一篇文章时：
```bash
python3 scripts/md_to_spec.py article.md -o deck.json --render --outdir output/
```
- `---` 水平线强分页；否则每个 `## H2` 自动分页；`# H1` 成为封面
- 自动推断：代码块→code、引用→quote、表格→compare、`- [ ]`→checklist、数字开头列表→kpi、无序列表→bullets、有序列表→timeline
- 转换后**必须**人工检查推断是否合理，不满意就手工编辑 JSON

## 硬性规则

1. **绝不**用 AI 生图模型生成文字卡片——中文必然乱码，这是本引擎存在的意义
2. **绝不**交付带 overflow 警告的 PNG
3. 字体依赖系统字体栈（PingFang/微软雅黑/Noto），**不要**嵌入网络字体——渲染必须零网络
4. 同一轮播全套图只用**一个主题**，保证品牌一致性
5. 不要修改 `render_cards.py` 来「临时适配」某个需求——通过 JSON 字段表达需求
6. 字号随画幅宽度自动缩放（16:9 会自动缩小约 27%），不要为了「字太小」而人为加内容——留白是刻意的
7. 测试或改动后运行 `python3 scripts/self_test.py`，必须全部通过

## 故障排查

| 症状 | 原因与对策 |
|---|---|
| `no Chrome-family browser found` | 设置 `CARDPRESS_CHROME=/path/to/chrome` |
| PNG 尺寸不对 | 检查 `--scale` 是否为 2；不要用小数 scale |
| 文字挤在一起或超框 | 看 ⚠ 警告；精简文案 |
| 中文显示为方块 | 系统无 CJK 字体（Linux 装 `fonts-noto-cjk`） |
| 渲染缓慢 | 正常每张 ~0.5s；检查是否系统 Chrome 首次启动慢 |
