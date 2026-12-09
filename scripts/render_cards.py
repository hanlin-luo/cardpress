#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cardpress — deterministic HTML→PNG editorial card & carousel rendering engine.

Pure Python 3 stdlib. Zero pip installs. Zero network calls.
Auto-detects a local Chrome-family browser and renders crisp 2x Retina PNGs
with exact pixel dimensions, overflow detection, smart pagination,
CJK-aware typography, built-in syntax highlighting and pure-SVG mini-charts.

Usage:
    python3 render_cards.py deck.json --outdir out
    python3 render_cards.py deck.md  --outdir out --theme crisp --ratio 3:4
    python3 render_cards.py deck.json --theme keynote --ratio long --scale 2

Exit codes: 0 success (warnings possible), 1 fatal error, 2 spec validation error.
"""
import argparse
import concurrent.futures
import html
import json
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
import unicodedata

VERSION = "1.0.0"

# ----------------------------------------------------------------------------
# Aspect ratios: css viewport size; output pixels = css * scale
# ----------------------------------------------------------------------------
RATIOS = {
    "3:4":  (621, 830),    # 小红书 — x2 → 1242x1660 exactly
    "16:9": (800, 450),    # X / Twitter — x2 → 1600x900
    "9:16": (540, 960),    # 抖音 / 手机竖屏 — x2 → 1080x1920
    "long": (540, None),   # 微信公众号长图 — 1080px wide, auto height
}

# ----------------------------------------------------------------------------
# Themes — museum-grade editorial design tokens
# ----------------------------------------------------------------------------
THEMES = {
    "swiss": {
        "name": "Swiss Editorial Magazine",
        "bg": "#F7F6F2", "ink": "#141413", "muted": "#6E6A61",
        "accent": "#D9381E", "accent2": "#C9C4B8", "onaccent": "#FFFFFF", "hairline": "#141413",
        "card": "#FFFFFF", "card_edge": "#141413",
        "pill_bg": "#D9381E", "pill_fg": "#FFFFFF",
        "quote_fg": "#D9381E", "link": "#D9381E",
        "good": "#1E7A3C", "bad": "#D9381E",
        "display": "sans", "cover_deco": "grid",
        "num_badge": True, "radius": 0, "shadow": "none",
    },
    "keynote": {
        "name": "Apple Keynote Dark",
        "bg": "#0B0D12", "ink": "#F2F5FA", "muted": "#8B93A7",
        "accent": "#10B981", "accent2": "#22D3EE", "onaccent": "#04241A", "hairline": "#232A3B",
        "card": "#151922", "card_edge": "#232A3B",
        "pill_bg": "#10B981", "pill_fg": "#062018",
        "quote_fg": "#22D3EE", "link": "#22D3EE",
        "good": "#10B981", "bad": "#F87171",
        "display": "sans", "cover_deco": "glow",
        "num_badge": False, "radius": 18, "shadow": "soft",
    },
    "editorial": {
        "name": "Warm Literary Print",
        "bg": "#FBF8F1", "ink": "#26241F", "muted": "#7C766B",
        "accent": "#1B4332", "accent2": "#B08968", "onaccent": "#FBF8F1", "hairline": "#D8CFBB",
        "card": "#FFFFFF", "card_edge": "#E4DCC9",
        "pill_bg": "#1B4332", "pill_fg": "#FBF8F1",
        "quote_fg": "#B08968", "link": "#1B4332",
        "good": "#1B4332", "bad": "#B0492F",
        "display": "serif", "cover_deco": "frame",
        "num_badge": False, "radius": 4, "shadow": "none",
    },
    "terminal": {
        "name": "Hacker / Dev Minimal",
        "bg": "#0D1117", "ink": "#E6EDF3", "muted": "#7D8590",
        "accent": "#3FB950", "accent2": "#D29922", "onaccent": "#05210B", "hairline": "#21262D",
        "card": "#161B22", "card_edge": "#30363D",
        "pill_bg": "#21262D", "pill_fg": "#3FB950",
        "quote_fg": "#3FB950", "link": "#58A6FF",
        "good": "#3FB950", "bad": "#F85149",
        "display": "mono", "cover_deco": "scan",
        "num_badge": False, "radius": 8, "shadow": "none",
    },
    "crisp": {
        "name": "Xiaohongshu High-CTR Crisp",
        "bg": "#FFFFFF", "ink": "#1A1A1A", "muted": "#8A8A8A",
        "accent": "#FF5722", "accent2": "#FFE9E1", "onaccent": "#FFFFFF", "hairline": "#F0E6E2",
        "card": "#FFF8F5", "card_edge": "#FFE0D4",
        "pill_bg": "#FF5722", "pill_fg": "#FFFFFF",
        "quote_fg": "#FF5722", "link": "#FF5722",
        "good": "#18A058", "bad": "#FF5722",
        "display": "sans", "cover_deco": "blob",
        "num_badge": False, "radius": 16, "shadow": "soft",
    },
    "exec": {
        "name": "McKinsey / Executive Deck",
        "bg": "#FFFFFF", "ink": "#0F172A", "muted": "#64748B",
        "accent": "#1E5AA8", "accent2": "#EFF6FF", "onaccent": "#FFFFFF", "hairline": "#E2E8F0",
        "card": "#F8FAFC", "card_edge": "#E2E8F0",
        "pill_bg": "#0F172A", "pill_fg": "#FFFFFF",
        "quote_fg": "#1E5AA8", "link": "#1E5AA8",
        "good": "#0E7C5A", "bad": "#C2410C",
        "display": "sans", "cover_deco": "navy",
        "num_badge": True, "radius": 6, "shadow": "none",
    },
}

FONT_STACKS = {
    "sans": "-apple-system,'PingFang SC','Hiragino Sans GB','Microsoft YaHei','Noto Sans CJK SC','Source Han Sans SC','Helvetica Neue',Arial,sans-serif",
    "serif": "'Songti SC','Noto Serif CJK SC','Source Han Serif SC',Georgia,'Times New Roman',serif",
    "mono": "'SF Mono',Menlo,'JetBrains Mono',Consolas,'Courier New',monospace",
}

# ----------------------------------------------------------------------------
# Utilities
# ----------------------------------------------------------------------------
def esc(s):
    return html.escape(str(s), quote=True)


def rich(s):
    """Minimal inline markup: **bold**, `code`. Everything else is escaped."""
    out = esc(s)
    out = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"`([^`]+)`", r'<code style="font-family:var(--mono);font-size:0.88em;background:var(--accent2);padding:1px 6px;border-radius:4px">\1</code>', out)
    return out


def cjk_units(text):
    """Approximate display width in em units, calibrated against measured
    PingFang/Helvetica bold glyph widths: CJK ~0.99em, latin upper/digit ~0.66em,
    latin lower ~0.52em, space ~0.28em, ascii punctuation ~0.35em."""
    total = 0.0
    for ch in str(text):
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            total += 1.0
        elif ch == " ":
            total += 0.28
        elif ch.isascii() and (ch.isupper() or ch.isdigit()):
            total += 0.66
        elif ch.isascii() and ch.isalnum():
            total += 0.52
        else:
            total += 0.35
    return total


def fit_size(text, base, width_px, min_size, width_factor=1.0):
    """Shrink a font size so `text` occupies at most ~2 lines within width_px.
    width_factor compensates for wider fonts (monospace display ~1.14)."""
    units = max(cjk_units(text), 1.0) * width_factor
    size = float(base)
    while size > min_size and units * size > width_px * 2.0:
        size -= 2
    return size


def balance_cjk_title(text, font_px, width_px, width_factor=1.0):
    """Insert a line break into a CJK-heavy title so lines are width-balanced.
    Hard constraints: never inside latin words, no orphan line < 3.5 units,
    prefer punctuation/space boundaries. Exhaustive position search."""
    max_units = width_px / max(font_px * 1.06, 1)
    total = cjk_units(text) * width_factor
    if total <= max_units:
        return [text]

    def is_cjk(ch):
        return unicodedata.east_asian_width(ch) in ("W", "F")

    # candidate break positions: break AFTER index i (line1 = text[:i+1])
    cands = []
    acc = 0.0
    for i, ch in enumerate(text):
        if is_cjk(ch):
            acc += 1.0
        elif ch == " ":
            acc += 0.28
        elif ch.isascii() and (ch.isupper() or ch.isdigit()):
            acc += 0.66
        elif ch.isascii() and ch.isalnum():
            acc += 0.52
        else:
            acc += 0.35
        if i >= len(text) - 1:
            break
        nxt = text[i + 1]
        # never break inside a latin word/number
        if ch.isascii() and ch.isalnum() and nxt.isascii() and nxt.isalnum():
            continue
        cands.append((i, acc * width_factor))

    if not cands:
        return [text]

    best, best_score = None, -1e9
    for i, left_w in cands:
        right_w = total - left_w

        if left_w > max_units * 1.02 or right_w > max_units * 1.02:
            continue
        if min(left_w, right_w) < 3.5:
            continue
        score = -abs(left_w - right_w)
        ch = text[i]
        nxt = text[i + 1]
        if ch in "，。、：:；;—-·":
            score += max_units * 0.6
        if ch == " " or nxt == " ":
            score += max_units * 0.25
        if ch.isascii() and ch.isalnum() and not nxt.isascii():
            score += max_units * 0.1
        if score > best_score:
            best_score, best = score, i
    if best is not None:
        line1 = text[:best + 1].strip()
        line2 = text[best + 1:].strip()
        if line1 and line2:
            return [line1, line2]
    return [text]


def read_png_size(path):
    """Read PNG pixel dimensions from the IHDR chunk. Returns (w, h) or None."""
    try:
        with open(path, "rb") as f:
            sig = f.read(8)
            if sig != b"\x89PNG\r\n\x1a\n":
                return None
            length = struct.unpack(">I", f.read(4))[0]
            if f.read(4) != b"IHDR":
                return None
            w, h = struct.unpack(">II", f.read(length)[:8])
            return w, h
    except (OSError, struct.error):
        return None


# ----------------------------------------------------------------------------
# Browser detection
# ----------------------------------------------------------------------------
def detect_browser():
    env = os.environ.get("CARDPRESS_CHROME")
    if env and os.path.exists(env):
        return env
    candidates = []
    if sys.platform == "darwin":
        candidates += [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
            "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Arc.app/Contents/MacOS/Arc",
            "/Applications/ego lite.app/Contents/MacOS/ego lite",
        ]
    elif sys.platform.startswith("linux"):
        candidates += ["/usr/bin/google-chrome", "/usr/bin/google-chrome-stable",
                       "/usr/bin/chromium", "/usr/bin/chromium-browser",
                       "/snap/bin/chromium", "/usr/bin/brave-browser",
                       "/usr/bin/microsoft-edge"]
    elif sys.platform.startswith("win"):
        pf = os.environ.get("PROGRAMFILES", r"C:\Program Files")
        pf86 = os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
        la = os.environ.get("LOCALAPPDATA", "")
        candidates += [
            os.path.join(pf, "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(pf86, "Google", "Chrome", "Application", "chrome.exe"),
            os.path.join(pf86, "Microsoft", "Edge", "Application", "msedge.exe"),
            os.path.join(pf, "Microsoft", "Edge", "Application", "msedge.exe"),
            os.path.join(la, "Google", "Chrome", "Application", "chrome.exe"),
        ]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return None


def chrome_run(browser, args, timeout=60):
    cmd = [browser, "--headless=new", "--disable-gpu", "--no-sandbox",
           "--hide-scrollbars", "--disable-extensions", "--disable-sync",
           "--force-device-scale-factor=2", "--force-color-profile=srgb",
           "--disable-dev-shm-usage"] + args
    try:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=timeout)
        return proc.returncode, proc.stdout.decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return -1, ""
    except OSError as e:
        return -2, str(e)


# ----------------------------------------------------------------------------
# Syntax highlighting — zero-dependency, line-oriented with string-state
# ----------------------------------------------------------------------------
LANG_KEYWORDS = {
    "python": ("and as assert async await break class continue def del elif else except "
               "finally for from global if import in is lambda nonlocal not or pass raise "
               "return try while with yield True False None self print len range str int "
               "float list dict set tuple type isinstance enumerate zip open super"),
    "python3": None,
    "py": None,
    "javascript": ("async await break case catch class const continue debugger default delete "
                   "do else export extends finally for function if import in instanceof let "
                   "new of return super switch this throw try typeof var void while with yield "
                   "true false null undefined console require module process"),
    "js": None, "typescript": None, "ts": None,
    "json": "true false null",
    "bash": ("if then else elif fi for while do done case esac function in echo cd ls cat grep "
             "sed awk export local return exit source sudo apt pip python3 curl wget mkdir rm cp mv"),
    "sh": None, "shell": None, "zsh": None,
}
for _a, _b in [("python3", "python"), ("py", "python"), ("js", "javascript"),
               ("ts", "javascript"), ("typescript", "javascript"),
               ("sh", "bash"), ("shell", "bash"), ("zsh", "bash")]:
    LANG_KEYWORDS[_a] = LANG_KEYWORDS[_b]

TOKEN_CSS = {
    "k": "tok-k", "s": "tok-s", "c": "tok-c", "n": "tok-n", "f": "tok-f", "p": "tok-p",
}


def _word_re(words):
    return re.compile(r"\b(" + "|".join(words.split()) + r")\b")


KEYWORD_RES = {lang: _word_re(words) for lang, words in LANG_KEYWORDS.items()}


def highlight_line(line, lang, state):
    """Highlight one line. state = {'instr': None|quotechar} for multiline strings."""
    out = []
    i, n = 0, len(line)
    kw = KEYWORD_RES.get(lang)
    triple = lang in ("python", "python3", "py")
    comment_chars = "#" if lang in ("python", "python3", "py", "bash", "sh", "shell", "zsh", "json") else "//"
    while i < n:
        if state.get("instr"):
            q = state["instr"]
            end = line.find(q, i)
            if end == -1:
                out.append(('<span class="tok-s">', esc(line[i:])))
                i = n
            else:
                out.append(('<span class="tok-s">', esc(line[i:end + len(q)])))
                i = end + len(q)
                state["instr"] = None
            continue
        ch = line[i]
        # comments
        if line.startswith(comment_chars, i) and (comment_chars == "#" or line.startswith("//", i)):
            if comment_chars == "#" and line[i] == "#" or comment_chars == "//":
                out.append(('<span class="tok-c">', esc(line[i:])))
                break
        # strings
        if triple and line.startswith('"""', i) or triple and line.startswith("'''", i):
            q = line[i:i + 3]
            end = line.find(q, i + 3)
            if end == -1:
                out.append(('<span class="tok-s">', esc(line[i:])))
                state["instr"] = q
                break
            out.append(('<span class="tok-s">', esc(line[i:end + 3])))
            i = end + 3
            continue
        if ch in "\"'`":
            j = i + 1
            while j < n:
                if line[j] == "\\":
                    j += 2
                    continue
                if line[j] == ch:
                    break
                j += 1
            j = min(j + 1, n)
            out.append(('<span class="tok-s">', esc(line[i:j])))
            i = j
            continue
        # numbers
        m = re.match(r"\d[\d_]*\.?\d*(?:[eE][+-]?\d+)?\b", line[i:])
        if m and (i == 0 or not (line[i - 1].isalnum() or line[i - 1] == "_")):
            out.append(('<span class="tok-n">', esc(m.group(0))))
            i += len(m.group(0))
            continue
        # words: keyword / function-call / plain
        m = re.match(r"[A-Za-z_][A-Za-z0-9_]*", line[i:])
        if m:
            word = m.group(0)
            rest = line[i + len(word):]
            if kw and kw.search("\b" + word + "\b"):
                out.append(('<span class="tok-k">', esc(word)))
            elif re.match(r"\s*\(", rest):
                out.append(('<span class="tok-f">', esc(word)))
            else:
                out.append((None, esc(word)))
            i += len(word)
            continue
        # punctuation
        if ch in "()[]{}=<>+-*/%&|^~!?:;,.@":
            out.append(('<span class="tok-p">', esc(ch)))
        else:
            out.append((None, esc(ch)))
        i += 1
    html_parts = []
    for cls, txt in out:
        if cls and txt:
            html_parts.append(cls + txt + "</span>")
        elif txt:
            html_parts.append(txt)
    return "".join(html_parts)


