# Themes reference

Six themes are implemented in `scripts/render_cards.py` (`THEMES` dict). CLI accepts exactly these values for `--theme` (validated by `argparse` choices): `crisp`, `editorial`, `exec`, `keynote`, `swiss`, `terminal`. Default when a spec omits `theme`: `swiss`. Unknown theme in a spec fails validation (exit 2).

Each theme is a set of design tokens: background, ink, muted text, accent, secondary accent, hairline, card surface, pill (eyebrow/badge) colors, quote color, good/bad colors, display font family, cover decoration, corner radius, and shadow style. Dark themes (`keynote`, `terminal`) automatically use the dark code-block palette; light themes use the light palette.

## swiss — Swiss Editorial Magazine (default)

- Tokens: bg `#F7F6F2`, ink `#141413`, muted `#6E6A61`, accent `#D9381E`, accent2 `#C9C4B8`, sans display, `grid` cover decoration, radius `0` (sharp corners), no shadow, numbered badges on.
- Character: strict Swiss magazine grid, hairline rules, one hot red accent. The safe, professional default.
- Best for: reports, analysis explainers, newsletters, brand-neutral decks, any content where credibility matters. Also the `md_to_spec.py` default theme.

## crisp — Xiaohongshu High-CTR Crisp

- Tokens: bg `#FFFFFF`, ink `#1A1A1A`, muted `#8A8A8A`, accent `#FF5722`, accent2 `#FFE9E1`, sans display, `blob` cover decoration, radius `16`, soft shadow.
- Character: bright, warm, rounded cards with soft shadows — built to stop thumbs.
- Best for: 小红书 posts, lifestyle/how-to carousels, product launches, any high-click social carousel. Pair with ratio `3:4`.

## keynote — Apple Keynote Dark

- Tokens: bg `#0B0D12`, ink `#F2F5FA`, muted `#8B93A7`, accent `#10B981`, accent2 `#22D3EE`, sans display, `glow` cover decoration, radius `18`, soft shadow.
- Character: deep-space dark stage with emerald/cyan glow gradients.
- Best for: tech launches, AI/product keynotes, futuristic decks, dark-mode brand pieces. Pair with `16:9` for X/slides or `3:4` for social.

## editorial — Warm Literary Print

- Tokens: bg `#FBF8F1`, ink `#26241F`, muted `#7C766B`, accent `#1B4332`, accent2 `#B08968`, **serif** display, `frame` cover decoration, radius `4`, no shadow.
- Character: warm paper, deep-green + bronze, serif headlines, double-frame cover — printed-journal feel.
- Best for: essays, longreads, quotes、金句 cards, book/culture content, 公众号 long articles (`--ratio long`).

## terminal — Hacker / Dev Minimal

- Tokens: bg `#0D1117`, ink `#E6EDF3`, muted `#7D8590`, accent `#3FB950`, accent2 `#D29922`, **mono** display, `scan` cover decoration, radius `8`, no shadow.
- Character: GitHub-dark terminal aesthetic, monospace headlines, scanline cover.
- Best for: developer tutorials, `code` cards, engineering notes, CLI/tool launches. Pair with `code`/`timeline`/`checklist` layouts.

## exec — McKinsey / Executive Deck

- Tokens: bg `#FFFFFF`, ink `#0F172A`, muted `#64748B`, accent `#1E5AA8`, accent2 `#EFF6FF`, sans display, `navy` cover decoration (navy band), radius `6`, no shadow, numbered badges on.
- Character: consulting-deck restraint — navy band cover, blue accent, tabular numbers.
- Best for: business reports, consulting/finance decks, KPI dashboards, board-ready summaries. Pair with `kpi` + `chart` and `compare` cards.

## Choosing quickly

| Situation | theme |
|---|---|
| 小红书爆款 / social carousel | `crisp` |
| 杂志解读 / report (default) | `swiss` |
| 深色发布会 / tech launch | `keynote` |
| 散文、金句、长文 | `editorial` |
| 代码、教程、极客向 | `terminal` |
| 商务汇报、咨询风 | `exec` |

Override any deck without editing it: `python3 scripts/render_cards.py deck.json --theme crisp --ratio 3:4 --outdir out`.
