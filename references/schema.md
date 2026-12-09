# cardpress JSON Deck Spec — 完整参考

一套「deck」是一个 JSON 对象。顶层字段：

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `title` | string | 是 | 整套图文标题（用于预览页） |
| `theme` | string | 是 | `swiss` / `keynote` / `editorial` / `terminal` / `crisp` / `exec` |
| `ratio` | string | 是 | `3:4` / `16:9` / `9:16` / `long` |
| `brand` | string | 否 | 页脚与封面底条的品牌名，如 `AGENT NOTES` |
| `date` | string | 否 | 封面底条右侧文字，如 `2026.01` 或 `VOL.03` |
| `footer` | bool | 否 | 默认 `true`，内容页底部页码条 |
| `cards` | array | 是 | 卡片数组，顺序即页序 |

## 画幅与输出像素（scale = 2 Retina）

| ratio | 平台 | CSS 视口 | 输出 PNG 像素 |
|---|---|---|---|
| `3:4` | 小红书 | 621×830 | **1242×1660** |
| `16:9` | X / Twitter | 800×450 | **1600×900** |
| `9:16` | 抖音 / 手机竖屏 | 540×960 | **1080×1920** |
| `long` | 微信公众号长图 | 540 宽 | **1080 宽 × 自动高度** |

## 八种卡片类型

### 1. `cover` 封面
```json
{
  "type": "cover",
  "eyebrow": "ENGINEERING REPORT",
  "title": "2026 AI Agent 工程化落地指南",
  "subtitle": "从玩具 Demo 到生产系统的方法论",
  "author": "Agent 工程笔记",
  "tags": ["AI Agent", "工程化"]
}
```
- `title` 必填；引擎自动做 CJK 宽度均衡换行与字号收缩
- `eyebrow` 建议英文大写短词（≤ 24 字符），视觉最佳
- `tags` 最多显示 4 个；`brand`/`date` 自动继承 deck 顶层

### 2. `kpi` 数据指标
```json
{
  "type": "kpi",
  "kicker": "KEY METRICS",
  "title": "上线 90 天后的真实数据",
  "stats": [
    {"value": "87%", "label": "任务自动完成率", "delta": "上线前仅 31%"},
    {"value": "-64%", "label": "人工审核工时"},
    {"value": "0.3%", "label": "严重错误率"}
  ],
  "chart": {
    "type": "bar",
    "items": [
      {"label": "客服工单", "value": 92, "display": "92%"},
      {"label": "数据周报", "value": 85, "display": "85%"}
    ]
  },
  "takeaway": "结论：结构化任务先自动化。"
}
```
- `stats` 2–4 个（3 个时自动三列）；`value` 是大数字，`label` 是指标名，`delta` 可选
- `chart` 可选；`type` 为 `bar`（横条，按 `value` 数值比例）或 `progress`（进度条，`pct` 0–100）
- `items` 最多 5 条；`color` 可覆盖单条颜色
- `takeaway` 可选，渲染为竖线强调结论句

### 3. `bullets` 要点列表
```json
{
  "type": "bullets",
  "kicker": "INSIGHTS",
  "title": "三个核心洞察",
  "items": [
    {"title": "文本必须由代码排版", "desc": "AI 生图中文字符错误率高。"},
    {"icon": "★", "title": "自定义图标", "desc": "icon 可选，默认数字序号。"}
  ]
}
```
- `items` 建议 3–5 条；`title` ≤ 14 字、`desc` ≤ 40 字观感最佳
- 超过容量（3:4 为 5 条）**自动分页**，后续页标题加 `（2）`

### 4. `compare` 对比
```json
{
  "type": "compare",
  "kicker": "BEFORE / AFTER",
  "title": "玩具 Demo 与生产系统的分水岭",
  "left_badge": "BEFORE",
  "right_badge": "AFTER",
  "left": {"title": "单次提示词硬撑", "points": ["失败只能重跑", "输出格式靠运气"]},
  "right": {"title": "确定性管线编排", "points": ["每步有检查点", "Schema 校验输出"]},
  "verdict": "工程化 = 把概率问题转化为确定性流程。"
}
```
- 每列 `points` ≤ 6 条、每条 ≤ 22 字最佳
- 左列自动红色 ✗，右列绿色 ✓；`verdict` 可选