def highlight_code(code, lang):
    lang = (lang or "").lower() or "bash"
    if lang not in LANG_KEYWORDS:
        lang = "python"
    state = {"instr": None}
    lines = []
    for line in code.rstrip("\n").split("\n"):
        lines.append(highlight_line(line, lang, state))
    return "\n".join(lines)


# ----------------------------------------------------------------------------
# Pure-SVG mini charts
# ----------------------------------------------------------------------------
def svg_bar_chart(items, accent, accent2, width=480, row_h=52, max_items=5):
    """items: [{'label','value','display'}] horizontal bar chart."""
    items = (items or [])[:max_items]
    if not items:
        return ""
    maxv = max(abs(float(it.get("value", 0) or 0)) for it in items) or 1
    label_w, val_w = 132, 92
    bar_w = width - label_w - val_w - 16
    h = row_h * len(items) + 6
    rows = []
    for idx, it in enumerate(items):
        y = idx * row_h + 4
        frac = min(abs(float(it.get("value", 0) or 0)) / maxv, 1.0)
        w = max(int(bar_w * frac), 6)
        color = it.get("color") or (accent if idx == 0 else accent2)
        rows.append(
            f'<text x="0" y="{y + 26}" class="chart-label">{esc(it.get("label", ""))}</text>'
            f'<rect x="{label_w}" y="{y + 6}" width="{bar_w}" height="26" rx="4" fill="{accent2}" opacity="0.28"/>'
            f'<rect x="{label_w}" y="{y + 6}" width="{w}" height="26" rx="4" fill="{color}"/>'
            f'<text x="{label_w + bar_w + 12}" y="{y + 27}" class="chart-value">{esc(it.get("display", str(it.get("value", ""))))}</text>'
        )
    return (f'<svg class="chart" width="{width}" height="{h}" viewBox="0 0 {width} {h}" '
            f'xmlns="http://www.w3.org/2000/svg">' + "".join(rows) + "</svg>")


