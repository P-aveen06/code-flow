# Experiment charts: spec

Three charts that tell how code-flow's experiments ran, how each stage fed the
next, and how they reached Flow A. They are used in the README and in the demo
video, so every label must be readable on a 1080p screen.

Everything is drawn from one data file, `docs/charts/experiments.json`, so a
new stage (swap stacking, the face-off) is added by editing the data and
running `make charts` again. Never hard-code a number from the data in the
drawing code.

## Files

| Path | Job |
|---|---|
| `docs/charts/experiments.json` | The data (already written). Read its `_about`. |
| `scripts/charts/chart_data.py` | Pure Python, no matplotlib: load and check the data, compute ranks, "clear" flags, intervals, win probabilities, dodge offsets. Fully unit-tested. |
| `scripts/charts/build_charts.py` | Draws the charts with matplotlib. CLI: `--only ladder|bump|intervals` (repeatable), `--theme light|dark|both` (default both), `--out docs/charts`. |
| `scripts/charts/fonts/` | Inter (OFL, licence included). Register every `.ttf` here with `matplotlib.font_manager.fontManager.addfont`; never depend on system fonts. |
| `scripts/tests/test_chart_data.py` | Tests for `chart_data.py` (runs in `make test` under `server/`'s environment, which has no matplotlib). |
| `Makefile` | New target `charts`: `uv run --with 'matplotlib>=3.8,<4' python scripts/charts/build_charts.py`. Add it to `.PHONY` and `help`. |

Outputs in `docs/charts/`: `experiment-ladder.png`, `rank-bump.png`,
`sample-size.png`, each also as `-dark.png`. Each PNG is 3840 x 2160 (a
19.2 x 10.8 inch figure saved at 200 dpi). The layout below is in pixels of the
1920 x 1080 design; convert font sizes with pt = px x 0.72 and positions with
figure coordinates (x / 1920, 1 - y / 1080). Use one full-figure axes with
`axis("off")` for layout work, plus real axes only where a chart has data axes.

Style rules: `ruff check` with `server/`'s config (line length 100), type hints,
dataclasses, a docstring at the top of each module, small named functions (one
per chart part). Keep it readable: a judge may read this code.

## Theme tokens

| Token | Light | Dark |
|---|---|---|
| `bg` (figure and every surface) | `#FFFFFF` | `#131218` |
| `text` | `#17151F` | `#EDEBF5` |
| `muted` (secondary text) | `#5A5670` | `#A29EB6` |
| `grid` (hairlines, brackets) | `#E6E3F0` | `#2B2935` |
| `band` (noise band, tinted panels) | `#F3F2F8` | `#1E1C27` |
| `flow_a` Guided | `#5B3DF5` | `#8B78FF` |
| `flow_b` Workbench | `#E8590C` | `#E2621F` |
| `flow_c` Canvas | `#0E9F8A` | `#14AE97` |
| `neutral` (earlier experiments) | `#8E8AA3` | `#6F6A85` |

The three flow colours passed a colour-blind safety check in both themes. Text
is always `text` or `muted`, never a flow colour (white is allowed inside a
solid node). Gridlines are 1 px solid `grid`, never dashed.

Fonts: Inter Regular / Medium / SemiBold / Bold; titles use Inter Display
SemiBold.

Shared frame for every chart:
- Title: x 64, baseline y 84, 46 px Inter Display SemiBold, `text`.
- Subtitle: x 64, baseline y 124, 22 px Inter Regular, `muted`, one line (shrink to 20 px if it would pass x 1600).
- Brand mark: right-aligned at x 1856, baseline y 84, 20 px Inter Medium, `muted`: "code-flow × Flagsmith".
- Footer: x 64, 17 px Inter Regular, `muted`, the lines given per chart, bottom line's baseline at y 1050.
- Every chart says the reviewers are simulated (footer line 1).

No text may overlap other text, a node or a bar. Measure text with the renderer
(`text.get_window_extent`) and shrink or wrap where the spec says so.

## The rules `chart_data.py` implements

- **Flows** are `a`, `b`, `c` (A Guided, B Workbench, C Canvas, from `flows`).
- **Rank** in a bump column: sort by rate, highest first. Equal rates: the higher win probability against A goes first (A counts as 50).
- **Clear** (bump nodes): B or C is clear when its win probability against A is >= `clear_threshold` (95) or <= 100 - 95. A is clear only when both B and C are clear.
- **Interval** where the data gives none, the delta method Flagsmith's numbers follow (it reproduces round 1's Canvas interval, -14.0 % to +29.0 %, and github_signin's, +8.1 % to +30.8 %, and the win probabilities of every app_flow round within about 1 point):
  - p0, p1 = control and challenger rates as fractions; n0, n1 = their exposures.
  - lift r = p1 / p0 - 1
  - var = p1 (1 - p1) / n1 / p0² + p1² · p0 (1 - p0) / n0 / p0⁴
  - interval = r ± 1.96 · sqrt(var); win probability = Φ(r / sqrt(var))
  - When a column has no `exposures`, use `reviewers / 3` for every flow.
  - Mark each interval as `flagsmith` (given in the data) or `computed`.
- **Interval points from the bump data** (`intervals.from_bump`): every bump column gives two points, B vs A and C vs A, with id `"<group>:<label>:<b|c>"`, x = the challenger's exposures (or reviewers / 3), family `b` or `c`.
- **Dodge** for the interval chart: points whose x values are within ±25 % of each other form a cluster. Inside a cluster, spread them evenly in log space across ±0.15 (natural log units) around the cluster's median x, in data order (column order, then b before c). A cluster of 2 spreads across ±0.04. The earlier-experiment points dodge the same way.
- **Validation:** fail loudly if a bump column lacks a rate for a, b or c, names a group that does not exist, or a callout key that is not in `callouts`; if a track names a point that does not exist; if a ladder row with status `done` has no reviewers.

## Chart 1: experiment ladder (`experiment-ladder.png`)

One row per stage in `ladder`, top to bottom, in data order.

- Title: "Every experiment, and what it led to"
- Subtitle: "Simulated reviewers sent through our self-hosted Flagsmith, 26–29 Nov 2026. Each stage's result decided the next one."
- Column headers, baseline y 188, 17 px Inter SemiBold, `muted`: "Stage" at x 170, "Simulated reviewers" at x 780, "Result" at x 1360.
- Rows start at y 206. Row height = (930 - 206) / number of rows (11 rows → about 66 px). A 1 px `grid` hairline under each row from x 64 to x 1856.
- In each row (row centre = row top + height / 2):
  - Date at x 64, 18 px Inter Medium, `muted`, centred on the row.
  - Name at x 170, 23 px Inter SemiBold, `text`, baseline at centre - 4. Question under it at x 170, 18 px Inter Regular, `muted`, baseline at centre + 20. Shrink the question to 16 px if it would pass x 750.
  - Bar from x 780, max length 480 px, linear scale from 0 to the largest `reviewers` in the data, 24 px tall, centred on the row, 4 px rounded right end, square left end. Colour: `flow_a` for family `app_flow`, `neutral` for family `feature`. Minimum length 4 px.
  - Value label 10 px right of the bar end, 20 px Inter SemiBold, `text`, thousands separators, plus `reviewers_note` (for example "30,000*").
  - Result text from x 1360, 19 px Inter Regular, `text`, wrapped to at most 2 lines within 496 px (shrink to 17 px if 2 lines are not enough), centred on the row.
  - Rows with status `running` or `planned`: name in `text`, question in `muted`; instead of a bar, a 1.5 px `muted` rounded outline 150 x 24 px from x 780 with "Running now" or "Next" centred in it (17 px Inter Medium, `muted`); no value label; result text "Results land here" in `muted`.
- The chain: for the rows of family `app_flow`, a 2 px `flow_a` vertical line at x 146 from the first such row's centre to the last one's, with an 8 px `flow_a` dot (2 px `bg` ring) at each row centre and a small downward arrowhead halfway between consecutive dots. Under the date of the first app_flow row (18 px lower, x 64), write "app_flow" in 15 px Inter SemiBold, `muted`.
- Footer line 1 (y 1000, 22 px Inter SemiBold, `text`), built from `totals`: "128,500 simulated reviewers · 330,000+ flag requests · more than 6× the 50,000 requests a month on Flagsmith Cloud Free, so Flagsmith runs self-hosted in Docker". The multiple is floor(flag_requests_floor / cloud_free_requests_per_month).
- Footer line 2 (y 1030, 17 px, `muted`): "Simulated reviewers: behaviour comes from the simulator's assumptions, so these runs test the method and Flagsmith's analysis, not real users."
- Footer line 3 (y 1054, 17 px, `muted`), only if any row has `reviewers_note`: "*" + `seed_caveat`, shrunk to fit within x 1856.

## Chart 2: rank bump chart (`rank-bump.png`)

Shows where A, B and C ranked on Journey completed at every round, like a
"capability index" bump chart: numbered circles joined by smooth S-curves.

- Title: "Where each flow ranked, round by round"
- Subtitle: "Rank on Journey completed: understood the diff, then reached a second branch's flow view. Rates from Flagsmith Experimentation."
- Legend, baseline y 176, from x 64: for each flow a 9 px-radius dot in its colour and "A Guided" (22 px Inter Medium, `text`), 36 px between entries; then 56 px gap; then a small solid node (r 11, `muted` fill, white "1") and "Clear gap to A (≥ 95%)", then a small faded node (r 11, blended fill, `muted` ring, `text` "1") and "Too close to call" (both 20 px Inter Regular, `muted`).
- Columns: data order. x from 280 (first column) to 1590 (last column), equal pitch, with an extra 20 px gap between groups. pitch = (1590 - 280 - 20 · (groups - 1)) / (columns - 1).
- Group headers: centred over each group's columns. Label baseline y 248, 21 px Inter SemiBold, `text`; sample (for example "1,000 each") baseline y 274, 19 px Inter Regular, `muted`. A 2 px `grid` line at y 288 from the group's first column - 22 to its last column + 22, with round caps. If a label is wider than its bracket, wrap it to 2 lines (move the sample down by the extra line); a one-column group may borrow 60 px each side.
- Column labels: 17 px Inter Regular, `muted`, centred on the column, one line. Stagger them: even-indexed columns at baseline y 326, odd-indexed at y 350, so neighbours never touch. Use the data `label`; shrink to 15 px only if a label still collides.
- Rank rows: rank 1 at y 440, rank 2 at y 570, rank 3 at y 700. A 1 px `grid` hairline per row from x 250 to x 1620.
- Left labels: at each rank row of the first column, the flow there: "C Canvas" style, 24 px Inter SemiBold, `text`, right-aligned at x 236.
- Lines: for each flow, join its node centres column by column with cubic Bézier S-curves: from (x1, y1) to (x2, y2) with control points (x1 + dx / 2, y1) and (x1 + dx / 2, y2). 4 px, round caps, its flow colour; alpha 1.0 when both ends are clear, else 0.4. Draw C, then B, then A, so A sits on top.
- Nodes: radius 21 px, with a 4 px `bg` ring around them (draw a `bg` circle of radius 25 first). Clear node: solid flow colour, rank number in white, 20 px Inter Bold. Faded node: fill = flow colour blended 18 % over `bg`, 2.5 px ring in the flow colour, rank number in `text`, 20 px Inter SemiBold. Number centred.
- Callouts: for each column with a `callout` key, a 1.5 px `muted` leader from y 730 down to y 768 at the column's x, then the callout text (from `callouts`) starting at y 790 (first line baseline), 19 px Inter Medium, `text`, wrapped to 300 px. Left-align it at the column x - 10; if it would pass x 1600, right-align it at column x + 10 instead. Lay out callouts left to right; if one overlaps the previous one, move it down a tier (+80 px, and lengthen its leader). The `stacking_kept` callout goes into the outcome panel instead (see below), not under the grid.
- Outcome panel, right of the grid, x 1650 to 1856, centred on rank row 1..3: a solid node in the outcome flow's colour with its letter (radius 30, white 26 px Inter Bold), then below it `outcome.title` (24 px Inter SemiBold, `text`), `outcome.lines` (19 px Inter Regular, `muted`, one per line), and then the `stacking_kept` callout text (17 px, `muted`, wrapped to 206 px). Background: a `band` rounded rectangle (12 px radius) from x 1640 to x 1866, y 396 to y 744.
- Footer line 1 (y 1000): "Simulated reviewers: behaviour comes from simulator/experiments/app_flow.yaml, so these runs test the method and Flagsmith's analysis, not real users."
- Footer line 2 (y 1026): "Ranks follow Flagsmith's Journey completed rate in each round; a faded node means its gap to A did not reach 95%."
- Footer line 3 (y 1052): "*" + `seed_caveat` (shrink to fit).
- When `swap_stacking.faceoff` is present (not now), append a group "Face-off: mixed flows" with one column built from it; leave a code comment that marks the place, and keep the function ready for it, but do not invent its data.

## Chart 3: sample size vs certainty (`sample-size.png`)

Shows that larger samples narrowed the intervals, and how an early result was
refined. Styled like a cost-vs-quality scatter with a dotted frontier.

- Title: "Bigger samples, sharper answers"
- Subtitle: "Each dot is one challenger against its control, with its 95% interval. Lift on each experiment's main metric."
- Legend, baseline y 176: dot + "Workbench vs Guided" (`flow_b`), dot + "Canvas vs Guided" (`flow_c`), dot + "Earlier experiments: winner vs control" (`neutral`), then a filled dot "Interval clears zero" and a hollow dot "Too close to call" (`muted` marks, `muted` text). 22 px Inter Medium for the first three, 20 px Inter Regular `muted` for the last two.
- Plot area: x 150 to 1640, y 220 to 900. Axes face colour `bg`. Only left and bottom spines, 1 px `grid`. Tick labels 20 px Inter Regular `muted`; axis titles 21 px Inter Medium `muted`.
  - x: log scale from 60 to 25,000, ticks 100, 300, 1,000, 3,000, 10,000 (thousands separators). Title: "Reviewers per variant (log scale)".
  - y: -50 % to +80 %, ticks every 20 % labelled "+20%", "0%", "-20%" (use a real minus sign). Title: "Lift vs control". 1 px `grid` gridlines at each y tick; the 0 % line is 1.5 px `muted`.
- Noise band: for n from 60 to 25,000, half-width h(n) = 1.96 · sqrt(2 · p (1 - p) / n) / p · 100 with p = `noise_band_base_rate` / 100. Fill between -h and +h in `band`, and draw both edges as 2 px `muted` dotted lines (like a Pareto line; this is the one dotted line allowed). Label inside the band near its wide left end, centred on y = 0 at x ≈ 90: "Too close to call\nat 95%" (18 px Inter Medium, `muted`), and in small type under it "(35% base rate)" (15 px). Keep the label inside the band and clear of every dot.
- Points: earlier points from `intervals.points` and both challengers of every bump column (see "Interval points" above), dodged. Each point: a 2 px vertical whisker from interval low to high in its family colour at alpha 0.55, round caps; and a dot of radius 6 px with a 2 px `bg` ring. Filled dot if the interval clears zero (low > 0 or high < 0), else hollow (`bg` fill with a 2.5 px ring in the family colour). Points on a track: alpha 1.0 whiskers and radius 8 dots, drawn last.
- Direct labels for the 4 earlier points only: their `label`, 18 px Inter Regular, `text`, placed beside the dot where they do not collide (try right, then left, then above).
- Tracks (`intervals.tracks`): join consecutive points of a track with a 2 px `text` arrow (`FancyArrowPatch`, `arc3,rad=-0.2`, arrowhead at the later point, shrinkA/shrinkB 10 px). Put the track's `label` as an annotation near the middle of its arrow, 19 px Inter Medium, `text`, wrapped to 340 px, on a `bg` box with 6 px padding and no border, so it never sits on top of a whisker; nudge it until it does not overlap any dot or label.
- Mark the confirmation point with "*" (20 px Inter SemiBold, `text`) just right of its dot.
- Footer line 1 (y 1000): "Simulated reviewers: behaviour comes from the simulator's assumptions, so these runs test the method and Flagsmith's analysis, not real users."
- Footer line 2 (y 1026): "Intervals for the per-piece, ablation and stacking rounds are computed from their rates with the formula Flagsmith's numbers follow (about 333 or 3,333 reviewers per variant). All others are Flagsmith's own."
- Footer line 3 (y 1052): "*" + `seed_caveat` (shrink to fit).

## Wording

Never use the words "luck", "lucky", "by chance" or "fluke", and never say
Flagsmith was wrong. An early lead is an "early result" that a larger sample
made more accurate. Keep every label in plain sentence case.

## Done when

- `make charts` writes all six PNGs, 3840 x 2160, with no matplotlib warnings about missing glyphs or fonts.
- `cd server && uv run pytest ../scripts/tests` passes, including the new tests: interval and win probability for round 1 Canvas (rates 36.0 / 38.7 %, exposures 342 / 305: -14.0 to +29.0, 75 %) and github_signin (counts 331 of 635 and 414 of 665: +8.1 to +30.8) within 0.2 points; ranks and the tie-break; the clear rule (round 1: A faded, B clear, C faded; confirm: all clear; ablation round 4: all faded); validation errors; dodge keeps every point inside ±0.15 log units of its cluster median.
- `cd server && uv run ruff check . ../scripts` passes.
- You have opened every PNG and checked: no overlapping text, every label readable, nodes and lines as described, light and dark both correct.

## README changes (exact text)

Use `<picture>` so GitHub shows the dark PNG in dark mode.

1. Insert a new section right before `## Which whole app helps reviewers finish? · \`app_flow\``:

```markdown
## The experiment journey

Every stage asked one question of simulated reviewers sent through our
self-hosted Flagsmith, and its result decided the next stage. The charts are
drawn from [docs/charts/experiments.json](docs/charts/experiments.json) by
`make charts`.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/experiment-ladder-dark.png">
  <img alt="Eleven experiment stages from 26 to 29 November with the simulated reviewers in each, from 1,000 for the first app_flow round to 40,000 each for ablation and stacking, and the result of each stage that led to the next" src="docs/charts/experiment-ladder.png">
</picture>
```

2. In the `app_flow` section, right after numbered item 3 ("Stacking, 10,000 reviewers per round. ...") and before the paragraph that starts "Along the way", insert:

```markdown
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/rank-bump-dark.png">
  <img alt="Bump chart of the rank of A Guided, B Workbench and C Canvas on Journey completed in each of 21 rounds: the order shuffles in the 1,000-reviewer rounds, then Guided ranks first in the larger confirmation round and in all four ablation rounds" src="docs/charts/rank-bump.png">
</picture>
```

3. Right after the paragraph that ends "confirm a narrow result with a larger sample before rolling it out." insert:

```markdown
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/sample-size-dark.png">
  <img alt="Lift against control for every comparison against reviewers per variant on a log scale: intervals are wide at a few hundred reviewers per variant and narrow at thousands, and Canvas's flow view moves from an early +28% at 1,000 reviewers to -6% in the larger confirmation round" src="docs/charts/sample-size.png">
</picture>
```

Change nothing else in the README.
