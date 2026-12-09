#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
md_to_spec — convert a clean Markdown document into a cardpress JSON deck spec.

Slide splitting:
  1. Explicit `---` (or `***`) horizontal-rule lines split slides.
  2. Otherwise every H2 (`##`) starts a new slide; H1 (`#`) becomes the cover.

Card type inference per slide chunk:
  ``` fenced code           → code
  > blockquote              → quote
  table with 2 columns      → compare (left = col 1 rows, right = col 2 rows)
  lines like "99% xxx"      → kpi (2–4 big-number rows)
  "- [ ] / - [x]"           → checklist
  "1. 2. 3." ordered list   → timeline (if items have phases) else bullets
  "- item" unordered list   → bullets
  plain paragraphs          → text

Usage:
    python3 md_to_spec.py input.md [-o output.json] [--theme crisp] [--ratio 3:4]
    python3 md_to_spec.py input.md --render            # convert + render in one go
"""
import argparse
import json
import os
import re
import sys


def slug_text(s):
    return re.sub(r"\s+", " ", str(s)).strip()


def strip_md_inline(s):
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"`([^`]+)`", r"\1", s)
    s = re.sub(r"\[(.+?)\]\(.+?\)", r"\1", s)
    s = re.sub(r"^[-*+]\s+", "", s)
    return slug_text(s)


def _split_h2(lines):
    """Split a line list at every H2 boundary."""
    chunks, cur = [], []
    for ln in lines:
        if re.match(r"^##\s+", ln) and any(x.strip() for x in cur):
            chunks.append(cur)
            cur = [ln]
        else:
            cur.append(ln)
    if any(x.strip() for x in cur):
        chunks.append(cur)
    return chunks


def split_slides(md):
    """Split markdown into slide chunks.
    `---`/`***` horizontal rules are hard slide breaks; every H2 also starts a
    new slide within a hard-broken section."""
    lines = md.replace("\r\n", "\n").split("\n")
    has_hr = any(re.match(r"^\s*(-{3,}|\*{3,})\s*$", ln) for ln in lines)
    if has_hr:
        sections, cur = [], []
        for ln in lines:
            if re.match(r"^\s*(-{3,}|\*{3,})\s*$", ln):
                if any(x.strip() for x in cur):
                    sections.append(cur)
                cur = []
            else:
                cur.append(ln)
        if any(x.strip() for x in cur):
            sections.append(cur)
        chunks = []
        for sec in sections:
            chunks.extend(_split_h2(sec))
        return chunks
    return _split_h2(lines)


def parse_chunk(lines):
    """Parse one slide chunk into a card dict."""
    text = "\n".join(lines)
    title = ""
    body_lines = []
    for ln in lines:
        m = re.match(r"^#{1,3}\s+(.+)$", ln)
        if m and not title:
            title = strip_md_inline(m.group(1))
            continue
        body_lines.append(ln)
    body = "\n".join(body_lines).strip("\n")

    # fenced code block
    m = re.search(r"```(\w*)\n(.*?)```", body, re.S)
    if m:
        lang = m.group(1) or "bash"
        code = m.group(2).strip("\n")
        notes = [strip_md_inline(x) for x in re.findall(r"^[-*]\s+(.+)$", body[m.end():], re.M)][:4]
        card = {"type": "code", "title": title, "lang": lang, "code": code}
        if notes:
            card["notes"] = notes
        return card

    # blockquote
    bq = re.findall(r"^>\s*(.+)$", body, re.M)
    if bq:
        quote = " ".join(strip_md_inline(x) for x in bq if x.strip())
        attr = ""
        am = re.search(r"——\s*(.+)$|—\s*(.+)$|--\s*(.+)$", quote)
        if am:
            quote = quote[:am.start()].strip()
            attr = next(g for g in am.groups() if g)
        card = {"type": "quote", "title": title or "金句", "quote": quote}
        if attr:
            card["attribution"] = attr
        return card

    # markdown table → compare
    rows = [ln for ln in body_lines if ln.strip().startswith("|") and ln.strip().endswith("|")]
    if len(rows) >= 3:
        def cells(r):
            return [strip_md_inline(c) for c in r.strip().strip("|").split("|")]
        head = cells(rows[0])
        data = [cells(r) for r in rows[2:] if "---" not in r]
        if len(head) >= 2 and data:
            left_pts = [r[0] for r in data if len(r) > 0 and r[0]][:6]
            right_pts = [r[1] for r in data if len(r) > 1 and r[1]][:6]
            return {"type": "compare", "title": title or "对比",
                    "left": {"title": head[0], "points": left_pts},
                    "right": {"title": head[1], "points": right_pts}}

    # checklist
    chk = re.findall(r"^[-*]\s+\[( |x|X)\]\s+(.+)$", body, re.M)
    if chk:
        return {"type": "checklist", "title": title or "行动清单",
                "items": [{"text": strip_md_inline(t), "done": mark.lower() == "x"} for mark, t in chk]}

    # unordered bullets
    bl = re.findall(r"^[-*]\s+(?!\[)(.+)$", body, re.M)
    # kpi detection: bullet lines starting with a number/percent
    kpi_rows = []
    for item in bl:
        item = strip_md_inline(item)
        km = re.match(r"^([+\-]?\d[\d.,]*\s*[%x倍+]?)\s*[:：]?\s*(.{2,30})$", item)
        if km:
            kpi_rows.append({"value": km.group(1), "label": km.group(2)})
    if kpi_rows and len(kpi_rows) >= max(2, len(bl) - 1):
        return {"type": "kpi", "title": title or "关键指标", "stats": kpi_rows[:4]}

    if bl:
        items = []
        for item in bl[:8]:
            item = strip_md_inline(item)
            tm = re.match(r"^(.{2,24}?)[:：]\s*(.+)$", item)
            if tm:
                items.append({"title": tm.group(1), "desc": tm.group(2)})
            else:
                items.append({"title": item})
        return {"type": "bullets", "title": title or "要点", "items": items}

    # ordered list → timeline
    ol = re.findall(r"^\d+[.、]\s+(.+)$", body, re.M)
    if ol:
        steps = []
        for item in ol[:6]:
            item = strip_md_inline(item)
            tm = re.match(r"^(.{2,24}?)[:：]\s*(.+)$", item)
            if tm:
                steps.append({"title": tm.group(1), "desc": tm.group(2)})
            else:
                steps.append({"title": item})
        return {"type": "timeline", "title": title or "步骤", "steps": steps}

    # plain paragraphs
    paras = [strip_md_inline(p) for p in re.split(r"\n\s*\n", body) if p.strip()]
    paras = [p for p in paras if p][:5]
    card = {"type": "text", "paragraphs": paras or [""]}
    if title:
        card["title"] = title
    return card


def convert(md, theme=None, ratio=None, title=None):
    chunks = split_slides(md)
    cards = []
    deck_title = title or ""
    cover_done = False
    for i, chunk in enumerate(chunks):
        h1 = None
        for ln in chunk:
            m = re.match(r"^#\s+(.+)$", ln)
            if m:
                h1 = strip_md_inline(m.group(1))
                break
        if i == 0 and (h1 or len(chunks) > 1):
            # first chunk becomes cover
            ttl = h1 or deck_title or "未命名"
            sub = ""
            for ln in chunk:
                if not ln.strip().startswith("#") and ln.strip():
                    sub = strip_md_inline(ln)
                    break
            cards.append({"type": "cover", "eyebrow": "CARDPRESS", "title": ttl, "subtitle": sub})
            if not deck_title:
                deck_title = ttl
            cover_done = True
            # remaining content in first chunk also becomes a slide if substantial
            rest = [ln for ln in chunk if not re.match(r"^#\s+", ln)]
            if sum(len(x.strip()) for x in rest) > 80:
                cards.append(parse_chunk(rest))
            continue
        cards.append(parse_chunk(chunk))
    if not cover_done and cards and cards[0].get("type") != "cover":
        cards.insert(0, {"type": "cover", "eyebrow": "CARDPRESS",
                         "title": deck_title or "未命名", "subtitle": ""})
    spec = {"title": deck_title or "cardpress deck", "theme": theme or "swiss",
            "ratio": ratio or "3:4", "cards": cards}
    return spec


def main(argv=None):
    ap = argparse.ArgumentParser(prog="md_to_spec", description="Markdown → cardpress JSON deck spec")
    ap.add_argument("input", help="markdown file")
    ap.add_argument("-o", "--output", help="output JSON path (default: stdout)")
    ap.add_argument("--theme", default=None)
    ap.add_argument("--ratio", default=None)
    ap.add_argument("--title", default=None)
    ap.add_argument("--render", action="store_true", help="render immediately with render_cards.py")
    ap.add_argument("--outdir", default=None, help="render output dir (with --render)")
    args = ap.parse_args(argv)

    with open(args.input, "r", encoding="utf-8") as f:
        md = f.read()
    spec = convert(md, theme=args.theme, ratio=args.ratio, title=args.title)
    text = json.dumps(spec, ensure_ascii=False, indent=2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(text + "\n")
        print(f"spec written: {args.output} ({len(spec['cards'])} cards)")
    else:
        print(text)

    if args.render:
        here = os.path.dirname(os.path.abspath(__file__))
        tmp = args.output or (args.input + ".cardpress.json")
        if not args.output:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(text + "\n")
        import render_cards
        sys.argv = ["render_cards", tmp] + (["--outdir", args.outdir] if args.outdir else [])
        return render_cards.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