def svg_progress_chart(items, accent, accent2, width=480, row_h=58, max_items=5):
    """items: [{'label','pct'(0-100),'display'}] progress-bar chart."""
    items = (items or [])[:max_items]
    if not items:
        return ""
    h = row_h * len(items) + 4
    rows = []
    for idx, it in enumerate(items):
        y = idx * row_h
        pct = max(0.0, min(100.0, float(it.get("pct", 0) or 0)))
        bw = int(width * pct / 100.0)
        color = it.get("color") or accent
        rows.append(
            f'<text x="0" y="{y + 18}" class="chart-label">{esc(it.get("label", ""))}'
            f'<tspan class="chart-inline-val" x="{width}" text-anchor="end">{esc(it.get("display", str(int(pct)) + "%"))}</tspan></text>'
            f'<rect x="0" y="{y + 28}" width="{width}" height="14" rx="7" fill="{accent2}" opacity="0.35"/>'
            f'<rect x="0" y="{y + 28}" width="{max(bw, 14)}" height="14" rx="7" fill="{color}"/>'
        )
    return (f'<svg class="chart" width="{width}" height="{h}" viewBox="0 0 {width} {h}" '
            f'xmlns="http://www.w3.org/2000/svg">' + "".join(rows) + "</svg>")


# ----------------------------------------------------------------------------
# Cover decorations per theme
# ----------------------------------------------------------------------------
def cover_deco(kind, t, w, h):
    a, a2, hl = t["accent"], t["accent2"], t["hairline"]
    if kind == "grid":
        lines = []
        step = max(1, w // 12)
        for x in range(0, w + 1, step):
            lines.append(f'<line x1="{x}" y1="0" x2="{x}" y2="{h}" stroke="{hl}" stroke-width="0.5" opacity="0.16"/>')
        for y in range(0, h + 1, step):
            lines.append(f'<line x1="0" y1="{y}" x2="{w}" y2="{y}" stroke="{hl}" stroke-width="0.5" opacity="0.16"/>')
        lines.append(f'<rect x="{int(w*0.78)}" y="{int(h*0.055)}" width="{int(w*0.13)}" height="{int(w*0.13)}" fill="{a}" opacity="0.85"/>')
        lines.append(f'<circle cx="{int(w*0.885)}" cy="{int(h*0.295)}" r="{int(w*0.04)}" fill="none" stroke="{a}" stroke-width="2"/>')
        return f'<svg class="deco" width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">' + "".join(lines) + "</svg>"
    if kind == "glow":
        return (f'<svg class="deco" width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">'
                f'<defs><radialGradient id="g1" cx="0.85" cy="0.1" r="0.9">'
                f'<stop offset="0%" stop-color="{a}" stop-opacity="0.15"/><stop offset="100%" stop-color="{a}" stop-opacity="0"/></radialGradient>'
                f'<radialGradient id="g2" cx="0.1" cy="0.95" r="0.9">'
                f'<stop offset="0%" stop-color="{a2}" stop-opacity="0.10"/><stop offset="100%" stop-color="{a2}" stop-opacity="0"/></radialGradient></defs>'
                f'<rect width="{w}" height="{h}" fill="url(#g1)"/><rect width="{w}" height="{h}" fill="url(#g2)"/></svg>')
    if kind == "frame":
        m = int(w * 0.028)
        return (f'<svg class="deco" width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">'
                f'<rect x="{m}" y="{m}" width="{w - 2*m}" height="{h - 2*m}" fill="none" stroke="{a2}" stroke-width="1.5" opacity="0.85"/>'
                f'<rect x="{m + 8}" y="{m + 8}" width="{w - 2*m - 16}" height="{h - 2*m - 16}" fill="none" stroke="{a2}" stroke-width="0.75" opacity="0.5"/></svg>')
    if kind == "scan":
        rows = []
        for y in range(0, h, 7):
            rows.append(f'<line x1="0" y1="{y}" x2="{w}" y2="{y}" stroke="{a}" stroke-width="0.5" opacity="0.05"/>')
        rows.append(f'<text x="{w - 24}" y="{int(h*0.16)}" text-anchor="end" class="deco-ascii" fill="{a}" opacity="0.5">{"{ }"}</text>')
        return f'<svg class="deco" width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">' + "".join(rows) + "</svg>"
    if kind == "blob":
        return (f'<svg class="deco" width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">'
                f'<circle cx="{int(w*0.9)}" cy="{int(h*0.07)}" r="{int(w*0.32)}" fill="{a2}"/>'
                f'<circle cx="{int(w*0.06)}" cy="{int(h*0.94)}" r="{int(w*0.26)}" fill="{a2}"/>'
                f'<circle cx="{int(w*0.88)}" cy="{int(h*0.30)}" r="{int(w*0.045)}" fill="{a}" opacity="0.85"/></svg>')
    if kind == "navy":
        return (f'<svg class="deco" width="{w}" height="{h}" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">'
                f'<rect x="0" y="0" width="{w}" height="{h}" fill="#0F172A"/>'
                f'<circle cx="{int(w*0.94)}" cy="{int(h*0.10)}" r="{int(w*0.30)}" fill="#1E293B" opacity="0.85"/>'
                f'<circle cx="{int(w*0.10)}" cy="{int(h*0.92)}" r="{int(w*0.24)}" fill="#16233C" opacity="0.8"/>'
                f'<circle cx="{int(w*0.80)}" cy="{int(h*0.86)}" r="{int(w*0.045)}" fill="{a}" opacity="0.5"/></svg>')
    return ""


# ----------------------------------------------------------------------------
# CSS generation
# ----------------------------------------------------------------------------
BASE_CSS = """
* { margin:0; padding:0; box-sizing:border-box; }
html,body { background:var(--bg); }
body { font-family:var(--sans); color:var(--ink); -webkit-font-smoothing:antialiased;
       text-rendering:optimizeLegibility; }
.slide { position:relative; width:__W__px; height:__H__px; overflow:hidden;
         background:var(--bg); display:flex; flex-direction:column; }
.slide.longsec { height:auto; }
.deco { position:absolute; inset:0; z-index:0; pointer-events:none; }
.cover .inner > :not(.deco) { position:relative; z-index:2; }
.inner { position:relative; z-index:1; flex:1; display:flex; flex-direction:column;
         padding:__PAD__px; }
.footer { position:relative; z-index:1; display:flex; align-items:center;
          justify-content:space-between; padding:0 __PAD__px __PADB__px;
          font-size:15px; color:var(--muted); letter-spacing:0.04em; }
.footer .fnum { font-weight:700; color:var(--accent); font-variant-numeric:tabular-nums; }
.kicker { display:inline-block; font-size:16px; font-weight:700; letter-spacing:0.12em;
          color:var(--accent); text-transform:uppercase; margin-bottom:10px; }
h2.ctitle { font-family:var(--display); font-weight:800; font-size:__T2__px; line-height:1.22;
            letter-spacing:-0.01em; margin-bottom:6px; }
.lead { font-size:18px; line-height:1.65; color:var(--muted); margin-top:8px; }
.body { flex:1; display:flex; flex-direction:column;
       margin-top:calc(1vh + __GAP__px); min-height:0; }

/* ---- cover ---- */
.cover .inner { justify-content:center; padding-bottom:11vh; }
.eyebrow { display:inline-block; align-self:flex-start; background:var(--pillbg); color:var(--pillfg);
           font-size:15px; font-weight:700; letter-spacing:0.14em; padding:8px 18px;
           border-radius:__ER__px; text-transform:uppercase; margin-bottom:26px; }
h1.title { font-family:var(--display); font-weight:900; font-size:__T1__px; line-height:1.16;
           letter-spacing:-0.015em; }
.subtitle { margin-top:22px; font-size:__SUB__px; line-height:1.6; color:var(--muted);
            max-width:92%; font-weight:500; }
.cmeta { margin-top:34px; display:flex; gap:14px; align-items:center; font-size:16px;
         color:var(--muted); }
.cmeta .sep { width:26px; height:2px; background:var(--accent); display:inline-block; }
.cmeta .tag { border:1px solid var(--hairline); padding:4px 12px; border-radius:999px; font-size:14px; }
.cfoot { position:absolute; left:-46px; right:-46px; bottom:-1px; z-index:2; display:flex;
         align-items:center; justify-content:space-between;
         padding:20px 46px 26px; margin:0;
         font-size:15px; letter-spacing:0.06em; color:var(--ink);
         border-top:1px solid var(--hairline); background:var(--bg); }
.cfoot .fb { font-weight:800; color:var(--accent); letter-spacing:0.14em; text-transform:uppercase; }

/* ---- kpi ---- */
.kpis { display:grid; gap:14px; }
.kpi { background:var(--card); border:1px solid var(--cardedge); border-radius:var(--radius);
       padding:20px 18px 16px; box-shadow:var(--shadow); }
.kpi .kv { font-family:var(--display); font-weight:900; font-size:46px; line-height:1.05;
           color:var(--accent); letter-spacing:-0.02em; font-variant-numeric:tabular-nums; }
.kpi .kl { margin-top:8px; font-size:15px; font-weight:600; color:var(--ink); line-height:1.35; }
.kpi .kd { margin-top:3px; font-size:13px; color:var(--muted); }
.note { margin-top:20px; font-size:17px; line-height:1.7; color:var(--ink);
        border-left:4px solid var(--accent); padding:4px 0 4px 14px; }
.chart-wrap { margin-top:18px; }
.chart-label { font:600 15px var(--sans); fill:var(--ink); }
.chart-value { font:700 15px var(--mono); fill:var(--muted); }
.chart-inline-val { font:700 14px var(--mono); fill:var(--accent); }

/* ---- bullets ---- */
.blist { display:flex; flex-direction:column; gap:14px; }
.bitem { background:var(--card); border:1px solid var(--cardedge); border-radius:var(--radius);
         padding:15px 18px; display:flex; gap:14px; align-items:flex-start; box-shadow:var(--shadow); }
.bidx { flex:none; width:30px; height:30px; border-radius:50%; background:var(--accent);
        color:var(--onaccent); font-weight:800; font-size:15px; display:flex; align-items:center;
        justify-content:center; margin-top:2px; font-variant-numeric:tabular-nums; }
.btxt .bt { font-weight:800; font-size:18px; line-height:1.35; }
.btxt .bd { margin-top:3px; font-size:15px; line-height:1.6; color:var(--muted); }

/* ---- compare ---- */
.cmp { display:grid; grid-template-columns:1fr 1fr; gap:16px; align-items:stretch; }
.ccol { border-radius:var(--radius); border:1px solid var(--cardedge); padding:18px 18px 14px;
        background:var(--card); box-shadow:var(--shadow); }
.ccol .chead { display:flex; align-items:center; gap:8px; margin-bottom:12px; }
.badge { font-size:12px; font-weight:800; letter-spacing:0.08em; padding:3px 10px; border-radius:999px; }
.badge.no { background:color-mix(in srgb, var(--bad) 14%, transparent); color:var(--bad); }
.badge.yes { background:color-mix(in srgb, var(--good) 14%, transparent); color:var(--good); }
.ccol h3 { font-size:19px; font-weight:800; }
.clist { list-style:none; display:flex; flex-direction:column; gap:10px; }
.clist li { position:relative; padding-left:24px; font-size:15px; line-height:1.55; }
.clist li::before { position:absolute; left:0; top:1px; font-weight:800; }
.ccol.no .clist li::before { content:"\\2715"; color:var(--bad); }
.ccol.yes .clist li::before { content:"\\2713"; color:var(--good); }
.cverdict { margin-top:16px; font-size:16px; font-weight:700; color:var(--accent); }

/* ---- code ---- */
.codewin { background:var(--codebg); border:1px solid var(--codeedge); border-radius:12px;
           overflow:hidden; box-shadow:var(--shadow); }
.codewin .cbar { display:flex; align-items:center; gap:7px; padding:11px 14px;
                 background:var(--codebar); }
.codewin .dot { width:11px; height:11px; border-radius:50%; }
.codewin .ctab { margin-left:10px; font:600 12px var(--mono); color:var(--muted); }
.codewin pre { padding:16px 18px; font:500 __CODE__px/1.62 var(--mono); color:var(--codefg);
               overflow:hidden; white-space:pre-wrap; word-break:break-word; }
.tok-k { color:var(--ck); font-weight:600; } .tok-s { color:var(--cs); }
.tok-c { color:var(--cc); font-style:italic; } .tok-n { color:var(--cn); }
.tok-f { color:var(--cf); } .tok-p { color:var(--cp); }
.cnote { margin-top:16px; font-size:16px; line-height:1.65; color:var(--ink); }
.cnote b { color:var(--accent); }

/* ---- timeline ---- */
.tl { position:relative; padding-left:38px; display:flex; flex-direction:column; gap:16px; }
.tl::before { content:""; position:absolute; left:13px; top:10px; bottom:10px; width:2px;
              background:var(--hairline); }
.step { position:relative; }
.step .snum { position:absolute; left:-38px; top:0; width:28px; height:28px; border-radius:50%;
              background:var(--accent); color:var(--onaccent); font-weight:800; font-size:14px;
              display:flex; align-items:center; justify-content:center; z-index:1; }
.step .scard { background:var(--card); border:1px solid var(--cardedge); border-radius:var(--radius);
               padding:12px 16px; box-shadow:var(--shadow); }
.step .st { font-weight:800; font-size:17px; }
.step .sph { font:700 12px var(--mono); color:var(--accent); letter-spacing:0.06em;
             text-transform:uppercase; margin-bottom:2px; }
.step .sd { margin-top:2px; font-size:14.5px; line-height:1.55; color:var(--muted); }

/* ---- quote ---- */
.qwrap { flex:1; display:flex; flex-direction:column; justify-content:center;
         padding-bottom:6vh; }
.qmark { font-family:var(--display); font-size:84px; line-height:0.55; color:var(--quotefg);
         font-weight:900; }
blockquote { margin-top:18px; font-family:var(--display); font-weight:700; font-size:33px;
             line-height:1.5; letter-spacing:-0.005em; }
.qattr { margin-top:22px; font-size:16px; color:var(--muted); display:flex; align-items:center; gap:12px; }
.qattr::before { content:""; width:34px; height:2px; background:var(--accent); }
.qtakes { margin-top:26px; display:flex; flex-direction:column; gap:10px; }
.qtakes .tk { font-size:16px; line-height:1.55; padding-left:20px; position:relative; }
.qtakes .tk::before { content:""; position:absolute; left:0; top:9px; width:8px; height:8px;
                      border-radius:2px; background:var(--accent); }

/* ---- checklist ---- */
.chklist { display:flex; flex-direction:column; gap:12px; }
.chk { display:flex; gap:13px; align-items:flex-start; background:var(--card);
       border:1px solid var(--cardedge); border-radius:var(--radius); padding:13px 16px;
       box-shadow:var(--shadow); }
.chk .box { flex:none; width:22px; height:22px; border-radius:6px; border:2.5px solid var(--accent);
            margin-top:1px; position:relative; }
.chk.done .box { background:var(--accent); }
.chk.done .box::after { content:"\\2713"; position:absolute; inset:0; color:var(--onaccent);
                        font-weight:900; font-size:14px; display:flex; align-items:center; justify-content:center; }
.chk .ct { font-size:17px; font-weight:700; line-height:1.45; }
.chk .cd { font-size:14px; color:var(--muted); margin-top:2px; line-height:1.5; }
.ctabox { margin-top:20px; background:var(--accent); color:var(--onaccent); border-radius:var(--radius);
          padding:18px 22px; font-size:18px; font-weight:800; line-height:1.5; }
.ctabox small { display:block; margin-top:4px; font-weight:500; font-size:14px; opacity:0.85; }

/* ---- generic text / section ---- */
.para { font-size:18px; line-height:1.85; margin-bottom:14px; }
strong { color:var(--accent); font-weight:700; }
hr.sep { border:none; height:1px; background:var(--hairline); margin:20px 0; }
"""

# per-theme structural overrides appended after BASE_CSS
THEME_CSS = {
    "exec": (".cover h1.title { color:#F1F5F9; }\n"
             ".cover .subtitle { color:#94A3B8; }\n"
             ".cover .cmeta, .cover .cmeta .tag { color:#94A3B8; border-color:#334155; }\n"
             ".cover .cmeta .sep { background:#3B82F6; }\n"
             ".cover .cfoot { color:#94A3B8; border-top-color:#1E293B; background:#0F172A; }\n"
             ".cover .cfoot .fb { color:#3B82F6; }\n"
             ".cover .eyebrow { background:#1E5AA8; color:#FFFFFF; }\n"),
    "swiss": ".footer { border-top:1px solid var(--hairline); padding-top:12px; }\n",
    "terminal": "h1.title, h2.ctitle { letter-spacing:-0.02em; }\n",
}

# code token palettes per theme brightness
CODE_LIGHT = {"bg": "#101828", "bar": "#1D2939", "edge": "#1D2939", "fg": "#E4E7EC",
              "ck": "#7DD3FC", "cs": "#A5D6A7", "cc": "#667085", "cn": "#FDA4AF",
              "cf": "#FBCFE8", "cp": "#98A2B3"}
CODE_DARK = {"bg": "#0A0E14", "bar": "#131922", "edge": "#232A3B", "fg": "#E6EDF3",
             "ck": "#79C0FF", "cs": "#A5D6A7", "cc": "#7D8590", "cn": "#FF7B72",
             "cf": "#D2A8FF", "cp": "#8B949E"}


def build_css(theme, css_w, css_h, pad, code_fs, s=None):
    t = THEMES[theme]
    dark_bg = theme in ("keynote", "terminal")
    cpal = CODE_DARK if dark_bg else CODE_LIGHT
    u = css_w / 621.0
    radius = int(t["radius"] * u)
    shadow = ("0 10px 30px rgba(10,15,30,0.35)" if dark_bg and t["shadow"] == "soft"
              else "0 8px 24px rgba(20,20,19,0.06)" if t["shadow"] == "soft" else "none")
    display_font = {"sans": "var(--sans)", "serif": "var(--serif)", "mono": "var(--mono)"}[t["display"]]
    css = ":root{"
    css += ("--bg:%s;--ink:%s;--muted:%s;--accent:%s;--accent2:%s;--hairline:%s;--card:%s;"
            "--cardedge:%s;--pillbg:%s;--pillfg:%s;--onaccent:%s;--quotefg:%s;--good:%s;--bad:%s;"
            "--sans:%s;--serif:%s;--mono:%s;--display:%s;--radius:%dpx;--shadow:%s;"
            "--codebg:%s;--codebar:%s;--codeedge:%s;--codefg:%s;--ck:%s;--cs:%s;--cc:%s;--cn:%s;--cf:%s;--cp:%s;}"
            % (t["bg"], t["ink"], t["muted"], t["accent"], t["accent2"], t["hairline"], t["card"],
               t["card_edge"], t["pill_bg"], t["pill_fg"], t.get("onaccent", "#FFFFFF"), t["quote_fg"], t["good"], t["bad"],
               FONT_STACKS["sans"], FONT_STACKS["serif"], FONT_STACKS["mono"], display_font,
               radius, shadow, cpal["bg"], cpal["bar"], cpal["edge"], cpal["fg"],
               cpal["ck"], cpal["cs"], cpal["cc"], cpal["cn"], cpal["cf"], cpal["cp"]))
    css += BASE_CSS
    css += THEME_CSS.get(theme, "")
    ts = u if s is None else s
    if abs(ts - 1.0) > 0.01:
        def _fs(m):
            return "%s%.1fpx" % (m.group(1), max(10.0, float(m.group(2)) * ts))
        css = re.sub(r"(font-size:\s*)(\d+(?:\.\d+)?)px", _fs, css)
        css = re.sub(r"(font:[5678]00 )(\d+)px", lambda m: m.group(1) + str(max(10, int(int(m.group(2)) * ts))) + "px", css)
        css = re.sub(r"(gap:\s*)(\d+)px", lambda m: m.group(1) + str(max(6, int(int(m.group(2)) * ts))) + "px", css)
        css = re.sub(r"(padding:)(\d+)px(\s|\d)", lambda m: m.group(1) + str(int(int(m.group(2)) * ts)) + "px" + m.group(3), css)
        css = re.sub(r"(\s)(\d+)px(\s)(\d+)px(\s)(\d+)px(\s)(\d+)px;", lambda m: m.group(1) + str(int(int(m.group(2)) * ts)) + "px" + m.group(3) + str(int(int(m.group(4)) * ts)) + "px" + m.group(5) + str(int(int(m.group(6)) * ts)) + "px" + m.group(7) + str(int(int(m.group(8)) * ts)) + "px;", css)
        css = re.sub(r"(margin-top:)(\d+)px", lambda m: m.group(1) + str(int(int(m.group(2)) * ts)) + "px", css)
        css = re.sub(r"(margin-bottom:)(\d+)px", lambda m: m.group(1) + str(int(int(m.group(2)) * ts)) + "px", css)
    css = css.replace("__W__", str(css_w))
    css = css.replace("height:__H__px", ("height:%dpx" % css_h) if css_h else "min-height:10px")
    css = css.replace("__PAD__", str(pad))
    css = css.replace("__PADB__", str(int(pad * 0.62)))
    css = css.replace("__T1__", str(int(62 * ts)))
    css = css.replace("__T2__", str(int(34 * ts)))
    css = css.replace("__SUB__", str(int(21 * ts)))
    css = css.replace("__GAP__", str(int(20 * u)))
    css = css.replace("__ER__", str(999 if t["radius"] else 2))
    css = css.replace("__CODE__", str(code_fs))
    return css


# ----------------------------------------------------------------------------
# Card HTML builders — each returns inner body HTML
# ----------------------------------------------------------------------------
def pill(text):
    return f'<span class="eyebrow">{esc(text)}</span>' if text else ""


def build_cover(card, t, css_w, css_h, u):
    title = card.get("title", "")
    deco = cover_deco(t["cover_deco"], t, css_w, css_h or 900)
    wf = {"sans": 1.0, "serif": 1.02, "mono": 1.14}.get(t["display"], 1.0)
    ts = fit_size(title, int(62 * u), css_w * 0.85, 30 * u, width_factor=wf)
    lines = balance_cjk_title(title, ts, css_w * 0.85, width_factor=wf)
    title_html = "".join(esc(ln) + ("<br>" if i < len(lines) - 1 else "") for i, ln in enumerate(lines))
    meta = []
    if card.get("author"):
        meta.append(f'<span>{esc(card["author"])}</span>')
    if meta:
        meta.insert(0, '<span class="sep"></span>')
    for tag in (card.get("tags") or [])[:4]:
        meta.append(f'<span class="tag">{esc(tag)}</span>')
    meta_html = f'<div class="cmeta">{"".join(meta)}</div>' if meta else ""
    cfoot = ""
    brand = card.get("brand")
    datestr = card.get("date") or card.get("issue") or "VOL.01"
    if brand:
        cfoot = (f'<div class="cfoot"><span class="fb">{esc(brand)}</span>'
                 f'<span>{esc(datestr)}</span></div>')
    return (deco + pill(card.get("eyebrow"))
            + f'<h1 class="title" style="font-size:{int(ts)}px">{title_html}</h1>'
            + (f'<div class="subtitle">{esc(card.get("subtitle",""))}</div>' if card.get("subtitle") else "")
            + meta_html + cfoot, "cover")


def build_kpi(card, t, u):
    css_w = u * 621.0
    stats = (card.get("stats") or [])[:4]
    cols = min(len(stats), 2) if len(stats) > 1 else 1
    if len(stats) == 3:
        cols = 3
    cells = []
    for st in stats:
        cells.append(
            f'<div class="kpi"><div class="kv">{esc(st.get("value",""))}</div>'
            f'<div class="kl">{esc(st.get("label",""))}</div>'
            + (f'<div class="kd">{esc(st.get("delta",""))}</div>' if st.get("delta") else "")
            + "</div>")
    grid = f'<div class="kpis" style="grid-template-columns:repeat({cols},1fr)">{"".join(cells)}</div>'
    chart = ""
    ch = card.get("chart")
    if ch and ch.get("items"):
        pad = css_w * (0.075 if css_w >= 600 else 0.07)
        cw = int((css_w - 2 * pad) * 0.96)
        if ch.get("type") == "progress":
            chart = '<div class="chart-wrap">' + svg_progress_chart(ch["items"], t["accent"], t["accent2"], width=cw) + "</div>"
        else:
            chart = '<div class="chart-wrap">' + svg_bar_chart(ch["items"], t["accent"], t["accent2"], width=cw) + "</div>"
    note = f'<div class="note">{esc(card.get("takeaway",""))}</div>' if card.get("takeaway") else ""
    return grid + chart + note, ""


def build_bullets(card, t, u, items=None):
    rows = []
    for i, it in enumerate(items if items is not None else (card.get("items") or []), 1):
        icon = it.get("icon")
        badge = f'<div class="bidx">{esc(icon) if icon else i}</div>'
        rows.append(
            f'<div class="bitem">{badge}<div class="btxt">'
            f'<div class="bt">{esc(it.get("title",""))}</div>'
            + (f'<div class="bd">{esc(it.get("desc",""))}</div>' if it.get("desc") else "")
            + "</div></div>")
    return f'<div class="blist">{"".join(rows)}</div>', ""


def build_compare(card, t, u):
    left, right = card.get("left") or {}, card.get("right") or {}
    def col(d, cls, badge_txt):
        lis = "".join(f"<li>{esc(x)}</li>" for x in (d.get("points") or [])[:6])
        return (f'<div class="ccol {cls}"><div class="chead"><span class="badge {cls}">{esc(badge_txt)}</span>'
                f'<h3>{esc(d.get("title",""))}</h3></div><ul class="clist">{lis}</ul></div>')
    verdict = f'<div class="cverdict">{esc(card.get("verdict",""))}</div>' if card.get("verdict") else ""
    return (f'<div class="cmp">{col(left,"no",card.get("left_badge","BEFORE"))}'
            f'{col(right,"yes",card.get("right_badge","AFTER"))}</div>' + verdict, "")


def build_code(card, t, u):
    code = card.get("code", "")
    lang = card.get("lang", "python")
    hl = highlight_code(code, lang)
    tab = esc(card.get("filename") or {"python": "main.py", "javascript": "index.js",
                                       "bash": "run.sh", "json": "data.json"}.get(lang, "snippet.txt"))
    dots = '<span class="dot" style="background:#FF5F57"></span><span class="dot" style="background:#FEBC2E"></span><span class="dot" style="background:#28C840"></span>'
    win = (f'<div class="codewin"><div class="cbar">{dots}<span class="ctab">{tab} · {esc(lang)}</span></div>'
           f"<pre>{hl}</pre></div>")
    notes = ""
    if card.get("notes"):
        lis = "".join(f'<div class="cnote">▸ {rich(n)}</div>' for n in card["notes"][:4])
        notes = lis
    return win + notes, ""


def build_timeline(card, t, u, items=None):
    rows = []
    steps = items if items is not None else (card.get("steps") or [])
    for i, st in enumerate(steps, 1):
        rows.append(
            f'<div class="step"><div class="snum">{i}</div><div class="scard">'
            + (f'<div class="sph">{esc(st.get("phase",""))}</div>' if st.get("phase") else "")
            + f'<div class="st">{esc(st.get("title",""))}</div>'
            + (f'<div class="sd">{esc(st.get("desc",""))}</div>' if st.get("desc") else "")
            + "</div></div>")
    return f'<div class="tl">{"".join(rows)}</div>', ""


def build_quote(card, t, u):
    takes = ""
    if card.get("takeaways"):
        takes = '<div class="qtakes">' + "".join(f'<div class="tk">{esc(x)}</div>' for x in card["takeaways"][:3]) + "</div>"
    return (f'<div class="qwrap"><div class="qmark">“</div>'
            f'<blockquote>{esc(card.get("quote",""))}</blockquote>'
            + (f'<div class="qattr">{esc(card.get("attribution",""))}</div>' if card.get("attribution") else "")
            + takes + "</div>", "")


def build_checklist(card, t, u, items=None):
    rows = []
    for it in (items if items is not None else (card.get("items") or [])):
        if isinstance(it, str):
            it = {"text": it}
        cls = "chk done" if it.get("done") else "chk"
        rows.append(f'<div class="{cls}"><div class="box"></div><div><div class="ct">{esc(it.get("text",""))}</div>'
                    + (f'<div class="cd">{esc(it.get("desc",""))}</div>' if it.get("desc") else "")
                    + "</div></div>")
    cta = ""
    if card.get("cta"):
        sub = card.get("cta_sub") or ""
        cta = (f'<div class="ctabox">{esc(card["cta"])}'
               + (f"<small>{esc(sub)}</small>" if sub else "") + "</div>")
    return f'<div class="chklist">{"".join(rows)}</div>{cta}', ""


def build_text(card, t, u):
    paras = "".join(f'<div class="para">{p}</div>' for p in (card.get("paragraphs") or [card.get("text", "")]))
    return paras, ""


BUILDERS = {
    "cover": build_cover, "kpi": build_kpi, "bullets": build_bullets,
    "compare": build_compare, "code": build_code, "timeline": build_timeline,
    "quote": build_quote, "checklist": build_checklist, "text": build_text,
}

SPLITTABLE = {"bullets": ("items", build_bullets), "timeline": ("steps", build_timeline),
              "checklist": ("items", build_checklist)}
CAPACITY = {"3:4": 5, "9:16": 6, "16:9": 3, "long": 99}


def card_header(card):
    h = ""
    if card.get("kicker"):
        h += f'<span class="kicker">{esc(card["kicker"])}</span>'
    if card.get("title") and card.get("type") != "cover":
        h += f'<h2 class="ctitle">{esc(card["title"])}</h2>'
    if card.get("lead"):
        h += f'<div class="lead">{esc(card["lead"])}</div>'
    return h


def build_slide_html(card, deck, idx, total, css_w, css_h, long_mode=False):
    theme = deck.get("theme", "swiss")
    t = THEMES[theme]
    u = css_w / 621.0
    pad = int(css_w * (0.075 if css_w >= 600 else 0.07))
    ctype = card.get("type", "text")
    if ctype == "cover":
        card.setdefault("brand", deck.get("brand") or deck.get("title") or "")
        card.setdefault("date", deck.get("date") or "")
    builder = BUILDERS.get(ctype, build_text)
    deco_html = ""
    if ctype == "cover":
        body, extra_cls = builder(card, t, css_w, css_h or 900, u)
        if body.startswith('<svg class="deco"'):
            end = body.find("</svg>") + len("</svg>")
            deco_html, body = body[:end], body[end:]
    elif ctype in SPLITTABLE:
        body, extra_cls = BUILDERS[ctype](card, t, u)
    else:
        body, extra_cls = builder(card, t, u)
    header = "" if ctype == "cover" else card_header(card)
    show_footer = deck.get("footer", True) and ctype != "cover" and not long_mode
    foot = ""
    if show_footer:
        brand = esc(deck.get("brand") or deck.get("title") or "")
        foot = (f'<div class="footer"><span>{brand}</span>'
                f'<span class="fnum">{idx:02d} / {total:02d}</span></div>')
    cls = "slide longsec" if long_mode else "slide"
    return (f'<section class="{cls} {ctype} {extra_cls}" data-index="{idx}">{deco_html}'
            f'<div class="inner">{header}<div class="body">{body}</div></div>{foot}</section>')


MEASURE_JS = """
window.addEventListener('load', function(){
  setTimeout(function(){
    var rep=[];
    document.querySelectorAll('.slide').forEach(function(s){
      var inner=s.querySelector('.inner');
      rep.push({dh:s.scrollHeight,ch:s.clientHeight,iw:inner?inner.scrollWidth:0,cw:s.clientWidth});
    });
    document.documentElement.setAttribute('data-render-report', JSON.stringify({
      doc_h:document.documentElement.scrollHeight, slides:rep}));
  }, 40);
});
"""


def page_html(slides_html, css, long_mode):
    return ("<!doctype html><html><head><meta charset=\"utf-8\">"
            f"<style>{css}</style></head><body>{slides_html}"
            f"<script>{MEASURE_JS}</script></body></html>")


# ----------------------------------------------------------------------------
# Spec validation
# ----------------------------------------------------------------------------
CARD_TYPES = sorted(BUILDERS.keys())


def validate_spec(spec):
    errors = []
    if not isinstance(spec, dict):
        return ["spec must be a JSON object"]
    if spec.get("theme") and spec["theme"] not in THEMES:
        errors.append(f"unknown theme '{spec['theme']}' — valid: {sorted(THEMES)}")
    cards = spec.get("cards")
    if not isinstance(cards, list) or not cards:
        errors.append("spec.cards must be a non-empty array")
        return errors
    for i, c in enumerate(cards):
        if not isinstance(c, dict):
            errors.append(f"card {i+1}: not an object")
            continue
        ct = c.get("type")
        if ct not in CARD_TYPES:
            errors.append(f"card {i+1}: unknown type '{ct}' — valid: {CARD_TYPES}")
        elif ct == "cover" and not c.get("title"):
            errors.append(f"card {i+1}: cover requires 'title'")
        elif ct == "kpi" and not c.get("stats"):
            errors.append(f"card {i+1}: kpi requires 'stats' array")
        elif ct in ("bullets", "checklist") and not c.get("items"):
            errors.append(f"card {i+1}: {ct} requires 'items' array")
        elif ct == "compare" and not (c.get("left") and c.get("right")):
            errors.append(f"card {i+1}: compare requires 'left' and 'right'")
        elif ct == "code" and not c.get("code"):
            errors.append(f"card {i+1}: code requires 'code' string")
        elif ct == "timeline" and not c.get("steps"):
            errors.append(f"card {i+1}: timeline requires 'steps' array")
        elif ct == "quote" and not c.get("quote"):
            errors.append(f"card {i+1}: quote requires 'quote' string")
    return errors


# ----------------------------------------------------------------------------
# Rendering core
# ----------------------------------------------------------------------------
def extract_report(dom_text):
    m = re.search(r'data-render-report="([^"]+)"', dom_text)
    if not m:
        return None
    try:
        return json.loads(html.unescape(m.group(1)))
    except (ValueError, TypeError):
        return None


def render_measure(browser, html_path, css_w, probe_h):
    url = "file://" + os.path.abspath(html_path)
    rc, out = chrome_run(browser, [
        f"--window-size={css_w},{probe_h}",
        "--virtual-time-budget=4000",
        "--dump-dom", url])
    return extract_report(out)


def render_shot(browser, html_path, css_w, css_h, png_path, timeout=60):
    url = "file://" + os.path.abspath(html_path)
    rc, _ = chrome_run(browser, [
        f"--window-size={css_w},{css_h}",
        "--virtual-time-budget=4000",
        f"--screenshot={png_path}", url], timeout=timeout)
    return rc == 0 and os.path.exists(png_path) and os.path.getsize(png_path) > 1000


def split_card(card, capacity):
    """Split a splittable card into multiple cards, chunking its items."""
    kind = card.get("type")
    if kind not in SPLITTABLE:
        return [card]
    key, _ = SPLITTABLE[kind]
    items = card.get(key) or []
    if len(items) <= capacity:
        return [card]
    chunks = [items[i:i + capacity] for i in range(0, len(items), capacity)]
    out = []
    for n, chunk in enumerate(chunks):
        c = dict(card)
        c[key] = chunk
        if n > 0 and c.get("title"):
            c["title"] = c["title"] + f"（{n+1}）"
        out.append(c)
    return out


def render_deck(spec, outdir, browser, scale=2, do_split=True, verbose=True):
    """Render a validated deck. Returns (results, warnings, errors)."""
    warnings, errors, results = [], [], []
    ratio = spec.get("ratio", "3:4")
    if ratio not in RATIOS:
        errors.append(f"unknown ratio '{ratio}' — valid: {sorted(RATIOS)}")
        return results, warnings, errors
    css_w, fixed_css_h = RATIOS[ratio]
    long_mode = ratio == "long"
    u = css_w / 621.0
    # typography scale: baseline is 3:4 (621x830). Wider-but-shorter canvases get
    # damped type so content keeps fitting vertically; formula validated empirically.
    if fixed_css_h:
        u_w = css_w / 621.0
        v_room = (fixed_css_h / 830.0) / max(u_w, 1e-6)
        s = min(1.0, u_w * (v_room ** 0.75))
    else:
        s = None  # long mode: scale by width only
    pad = int(css_w * (0.075 if css_w >= 600 else 0.07))
    code_fs = max(11, int(14.5 * (s if s else u)))
    theme = spec.get("theme", "swiss")

    cards = list(spec["cards"])
    if do_split:
        cap = CAPACITY.get(ratio, 5)
        expanded = []
        for c in cards:
            newc = split_card(c, cap)
            if len(newc) > 1:
                warnings.append(f"card '{c.get('type')}' auto-split into {len(newc)} slides ({len(c.get(SPLITTABLE[c['type']][0]) or [])} items)")
            expanded.extend(newc)
        cards = expanded
    total = len(cards)

    os.makedirs(outdir, exist_ok=True)
    tmpdir = tempfile.mkdtemp(prefix="cardpress_")

    # --- pass 1: measurement (one browser launch for the whole deck) ---
    probe_h = fixed_css_h or 1000
    slides_probe = "".join(
        build_slide_html(c, spec, i + 1, total, css_w, fixed_css_h, long_mode)
        for i, c in enumerate(cards))
    css_probe = build_css(theme, css_w, fixed_css_h, pad, code_fs, s)
    measure_html = page_html(slides_probe, css_probe, long_mode)
    measure_path = os.path.join(tmpdir, "measure.html")
    with open(measure_path, "w", encoding="utf-8") as f:
        f.write(measure_html)
    report = render_measure(browser, measure_path, css_w, probe_h)
    slide_reports = (report or {}).get("slides") or [{} for _ in cards]
    doc_h = (report or {}).get("doc_h") or 0

    # overflow analysis for fixed-ratio slides
    final_cards = list(cards)
    if not long_mode:
        for i, c in enumerate(cards):
            rep = slide_reports[i] if i < len(slide_reports) else {}
            dh, ch = rep.get("dh", 0), rep.get("ch", 0)
            if dh and ch and dh > ch + 2:
                over = dh - ch
                kind = c.get("type", "text")
                hint = "consider fewer items or shorter text" if kind in SPLITTABLE else "shorten text or split manually"
                warnings.append(f"slide {i+1} ({kind}): content overflows by ~{over*scale}px device px — {hint}")
            iw, cw = rep.get("iw", 0), rep.get("cw", 0)
            if iw and cw and iw > cw + 2:
                warnings.append(f"slide {i+1} ({c.get('type')}): horizontal overflow — text or chart too wide")

    # --- pass 2: screenshots ---
    jobs = []
    if long_mode:
        # one continuous PNG
        exact_h = doc_h if doc_h > 100 else probe_h * len(cards)
        css_h_total = min(exact_h, 15000)
        css = build_css(theme, css_w, None, pad, code_fs, s)
        slides_html = "".join(
            build_slide_html(c, spec, i + 1, total, css_w, None, True)
            for i, c in enumerate(final_cards))
        page = page_html(slides_html, css, True)
        html_path = os.path.join(tmpdir, "long.html")
        with open(html_path, "w", encoding="utf-8") as f:
            f.write(page)
        png_path = os.path.join(outdir, "long-image.png")
        jobs.append(("long", html_path, css_w, css_h_total, png_path, 1))
    else:
        for i, c in enumerate(final_cards):
            css = build_css(theme, css_w, fixed_css_h, pad, code_fs, s)
            slide_html = build_slide_html(c, spec, i + 1, total, css_w, fixed_css_h, False)
            page = page_html(slide_html, css, False)
            html_path = os.path.join(tmpdir, f"slide_{i+1:02d}.html")
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(page)
            png_path = os.path.join(outdir, f"slide-{i+1:02d}.png")
            jobs.append((i + 1, html_path, css_w, fixed_css_h, png_path, total))

    def do_job(job):
        idx, html_path, w, h, png, _tot = job
        ok = render_shot(browser, html_path, w, h, png)
        return idx, png, ok, w, h

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for idx, png, ok, w, h in ex.map(do_job, jobs):
            if not ok:
                errors.append(f"render failed for {os.path.basename(png)}")
                continue
            dims = read_png_size(png)
            exp_w, exp_h = w * scale, (h * scale if h else None)
            entry = {"file": png, "bytes": os.path.getsize(png), "width": dims[0] if dims else None,
                     "height": dims[1] if dims else None}
            if dims:
                if dims[0] != exp_w:
                    warnings.append(f"{os.path.basename(png)}: width {dims[0]} != expected {exp_w}")
                if exp_h and dims[1] != exp_h:
                    warnings.append(f"{os.path.basename(png)}: height {dims[1]} != expected {exp_h}")
            results.append(entry)

    # --- preview index.html ---
    write_index_preview(spec, final_cards, results, outdir, long_mode)

    try:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)
    except OSError:
        pass
    return results, warnings, errors


