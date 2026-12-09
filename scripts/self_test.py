#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cardpress self-test suite.

Verifies:
  1. All 6 themes render without errors
  2. All 8 card layouts render without errors
  3. All 4 aspect ratios produce PNGs with exact expected pixel dimensions
  4. Every PNG has a valid PNG header and non-trivial file size
  5. Smart pagination splits oversized bullet decks
  6. Overflow detection emits warnings for impossible content
  7. Markdown → spec conversion produces a valid deck
  8. Syntax highlighting emits token spans

Exit code 0 = all tests passed, 1 = failures.
"""
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import render_cards  # noqa: E402
import md_to_spec    # noqa: E402

PASS, FAIL = "PASS", "FAIL"
results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    mark = "✓" if ok else "✗"
    print(f"  [{mark}] {name}" + (f" — {detail}" if detail else ""))
    return ok


def png_dims(path):
    return render_cards.read_png_size(path)


def build_deck_all_types(theme, ratio):
    return {
        "title": f"selftest {theme} {ratio}", "brand": "SELFTEST", "date": "2026",
        "theme": theme, "ratio": ratio,
        "cards": [
            {"type": "cover", "eyebrow": "TEST", "title": "全类型自检封面",
             "subtitle": "覆盖全部卡片类型", "author": "tester", "tags": ["t"]},
            {"type": "kpi", "kicker": "KPI", "title": "指标", "stats": [
                {"value": "99%", "label": "覆盖率"}, {"value": "8", "label": "卡片类型"},
                {"value": "6", "label": "主题"}],
             "chart": {"type": "progress", "items": [
                 {"label": "主题", "pct": 100, "display": "6/6"},
                 {"label": "布局", "pct": 100, "display": "8/8"}]},
             "takeaway": "全部类型渲染正常。"},
            {"type": "bullets", "kicker": "B", "title": "要点", "items": [
                {"title": "第一条", "desc": "描述一"}, {"title": "第二条", "desc": "描述二"},
                {"title": "第三条", "desc": "描述三"}]},
            {"type": "compare", "kicker": "C", "title": "对比",
             "left": {"title": "旧方案", "points": ["缺点一", "缺点二"]},
             "right": {"title": "新方案", "points": ["优点一", "优点二"]},
             "verdict": "结论明确。"},
            {"type": "code", "kicker": "D", "title": "代码", "lang": "python",
             "code": "def hello():\n    print('你好')  # comment\n    return 42",
             "notes": ["**加粗** 与 `代码` 混排"]},
            {"type": "timeline", "kicker": "T", "title": "时间线", "steps": [
                {"phase": "P1", "title": "第一步", "desc": "d"},
                {"phase": "P2", "title": "第二步", "desc": "d"},
                {"phase": "P3", "title": "第三步", "desc": "d"}]},
            {"type": "quote", "kicker": "Q", "title": "金句",
             "quote": "测试是工程审美的底线。", "attribution": "cardpress",
             "takeaways": ["要点一", "要点二"]},
            {"type": "checklist", "kicker": "CL", "title": "清单", "items": [
                {"text": "检查一", "done": True}, {"text": "检查二"},
                {"text": "检查三"}],
             "cta": "立即行动", "cta_sub": "sub"},
        ],
    }


EXPECTED = {
    "3:4": (1242, 1660),
    "16:9": (1600, 900),
    "9:16": (1080, 1920),
}


def main():
    print("cardpress self-test")
    browser = render_cards.detect_browser()
    if not browser:
        print("FATAL: no Chrome-family browser detected — cannot render")
        return 1
    print(f"browser: {browser}\n")

    tmp = tempfile.mkdtemp(prefix="cardpress_test_")
    failures = 0

    # ---- test 1: all 6 themes x all 8 types at 3:4 ----
    print("1. themes × layouts (3:4)")
    for theme in sorted(render_cards.THEMES):
        spec = build_deck_all_types(theme, "3:4")
        outdir = os.path.join(tmp, f"t_{theme}")
        res, warns, errs = render_cards.render_deck(spec, outdir, browser)
        ok = not errs and len(res) == 8
        dims_ok = all(png_dims(r["file"]) == EXPECTED["3:4"] for r in res)
        sizes_ok = all(r["bytes"] > 20000 for r in res)
        if not check(f"theme {theme}: 8 slides rendered, no errors", ok, str(errs) if errs else ""):
            failures += 1
        if not check(f"theme {theme}: all PNGs exactly 1242x1660", dims_ok):
            failures += 1
        if not check(f"theme {theme}: all PNGs > 20KB (non-blank)", sizes_ok):
            failures += 1
        if warns:
            print(f"      note: warnings: {warns}")

    # ---- test 2: all 4 ratios ----
    print("\n2. aspect ratios")
    for ratio, (w, h) in [("3:4", EXPECTED["3:4"]), ("16:9", EXPECTED["16:9"]), ("9:16", EXPECTED["9:16"])]:
        spec = build_deck_all_types("swiss", ratio)
        spec["cards"] = spec["cards"][:3]
        outdir = os.path.join(tmp, f"r_{ratio.replace(':', '_')}")
        res, warns, errs = render_cards.render_deck(spec, outdir, browser)
        dims_ok = bool(res) and all(png_dims(r["file"]) == (w, h) for r in res)
        if not check(f"ratio {ratio}: PNGs exactly {w}x{h}", dims_ok and not errs):
            failures += 1
    # long ratio: height must be auto (>1080 wide, height matches content, no huge trailing blank)
    spec = build_deck_all_types("editorial", "long")
    spec["cards"] = spec["cards"][:4]
    outdir = os.path.join(tmp, "r_long")
    res, warns, errs = render_cards.render_deck(spec, outdir, browser)
    if res:
        dims = png_dims(res[0]["file"])
        ok = dims and dims[0] == 1080 and dims[1] > 1500 and not errs
        if not check(f"ratio long: width 1080, auto height {dims[1] if dims else '?'}px", ok):
            failures += 1
    else:
        check("ratio long: rendered", False, "no output")
        failures += 1

    # ---- test 3: smart pagination ----
    print("\n3. smart pagination")
    big_items = [{"title": f"条目{i}", "desc": "x" * 30} for i in range(1, 13)]
    spec = {"title": "split test", "theme": "swiss", "ratio": "3:4",
            "cards": [{"type": "bullets", "title": "长列表", "items": big_items}]}
    outdir = os.path.join(tmp, "split")
    res, warns, errs = render_cards.render_deck(spec, outdir, browser)
    split_ok = len(res) >= 2 and any("auto-split" in w for w in warns)
    if not check("12-item bullets auto-split into multiple slides", split_ok, f"{len(res)} slides"):
        failures += 1

    # ---- test 4: overflow warning ----
    print("\n4. overflow detection")
    huge = "溢出检测" * 200
    spec = {"title": "overflow", "theme": "swiss", "ratio": "3:4",
            "cards": [{"type": "text", "title": "超长", "paragraphs": [huge, huge]}]}
    outdir = os.path.join(tmp, "overflow")
    res, warns, errs = render_cards.render_deck(spec, outdir, browser)
    ow = any("overflow" in w for w in warns)
    if not check("impossible content triggers overflow warning", ow, str(warns[:1])):
        failures += 1

    # ---- test 5: markdown conversion ----
    print("\n5. markdown → spec")
    md = """# 测试文档标题

