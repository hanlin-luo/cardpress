---
name: cardpress
description: "Render editorial carousels and social cards as exact-size PNGs from Markdown or a JSON deck spec. Use when the user asks to make 小红书图文, X/carousel posts, 公众号长图, 抖音竖版图, slide cards, or says 用 cardpress 做一套图. Workflow: Markdown/text -> JSON spec -> scripts/render_cards.py -> visual QA with overflow warnings. Six themes, four ratios, nine card types, Python 3 stdlib only, local Chrome/Edge/Chromium required."
---

# cardpress — Agent Execution Protocol / 执行协议

Deterministic HTML→PNG renderer: text in, pixel-exact Retina PNGs out.
确定性排版引擎：文字进，像素精准的 PNG 出。No AI image generation, no network calls, no pip installs. / 不用生图、不联网、不装包。

## Trigger conditions / 触发条件

Use this skill when the user wants any of:

- 图文卡片 / 轮播图 / 帖子配图：小红书 (Xiaohongshu), X, 公众号 long image, 抖音/竖屏 video cover
- "把这篇 Markdown 做成卡片/海报/幻灯片图" · "用 cardpress 做一套图"
- Re-render an existing deck spec (`.json`) in a different theme or ratio
- 用 JSON/Markdown 生成封面、要点、数据、对比、代码、时间线、金句、清单卡

Do NOT use for: free-form illustration/photos, video editing, or interactive web pages. / 不用于：自由插画生成、视频剪辑、交互网页。

## Hard rules / 硬规则

1. Resolve paths relative to THIS skill's directory (`<skill-dir>` = the folder containing this `SKILL.md`). Never hardcode an absolute machine path. / 路径一律相对本 Skill 目录，禁止任何写死的本机绝对路径。
2. Write outputs (spec JSON, PNGs) into the user's current workspace, never into `<skill-dir>`. / 产物写进用户当前工作区，不要写进 Skill 目录。
3. Keep the default `--scale 2` for the exact published pixel sizes. / 保持默认 `--scale 2`，才能得到文档标注的精确像素尺寸。
4. Text is rendered by code, not by an image model — never ask an image generator to typeset Chinese text. / 中文文字由代码渲染，禁止让生图模型排字。
5. Verify visually before reporting success (see Step 5). / 交付前必须视觉验收。

## Requirements / 环境要求

- Python 3 (standard library only — zero `pip install`). / 纯 Python 3 标准库，零安装。
- A local Chrome-family browser: Chrome, Edge, Chromium, Brave, etc. The renderer auto-detects it; override with env var `CARDPRESS_CHROME=<path-to-browser-executable>` if needed. / 本机须有 Chrome/Edge/Chromium，自动探测；可用 `CARDPRESS_CHROME` 环境变量指定路径。

Paths below are relative to `<skill-dir>`: `scripts/render_cards.py`, `scripts/md_to_spec.py`, `scripts/self_test.py`, `examples/`, `references/`.

## Workflow / 工作流

### Step 1 — Get the content / 拿到内容

Accept: pasted text, a `.md` file, or the user's draft. If the content is a rough wall of text, first restructure it into headings + bullets (the agent writes the structure; cardpress renders it). If theme/ratio are unspecified, ask or default: theme `swiss`, ratio `3:4` (the code defaults). / 无主题/画幅时默认 `swiss` + `3:4`；需要时先问用户。

Theme guide (full details: `references/themes.md`):

| theme | best for / 最适合 |
|---|---|
| `swiss` | default — magazine/report, analysis, 杂志风解读 |
| `crisp` | Xiaohongshu high-CTR posts, 小红书爆款 |
| `keynote` | dark launch/tech decks, 深色发布会风 |
| `editorial` | essays, quotes, literary longreads, 文艺印刷风 |
| `terminal` | code/dev content, 极客终端风 |
| `exec` | business/consulting reports, 麦肯锡商务风 |

Ratio guide:

| `--ratio` | output @ scale 2 / 输出像素 | use for / 用途 |
|---|---|---|
| `3:4` | 1242×1660 | 小红书 Xiaohongshu (default) |
| `16:9` | 1600×900 | X / Twitter, slides |
| `9:16` | 1080×1920 | 抖音 / phone portrait |
| `long` | 1080 wide, auto height, one `long-image.png` | 公众号 long image |

### Step 2 — Markdown → JSON spec / 转成 JSON 规格

Preferred quick path — let the converter infer card types (rules in `references/schema.md`):

```bash
python3 <skill-dir>/scripts/md_to_spec.py <input.md> -o <deck.json> --theme crisp --ratio 3:4
# or: stdout JSON, custom title
python3 <skill-dir>/scripts/md_to_spec.py <input.md> --title "Deck Title"
# or: convert + render in one go
python3 <skill-dir>/scripts/md_to_spec.py <input.md> -o <deck.json> --theme crisp --ratio 3:4 --render --outdir <outdir>
```

`md_to_spec.py` flags (exact): positional `input`; `-o/--output` (default: stdout); `--theme`; `--ratio`; `--title`; `--render`; `--outdir` (only with `--render`). Defaults when omitted: theme `swiss`, ratio `3:4`. Note: `md_to_spec.py` does not validate theme/ratio values — pass only valid ones (see `references/themes.md`). / 转换器不校验 theme/ratio 取值，只能传合法值。