### 5. `code` 代码
```json
{
  "type": "code",
  "kicker": "IMPLEMENTATION",
  "title": "最小可运行的校验闭环",
  "lang": "python",
  "filename": "agent_loop.py",
  "code": "def run_task(task):\n    return validate(task)",
  "notes": ["**校验先行**：没有 schema 不进生产", "`max_retry` 默认 3 次"]
}
```
- `lang`：`python` / `javascript` / `bash` / `json`（含 `py`/`js`/`sh`/`ts` 别名）
- 代码 ≤ 14 行、行宽 ≤ 52 字符（3:4）观感最佳；过长自动换行但破坏缩进美
- `notes` 支持 `**加粗**` 和 `` `行内代码` ``，最多 4 条

### 6. `timeline` 时间线 / 步骤
```json
{
  "type": "timeline",
  "kicker": "ROADMAP",
  "title": "四周落地路线",
  "steps": [
    {"phase": "W1", "title": "确定主题与画幅", "desc": "按平台选择。"},
    {"phase": "W2", "title": "编写 JSON 卡片", "desc": "8 种语义卡片组合。"},
    {"phase": "W3", "title": "渲染与验收", "desc": "self_test 双保险。"}
  ]
}
```
- 3–5 步最佳，超出自动分页；`phase` 建议英文短标签

### 7. `quote` 金句
```json
{
  "type": "quote",
  "kicker": "QUOTE",
  "title": "团队共识",
  "quote": "好的内容工程，是让每次发布都像第一次那样讲究。",
  "attribution": "某头部 MCN 内容总监",
  "takeaways": ["模板化不等于平庸", "确定性才能规模化"]
}
```
- `quote` ≤ 42 字最佳；`takeaways` 最多 3 条

### 8. `checklist` 行动清单 / 收尾 CTA
```json
{
  "type": "checklist",
  "kicker": "ACTION ITEMS",
  "title": "本周就可以开始的五件事",
  "items": [
    {"text": "盘点重复性最高的 3 个流程", "done": true, "desc": "从高频任务入手"},
    {"text": "为每个流程写下成功标准"}
  ],
  "cta": "收藏这份指南，转发给同事",
  "cta_sub": "评论区扣「指南」领取完整版"
}
```
- `done: true` 渲染为已勾选项；`cta` 是收尾大按钮，`cta_sub` 是其下小字

## 通用字段（所有非封面卡片）

| 字段 | 说明 |
|---|---|
| `kicker` | 标题上方的英文小标签，建议大写短词 |
| `title` | 卡片大标题 |
| `lead` | 标题下的灰色导语（可选） |

## 防溢出规则（重要！）

1. **宁少勿多**：3:4 画幅每张卡片的「正文密度」以 bullets 5 条为上限。
2. 文本溢出时引擎输出 `⚠ slide N (...) content overflows` 警告——**必须**精简或拆分后重渲。
3. bullets / timeline / checklist 超容量自动分页（可用 `--no-split` 关闭）。
4. 长图 `long` 模式无溢出概念，内容多高图就多高。
5. 中文字体大小已按 1242px 宽视网膜图调优，不要为了塞内容而删减结构性留白。

## CLI 参数

```
python3 scripts/render_cards.py spec.json [选项]
  --theme     覆盖 deck 主题
  --ratio     覆盖画幅
  --outdir    输出目录（默认 <spec>_cards/）
  --scale     缩放因子，默认 2（Retina）
  --no-split  关闭自动分页
  --check     只校验 spec 不渲染（exit 0 = 合法）
  --json      机器可读 JSON 报告
```

环境变量 `CARDPRESS_CHROME` 可指定浏览器二进制路径（默认自动探测
Chrome / Chrome Canary / Brave / Edge / Arc / Chromium / ego lite）。