这是一个副标题说明文字。

## 核心要点

- 排版准确: 文本由代码渲染
- 主题统一: 六套杂志级主题
- 零依赖: 纯标准库实现

## 数据说话

- 98% 渲染成功率
- 4.2s 单张耗时
- 0 外部依赖

## 代码示例

```python
def render():
    return "ok"
```

## 行动清单

- [ ] 第一步先做这个
- [x] 已完成的事项

---

## 金句时间

> 确定性是规模化的前提。—— 某工程师
"""
    spec = md_to_spec.convert(md)
    types = [c["type"] for c in spec["cards"]]
    need = {"cover", "bullets", "code", "checklist", "quote"}
    conv_ok = need.issubset(set(types))
    if not check("markdown chunks inferred: " + ",".join(types[:8]), conv_ok):
        failures += 1
    verr = render_cards.validate_spec(spec)
    if not check("converted spec passes validation", not verr, str(verr)):
        failures += 1
    outdir = os.path.join(tmp, "mdrender")
    res, warns, errs = render_cards.render_deck(spec, outdir, browser)
    if not check("markdown-derived deck renders without errors", not errs and len(res) >= 5):
        failures += 1

    # ---- test 6: syntax highlighting ----
    print("\n6. syntax highlighting")
    hl = render_cards.highlight_code("def f(x):\n    return 's'  # c\nn = 42", "python")
    hl_ok = 'tok-k' in hl and 'tok-s' in hl and 'tok-c' in hl and 'tok-n' in hl
    if not check("python highlighting emits keyword/string/comment/number spans", hl_ok):
        failures += 1
    hl2 = render_cards.highlight_code("const x = `tpl`;\n// comment\nfunction go() {}", "javascript")
    if not check("javascript highlighting works", 'tok-k' in hl2 and 'tok-c' in hl2):
        failures += 1
    hl3 = render_cards.highlight_code('{"a": 1, "b": true}', "json")
    if not check("json highlighting works", 'tok-n' in hl3):
        failures += 1

    # ---- test 7: spec validation rejects bad input ----
    print("\n7. validation")
    bad = render_cards.validate_spec({"theme": "nope", "cards": [{"type": "alien"}]})
    if not check("invalid theme+type rejected", len(bad) >= 2):
        failures += 1
    empty = render_cards.validate_spec({"cards": []})
    if not check("empty cards rejected", len(empty) >= 1):
        failures += 1

    shutil.rmtree(tmp, ignore_errors=True)
    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print(f"\n{'=' * 48}\n  {passed}/{total} checks passed")
    if failures:
        print("  SELF-TEST FAILED")
        return 1
    print("  ALL TESTS PASSED ✓")
    return 0


if __name__ == "__main__":
    sys.exit(main())