def write_index_preview(spec, cards, results, outdir, long_mode):
    theme = spec.get("theme", "swiss")
    t = THEMES.get(theme, THEMES["swiss"])
    imgs = []
    for r in sorted(results, key=lambda x: x["file"]):
        fn = os.path.basename(r["file"])
        imgs.append(f'<figure><img src="{fn}" alt="{fn}"><figcaption>{fn} · {r["width"]}×{r["height"]}</figcaption></figure>')
    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>cardpress preview — {esc(spec.get('title','deck'))}</title>
<style>body{{font-family:-apple-system,'PingFang SC',sans-serif;background:#EDEDEA;margin:0;padding:32px;color:#1a1a1a}}
h1{{font-size:22px;margin-bottom:4px}}p{{color:#666;font-size:14px;margin-bottom:24px}}
.grid{{display:flex;flex-wrap:wrap;gap:20px}}
figure{{margin:0;background:#fff;padding:10px;border-radius:8px;box-shadow:0 2px 10px rgba(0,0,0,0.08)}}
img{{display:block;width:{'100%;max-width:520px' if long_mode else '300px'};height:auto;border-radius:4px}}
figcaption{{font-size:11px;color:#999;margin-top:8px;font-family:Menlo,monospace}}</style></head>
<body><h1>{esc(spec.get('title','cardpress deck'))}</h1>
<p>theme: {theme} — {esc(t['name'])} · ratio: {esc(spec.get('ratio','3:4'))} · {len(results)} image(s) · rendered by cardpress v{VERSION}</p>
<div class="grid">{''.join(imgs)}</div></body></html>"""
    with open(os.path.join(outdir, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)


# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------
def load_spec(path):
    """Load a deck spec from JSON, or convert Markdown via md_to_spec."""
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    stripped = text.lstrip()
    if stripped.startswith("{"):
        return json.loads(text)
    # markdown input
    try:
        import md_to_spec
    except ImportError:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import md_to_spec
    return md_to_spec.convert(text)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="render_cards",
                                 description="cardpress — HTML→PNG editorial card & carousel renderer")
    ap.add_argument("spec", help="deck spec: JSON file or Markdown file")
    ap.add_argument("--theme", choices=sorted(THEMES), help="override deck theme")
    ap.add_argument("--ratio", choices=sorted(RATIOS), help="override aspect ratio")
    ap.add_argument("--outdir", default=None, help="output directory (default: <spec>_cards)")
    ap.add_argument("--scale", type=int, default=2, help="device scale factor (default 2 = retina)")
    ap.add_argument("--no-split", action="store_true", help="disable smart pagination")
    ap.add_argument("--check", action="store_true", help="validate spec only, do not render")
    ap.add_argument("--json", action="store_true", help="print machine-readable JSON report")
    ap.add_argument("--version", action="version", version=f"cardpress {VERSION}")
    args = ap.parse_args(argv)

    try:
        spec = load_spec(args.spec)
    except FileNotFoundError:
        print(f"error: spec file not found: {args.spec}", file=sys.stderr)
        return 1
    except (ValueError, ImportError) as e:
        print(f"error: cannot parse spec: {e}", file=sys.stderr)
        return 2

    if args.theme:
        spec["theme"] = args.theme
    if args.ratio:
        spec["ratio"] = args.ratio
    spec.setdefault("theme", "swiss")
    spec.setdefault("ratio", "3:4")

    verrors = validate_spec(spec)
    if verrors:
        for e in verrors:
            print(f"spec error: {e}", file=sys.stderr)
        return 2
    if args.check:
        print(f"spec OK — {len(spec['cards'])} card(s), theme {spec['theme']}, ratio {spec['ratio']}")
        return 0

    browser = detect_browser()
    if not browser:
        print("error: no Chrome-family browser found. Set CARDPRESS_CHROME=/path/to/chrome", file=sys.stderr)
        return 1

    outdir = args.outdir or (os.path.splitext(os.path.basename(args.spec))[0] + "_cards")
    t0 = time.time()
    results, warnings, errors = render_deck(spec, outdir, browser, scale=args.scale,
                                            do_split=not args.no_split)
    elapsed = time.time() - t0

    report = {
        "outdir": os.path.abspath(outdir),
        "theme": spec["theme"], "ratio": spec["ratio"],
        "images": results, "warnings": warnings, "errors": errors,
        "elapsed_sec": round(elapsed, 2),
    }
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"cardpress v{VERSION} — theme {spec['theme']}, ratio {spec['ratio']}")
        for r in sorted(results, key=lambda x: x["file"]):
            print(f"  ✓ {r['file']}  {r['width']}×{r['height']}  {r['bytes']//1024} KB")
        for w in warnings:
            print(f"  ⚠ {w}")
        for e in errors:
            print(f"  ✗ {e}")
        print(f"  preview: {os.path.join(outdir, 'index.html')}")
        print(f"  done in {elapsed:.1f}s")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