Slide inference: `---`/`***` lines are hard slide breaks; otherwise each `##` starts a slide and the first `#` becomes the cover. Code fence → `code`, `>` quote → `quote`, 2-column table → `compare`, `- [ ]` list → `checklist`, number-led bullets → `kpi`, `-` bullets → `bullets`, `1.` list → `timeline`, paragraphs → `text`.

For full control (badges, charts, `delta`, `cta`, …), hand-write the JSON spec instead — schema in `references/schema.md`, worked examples in `examples/demo_launch.json` and `examples/demo_ai_report.json`. / 需要徽章/图表/CTA 等精细字段时，直接手写 JSON，参考 `examples/` 两份示例。

### Step 3 — Validate before rendering / 先校验再渲染

```bash
python3 <skill-dir>/scripts/render_cards.py <deck.json> --check
# also accepts Markdown directly:
python3 <skill-dir>/scripts/render_cards.py <deck.md> --check --theme crisp --ratio 3:4
```

Expect: `spec OK — N card(s), theme <theme>, ratio <ratio>`, exit `0`. Validation errors exit `2` and print each problem (unknown theme/ratio/type, missing required fields). Fix the spec, never bypass. / 校验不过先改 spec，不要绕过。

### Step 4 — Render / 渲染

```bash
python3 <skill-dir>/scripts/render_cards.py <deck.json> --theme crisp --ratio 3:4 --outdir <outdir>
python3 <skill-dir>/scripts/render_cards.py <deck.json> --theme keynote --ratio long --scale 2
python3 <skill-dir>/scripts/render_cards.py <deck.md> --outdir <outdir> --theme crisp --ratio 3:4
# machine-readable report (outdir/theme/ratio/images/warnings/errors/elapsed_sec):
python3 <skill-dir>/scripts/render_cards.py <deck.json> --outdir <outdir> --json
```

`render_cards.py` flags (exact): positional `spec` (JSON **or** Markdown); `--theme {crisp,editorial,exec,keynote,swiss,terminal}`; `--ratio {16:9,3:4,9:16,long}`; `--outdir` (default `<spec-basename>_cards`); `--scale` (default `2`); `--no-split`; `--check`; `--json`; `--version`.

Outputs: `slide-01.png`, `slide-02.png`, … (or a single `long-image.png` for `--ratio long`), plus a preview `index.html` in the outdir. Exit codes: `0` success (warnings possible), `1` fatal (e.g. no browser found), `2` spec validation error. / 退出码：0 成功（可能有警告）、1 致命错误、2 校验错误。

Auto behavior to rely on / 渲染器自带能力：

- **Smart pagination**: `bullets`/`timeline`/`checklist` cards longer than capacity (3:4→5, 9:16→6, 16:9→3, long→99 items) auto-split into extra slides with a warning, unless `--no-split`. / 超长卡片自动分页（可用 `--no-split` 关闭）。
- **Overflow detection**: slides whose content exceeds the frame emit `content overflows by ~Npx` / `horizontal overflow` warnings. / 溢出检测会警告超框内容。
- **Syntax highlighting + pure-SVG charts** are built in for `code` and `kpi.chart` cards.

### Step 5 — Visual QA & anti-overflow verification / 视觉验收与防溢出

Mandatory before claiming done. / 以下每项必做，做完再汇报：

1. Read the render output. Any `⚠` overflow / width / height warning = fix, don't ship: shorten text, cut items (or split manually), reduce `stats`/`items` counts. Re-render until warnings are gone or explicitly justified. / 有溢出警告必须改文案/删条目后重渲，不要带警告交付。
2. Open every `slide-*.png` (and `index.html` preview) and visually inspect: no clipped text, no overlapping footer, cover title fits, code block not cut, chart labels readable. / 逐张打开 PNG 检查：文字不截断、页脚不重叠、封面标题放得下、代码不被切。
3. Confirm pixel dimensions match the ratio table above (the `--json` report lists each image's `width`×`height`). / 用 `--json` 报告核对每张图尺寸与画幅表一致。
4. Report to the user: outdir path, slide count, theme, ratio, per-image sizes, and any remaining warnings. / 向用户汇报：输出目录、张数、主题、画幅、逐图尺寸、残留警告（如有）。

Self-check the install any time with: `python3 <skill-dir>/scripts/self_test.py` (renders all themes/ratios into a temp dir; exit `0` = all passed). / 可用 `self_test.py` 自检安装。

## Card types at a glance / 卡片类型速览

Nine types are implemented and validated: `cover` (title required), `kpi` (`stats` required), `bullets` (`items`), `compare` (`left`+`right`), `code` (`code`), `timeline` (`steps`), `quote` (`quote`), `checklist` (`items`), `text` (`paragraphs`). Full field-by-field schema: `references/schema.md`. / 九种类型及必填字段见 `references/schema.md`。

## Failure handling / 故障处理

- `no Chrome-family browser found` → install Chrome/Edge/Chromium or set `CARDPRESS_CHROME=<path-to-browser-executable>`. / 装浏览器或设置该环境变量。
- Exit `2` validation errors → fix the named fields in the JSON. / 按报错逐项改 JSON。
- Overflow warnings → shorten/split content (Step 5). / 缩短或分拆内容。
- `md_to_spec.py` inferred a wrong type → hand-edit the JSON spec; the converter is a starting point, not the final word. / 推断不对就手改 JSON。
