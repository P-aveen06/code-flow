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

---

# Part 2: swap stacking (added 29 Nov)

Swap stacking is the newest stage. Three lanes run in parallel, each in its
own Flagsmith environment (lane A in Development, lanes B and C in copies of
it). A lane starts from one whole flow (its baseline). Each round tries the
other two flows' version of one piece against the lane's own; a swap is kept
only when Flagsmith gives it at least a 95% chance to beat the lane's own
piece on Journey completed. 10,000 simulated reviewers per round, each sender
with its own random seed. After all three lanes, the three mixed flows meet
in a face-off.

These charts are also going to be animated for the demo video, so every
chart must be able to render a partial state (see "Build steps").

## Data: `swap_stacking` in experiments.json

```json
"swap_stacking": {
  "status": "running",                 // "running" or "done"
  "reviewers_per_round": 10000,
  "threshold": 95,
  "pieces": [ { "id": "flow_view_layout", "label": "Flow view" }, ... ],   // lane round order, 11
  "lanes": [
    {
      "id": "a", "baseline": "a", "environment": "Development",
      "running": "colours",              // piece id of the round in progress, or null
      "rounds": [
        {
          "piece": "flow_view_layout", "round": "swap A1 rerun",
          "rates": { "a": 36.8, "b": 31.0, "c": 35.5 },        // Journey completed %, keyed by whose piece it is
          "exposures": { "a": 3339, "b": 3330, "c": 3331 },    // optional
          "win": { "b": 0.0, "c": 13.0 },                       // vs the lane's baseline piece
          "lift": { "b": [-15.8, -20.1, -11.5], "c": [...] },   // optional, [lift, low, high]
          "kept": "a"
        }
      ]
    },
    { "id": "b", "baseline": "b", "environment": "Lane B", ... },
    { "id": "c", "baseline": "c", "environment": "Lane C", ... }
  ],
  "faceoff": null                        // see the face-off chart for its shape
}
```

`chart_data.py` additions (tested):
- `lane_cells(data)`: for each lane, one cell per piece in `pieces` order with state `held` (kept == baseline), `swapped` (kept != baseline), `running` (piece == lane.running) or `pending`.
- Validation: every round's piece is in `pieces`; `kept` is one of a, b, c; a `swapped` cell must have win[kept] >= threshold, a `held` cell must have no challenger at or above it (raise with the lane and piece named).
- `swap_reviewers(data)`: rounds done × reviewers_per_round, plus the face-off's reviewers when present.
- `ladder` rows may now have `reviewers` (done so far) and `planned_reviewers`; the swap stacking row takes its `reviewers` from `swap_reviewers` when the row says `"reviewers": "from_swap"`.

## Chart 4: the three lanes (`swap-lanes.png`)

- Title: "Swap stacking: three lanes, run in parallel"
- Subtitle (wrap to 2 lines, 21 px, `muted`; move the legend down to fit): "Each lane starts from one whole flow in its own Flagsmith environment. Each round tries the other two flows' version of one piece; a swap stays only if Flagsmith is at least 95% sure it beats the lane's own."
- Legend (one row under the subtitle): the three flow dots and names; then a small held tile "Lane's own piece kept", a small swapped tile "Swap won (≥ 95%)", a small dashed tile "Running or next".
- Grid: 11 piece columns, x from 420 to 1560 (pitch 114). Column header above the first lane: round number ("1" … "11", 15 px Inter Medium, `muted`) and the piece label under it (17 px Inter Regular, `muted`, staggered on two baselines like the bump chart if neighbours would touch).
- Three lane rows, row centres at y 410, 620, 830 (adjust so the block sits between the headers at about y 300 and the footer).
- Lane label (x 64): a solid node (radius 22) in the baseline flow's colour with its letter in white, then to its right "Lane A" (26 px Inter SemiBold, `text`), "Starts from Guided" (19 px, `muted`) and "Flagsmith: Development" (17 px, `muted`) on three lines.
- Thin 1 px `grid` connector along each lane row behind the tiles (the lane's timeline).
- Cells, one per piece, tile 80 x 80 px with 14 px corners, centred on (column x, row centre - 18):
  - `held`: fill = baseline colour blended 18% over `bg`, 2.5 px ring in the baseline colour, the letter in `text` (28 px Inter Bold).
  - `swapped`: solid fill in the kept flow's colour, white letter, plus a 3 px `text` ring 5 px outside the tile, and a small pill above the tile, "swap", 14 px Inter SemiBold on `text` fill with `bg` letters.
  - `running`: 2 px dashed `muted` outline, no fill, "running" in 14 px `muted` in the middle.
  - `pending`: 1.5 px dashed `grid` outline, empty.
- Evidence under each finished tile (two lines, 15 px Inter Regular, `muted`, centred): for each challenger, a 6 px dot in its flow colour then "B 0%" style text (its win probability vs the lane's own, rounded to whole percent; write "<1%" and ">99%" at the ends). Challenger order: a, b, c, skipping the baseline.
- Right summary column, x 1620 to 1856, per lane, centred on the row: "8 of 11 rounds" (19 px Inter SemiBold, `text`), then "Swapped in:" and the list of swaps as "B's sign-in" (one per line, 17 px, `text`), or "No swaps so far" / "No swaps" (17 px, `muted`).
- Footer line 1: "Simulated reviewers: behaviour comes from simulator/experiments/app_flow.yaml, so these runs test the method and Flagsmith's analysis, not real users."
- Footer line 2: "10,000 reviewers per round, each sender with its own random seed. Percentages: Flagsmith's chance that a swap beats the lane's own piece on Journey completed."

## Chart 5: the face-off (`swap-faceoff.png`)

Shape of `swap_stacking.faceoff` once it has run (null until then):

```json
"faceoff": {
  "reviewers": 30000, "control": "a",
  "arms": {
    "a": { "rate": 36.9, "exposures": 10010 },
    "b": { "rate": 35.0, "exposures": 9990, "win": 1.0, "lift": [-5.1, -8.2, -2.0] },
    "c": { "rate": 36.0, "exposures": 10000, "win": 20.0, "lift": [-2.4, -5.6, 0.8] }
  },
  "winner": "a"
}
```

- Title: "Face-off: the three mixed flows, head to head"
- Subtitle: "Each mixed flow keeps the pieces its lane chose. One Flagsmith experiment, simulated reviewers."
- Three rows (mix A, mix B, mix C), centres at y 380, 590, 800.
- Left (x 64): the lane node (radius 22, baseline colour, white letter) and "Mixed flow A" (26 px Inter SemiBold), "from lane A" (17 px `muted`).
- Composition strip, x 380 to 1000: 11 tiles of 46 x 46 px (gap 10 px), one per piece in `pieces` order, coloured like the lane cells (`held` blended with ring, `swapped` solid with white letter, unknown = dashed `grid` outline). Piece labels above the first strip only, rotated 0, 14 px `muted`, abbreviated to fit 56 px (shrink; use the data label, e.g. "Flow view" may wrap to two lines).
- Result area, x 1080 to 1700, shared x axis for Journey completed from 30% to 40% (ticks every 2%, 18 px `muted`, 1 px `grid` gridlines, the axis drawn once under the last row with title "Journey completed"):
  - When `faceoff` is null: in each row a dashed `muted` rounded rectangle across the area with "Runs after the three lanes finish" (19 px Inter Medium, `muted`) centred in it.
  - When present: per arm a 2 px whisker for its 95% interval (computed from rate and exposures with the same delta method if `lift` is not given, as an absolute rate interval: rate ± 1.96 · sqrt(p (1 - p) / n)), a dot (radius 9, its lane colour, 2 px `bg` ring), and the value "36.9%" right of the whisker (20 px Inter SemiBold, `text`). Non-control arms also get "vs mix A: 1% to win" style text under the value (17 px `muted`).
- Winner badge at x 1720 to 1856 on the winner's row: a solid `text` pill with "Winner" in `bg`, 18 px Inter SemiBold; absent while `faceoff` is null.
- Footer line 1: the simulated-reviewers line as in chart 4. Footer line 2: "Mixed flows come from the three swap-stacking lanes; the face-off splits app_flow three ways and maps each ui_ piece to its lane's choice."

## Ladder changes

- The swap stacking row: if it has `planned_reviewers`, draw the planned length as a 1.5 px dashed `muted` outline from x 780 and the done part as the normal solid bar inside it; value label "120,000 of 330,000" (done of planned). Status `running` rows with a bar no longer show the "Running now" pill; put "Running now" as the result text instead when the row has no outcome.
- The bar scale stays linear to the largest of `reviewers` and `planned_reviewers`. Keep the 4 px minimum, so small stages stay visible.
- The totals line reads its numbers from `totals` as before (the data now says "so far").

## Build steps (for animating in the video)

Add `--steps DIR` to `build_charts.py`. For each chosen chart and theme it writes a numbered PNG sequence to `DIR/<chart>[-dark]/NN.png` (same 3840 x 2160 size), where each frame shows a little more:
- ladder: frame n shows the first n rows (the rest of the table is empty, headers and title always visible; the footer appears on the last frame).
- bump: frame n shows the first n columns (nodes and the lines between them; group headers appear with their first column; callouts appear with their column; the outcome panel on the last frame).
- intervals: frame 1 axes and noise band only, then one frame per stage in this order: earlier experiments, best of three + per-piece points, confirmation, ablation, stacking; tracks and their labels on the last two frames.
- lanes: frame n shows rounds 1..n in all three lanes at once (the lanes run in parallel); cells beyond n are `pending`.
- faceoff: frame 1 rows and strips only, frame 2 with results (only when the face-off has run).

Also add `--svg`: save each chart as an SVG next to its PNG with text kept as paths (`svg.fonttype = "path"`), and give the main parts stable ids with `set_gid` so they can be animated: `row-03` (ladder), `col-07`, `node-b-07`, `line-a-06-07` (bump), `tile-b-04` (lane, round), `strip-c` and `arm-c` (face-off), `title`, `legend`, `footer`. Do not commit the step frames or SVGs; `docs/charts/` keeps only the PNGs.

## README changes for part 2 (exact text)

Right before the line that starts `**Flow A (Guided) is the pick**`, insert:

```markdown
**Swap stacking, running now.** Three lanes run in parallel, each in its own
Flagsmith environment and each starting from one whole flow. Every round tries
the other two flows' version of one piece, and a swap stays only when Flagsmith
is at least 95% sure it beats the lane's own piece. The three mixed flows then
meet in a face-off.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/swap-lanes-dark.png">
  <img alt="Three swap-stacking lanes, one per starting flow, with one tile per piece showing whose version each lane kept: lane A kept Guided's pieces except Workbench's sign-in, and lanes B and C took Guided's flow view" src="docs/charts/swap-lanes.png">
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/swap-faceoff-dark.png">
  <img alt="The three mixed flows side by side, each with the pieces its lane kept; the face-off result appears here once it has run" src="docs/charts/swap-faceoff.png">
</picture>
```

---

# Part 3: method map (`method-map.png`)

Paveen's brief: explain the concept, not the numbers. Experiments run at
different levels and are combined; then a parallel trail of experiments; then
a final check; and the best mix of flow comes out. This chart is a concept
diagram that will be animated in the demo video, panel by panel.

The metaphor: **each flow is a cylinder of 11 segments**, one segment per
piece, in journey order (`method.journey_order`), coloured by whose version of
the piece it uses (`flow_a`, `flow_b`, `flow_c`). Every piece is its own `ui_*`
flag in Flagsmith, so segments can be switched off or swapped.

Data: `method` in experiments.json (panel titles, captions, scale lines,
results, arrow labels, feature experiments, key pieces), `swap_stacking` for
the lanes, and `bump` round 1 for the whole-flow rates. Piece labels come from
`swap_stacking.pieces`. Never hard-code text that is in the data.

## The cylinder primitive (`draw_cylinder`)

`draw_cylinder(c, x, y, length, height, segments, gid)`, where (x, y) is the
centre of the left end and each segment is
`{"piece": id, "fill": colour or None, "state": "solid" | "faded" | "off" | "pending" | "running", "ring": bool}`.

- Body: `length` split into 11 equal segments, `height` tall. 2 px `bg` gap between segments.
- `solid`: the colour. `faded`: the colour blended 30% over `bg`. `off`: `grid` fill. `pending`: no fill, 1.5 px dashed `muted` outline. `running`: like `faded` plus a 2.5 px dashed `text` outline.
- Left end cap: a half-ellipse (width = height × 0.32) in the first segment's fill darkened 15%. Right end: a full ellipse face (same width) in the last segment's fill lightened 12%, with a 1.5 px rim darkened 15%. For `pending` or `off` ends use the outline / `grid` style.
- Depth: a top sheen, white at 18% alpha (light theme) or 8% (dark), over the top 28% of the body, clipped to the body.
- `ring: true`: a 3 px `text` outline around that segment, 3 px outside it.
- Give the group and each segment gids: `cyl-<gid>` and `seg-<gid>-<piece>`.

## Layout (1920 x 1080)

- Title: "From single flags to the best mixed flow"
- Subtitle (wrap to 2 lines if needed, 21 px `muted`): "Each flow is a cylinder of 11 pieces, and every piece has its own Flagsmith flag. We tested ideas inside pieces, then whole cylinders, then single pieces, then swapped pieces in three parallel lanes, and let the mixed flows meet."
- Five panels, each a `band` rounded rectangle (16 px corners), with a header inside at its top-left: a number badge (circle radius 17, `text` fill, number in `bg`, 18 px Inter Bold), the panel `title` to its right (25 px Inter SemiBold, `text`), the `caption` under it (17 px, `muted`, wrap to the panel width - 40), and the `scale` (16 px Inter Medium, `muted`) on the right end of the title line, right-aligned.
- Top row, y 196 to 566: panel 1 x 64–604, panel 2 x 640–1196, panel 3 x 1232–1856.
- Bottom row, y 606 to 1000: panel 4 x 64–1290, panel 5 x 1326–1856.
- Arrows between panels: 2.5 px `muted` with a filled head: 1 → 2 and 2 → 3 horizontally across the gaps at y 381; 3 → 4 from panel 3's bottom edge (x 1320) curving down-left to panel 4's top edge (x 1200); 4 → 5 horizontally at y 803. Put each `arrows[i]` label (15 px Inter Medium, `muted`, on a `bg` box with 4 px padding) at the arrow's middle; labels for 1 → 2 and 2 → 3 sit above their arrows and may wrap to 2 lines of at most 110 px. The 3 → 4 arrow uses `arrows[1]`, the 4 → 5 arrow uses `arrows[2]`, the 1 → 2 arrow has no label, and 2 → 3 uses `arrows[0]`.

### Panel 1: Inside a piece
- For each of `method.feature_experiments` (three rows, starting 70 px under the caption, 72 px apart): the row label "<label> · <flag>" (16 px Inter Medium, `muted`, e.g. "Diff style · flow_view") and, under it, one pill per variant (16 px Inter Regular, 30 px tall, 14 px horizontal padding, 8 px gaps). The winner pill: `text` fill, `bg` text, with "✓ " before its name. Other pills: 1.5 px `grid` outline, `muted` text.
- A small segment glyph left of each row (a 26 x 30 px slice of a cylinder in `neutral`) and the piece name under it in 13 px `muted` ("Flow view", "Sign-in"), to show which piece the experiment lives in.
- Panel `result` at the bottom-left (18 px Inter Medium, `text`).

### Panel 2: Whole flows
- Three cylinders, all segments `solid` in their flow colour, length 330, height 40, left end at x 720, centres 110, 170 and 230 px under the panel top... use y 330, 400, 470.
- Left of each: a node (radius 15, flow colour, white letter) at x 690. Right of each: the round-1 Journey completed rate from the bump `best_of_three` column ("36.0%", 18 px Inter SemiBold, `text`), and for Workbench an "out" pill (15 px, `muted` outline) after it.
- A thin `muted` bracket joining A and C at the right with "too close" (14 px `muted`).
- Panel `result` at the bottom-left (18 px Inter Medium).

### Panel 3: Piece by piece
- Two cylinders, length 420, height 40, left end x 1300, at y 352 ("Ablation") and y 452 ("Stacking"); a 15 px Inter SemiBold `muted` label above each.
- Ablation: every segment `solid` in `neutral` except the `key_pieces`, which are `off` with `ring: true`. Text under it: `ablation` (16 px, `text`, wrapped to 500 px).
- Stacking: every segment `faded` in `neutral` except the `key_pieces`, which are `solid` in `flow_a` with `ring: true`. Text under it: `stacking` (16 px, `text`).
- Small piece labels (13 px `muted`) above the ablation cylinder for the four key pieces only, centred on their segments, staggered if they touch.

### Panel 4: Three lanes in parallel
- Piece labels row above the first lane: every piece in journey order, centred on its segment, 14 px `muted`, wrapped to two lines (e.g. "Repo / details").
- Three lanes at y 760, 845, 930 (adjust to fit under the labels): left block at x 96: node (radius 16, the lane's baseline colour, white letter), "Lane A" (19 px Inter SemiBold) and the environment name ("Development", "Lane B", "Lane C", 14 px `muted`) under it.
- Cylinder per lane: left end x 300, length 860, height 44. Segment state from the lane's rounds: a finished round → `solid` in the kept flow's colour, with `ring: true` when the kept flow differs from the lane's baseline (a swap); the lane's `running` piece → `running` in the baseline colour; untested → `faded` in the baseline colour.
- Above each swapped segment, a small pill "swap" (13 px Inter SemiBold, `text` fill, `bg` text) touching the segment's top.
- Right of each cylinder (x 1185): "8 / 11" (16 px Inter Medium, `muted`), the lane's finished rounds out of the piece count.
- A vertical `muted` bracket left of the three cylinders (x 284) joining them, with "in parallel" written vertically beside it (14 px `muted`, rotated 90°).

### Panel 5: Face-off
- Three small mixed cylinders, length 300, height 28, left end x 1400, at y 700, 750, 800, each from its lane exactly as in panel 4 but with untested segments `faded` and no pills, gids `mix-a`, `mix-b`, `mix-c`; a node (radius 11, baseline colour, white letter) left of each at x 1378.
- Three thin `muted` lines converge from the right ends of the mixes to the top of the big cylinder.
- Big cylinder "Best mixed flow" (gid `best-mix`): length 380, height 52, left end x 1400, centre y 905. While `swap_stacking.faceoff` is null: all segments `pending`, with a large "?" (40 px Inter Bold, `muted`) centred on it, and `placeholder` text under it (16 px `muted`). When the face-off has a `winner`: the winner's mix, segments `solid`, plus "Mix <letter> wins" (18 px Inter SemiBold) under it.
- Label `best` above the big cylinder's left end (17 px Inter SemiBold, `text`).

## Footer
- Line 1 (y 1030): the simulated-reviewers line ("Simulated reviewers: behaviour comes from the simulator's assumptions, so these runs test the method and Flagsmith's analysis, not real users.").
- Line 2 (y 1054): "Each cylinder is one flow: 11 segments, one per piece, coloured by whose version it uses. Every piece is its own ui_* flag in Flagsmith."

## Steps and SVG
- `--steps`: frame 1 = title + panel 1; frame 2 adds panel 2 and arrow 1 → 2; frame 3 adds panel 3 and arrow 2 → 3; frame 4 adds panel 4 and arrow 3 → 4; frame 5 adds panel 5, arrow 4 → 5 and the footer.
- `--svg` gids: `panel-1` … `panel-5`, `arrow-1-2` … `arrow-4-5`, the cylinder and segment gids above, `title`, `footer`.
- Add `method` to `--only` and to the default chart list; output `docs/charts/method-map.png` and `-dark.png`.
- Tests in test_chart_data.py for the pure parts: the lane segment states (solid / ring on a swap / running / faded), the mix segments, and validation that `journey_order` and `key_pieces` name real pieces.

## README
In the section "## The experiment journey", put this picture right after the paragraph and before the ladder picture:

```markdown
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/charts/method-map-dark.png">
  <img alt="Concept map of the method: each flow is a cylinder of 11 pieces; feature flags test ideas inside a piece, app_flow compares whole cylinders, ui flags switch single pieces off and on, three lanes swap pieces in parallel in three Flagsmith environments, and the three mixed flows meet in a face-off to find the best mixed flow" src="docs/charts/method-map.png">
</picture>
```

---

# Part 4: final lane data (29 Nov, 07:45 UTC)

All 33 lane rounds are in experiments.json. Lanes B and C ran rounds 1–5 one at a time, then rounds 6–11 as ONE combined round per lane (six pieces split at once, each its own Flagsmith experiment, 10,000 reviewers), in clean environments "Lane B2" / "Lane C2". Those rounds carry `"combined": true`, an `environment`, and share one `round` label.

Changes:
- `swap_reviewers`: count each distinct `round` label once (B's and C's combined rounds count 10,000 each). If the ladder row has an explicit number in `reviewers` (it now says 180,000: lane A 110,000, lanes B and C 50,000 + 10,000 each; the 20,000 sent into the broken B6/C6 rounds counted nobody), use that instead of computing.
- Swap lanes chart: over each lane's combined tiles, draw a thin `muted` bracket (1.5 px, 6 px ticks) just above the tiles with "one combined round, 10,000 reviewers" (14 px `muted`) centred on it. Lane subtitles use the lane's `environment` text. Add footer line 3 (y 1054, 15 px `muted`, shrink to fit): `swap_stacking.note`.
- Method map, panel 4: the same thin bracket over the combined segments of lanes B and C (no text, or "combined" in 13 px if it fits). Lane subtitles use `environment` (shrink to fit the left block).
- Ladder: the swap stacking row now has `status: done`, no `planned_reviewers`, and an outcome; draw it as a normal done row.
- Tests: distinct-round counting, the bracket helper (which tile indexes are combined per lane).

---

# Part 5: face-off results and final totals (29 Nov, 10:50 UTC)

The face-off ran twice: an early 10,000-reviewer round (C's mix ahead at 96.3%), then a 30,000 confirmation in three batches with separate seeds (A and C level, B behind). `swap_stacking.faceoff` now holds the confirmation in the Part 2 shape, plus `seeds`, `secondary`, `verdict` and `early` (same shape as the arms block, with its own `reviewers` and `control`). Wording rule: call the 10,000 round an "early result" that the larger sample made more accurate; never "luck", "chance" or "fluke", and never say Flagsmith was wrong.

## Face-off chart
- Subtitle: "Each mixed flow keeps the pieces its lane chose. An early 10,000-reviewer result, made more accurate with 30,000."
- Legend, baseline y 176, from x 64, like the other charts: a hollow dot (r 8, 2 px `muted` ring) + "10,000 reviewers: early result", then a solid `muted` dot + "30,000 reviewers: confirmation, three seeds" (20 px Inter Regular, `muted`).
- Per row, two result lines: early at y − 46, confirmation at y − 2 (the composition strip stays where it is).
  - Early: 1.5 px whisker at alpha 0.45 in the lane colour, hollow dot (r 8, 2 px ring in the lane colour, `bg` fill), and the value "35.7%" right of the whisker (16 px Inter Regular, `muted`).
  - Confirmation: as Part 2 (2 px whisker, solid dot r 9, value 20 px SemiBold). The text under it reads "vs mix A: 46% to win · early 96%" for non-control arms (17 px `muted`).
  - Small row tags right-aligned at x 1068: "10,000" on the early line and "30,000" on the confirmation line (14 px `muted`).
  - All labels keep the `bg` box and must not run into the winner column (x ≥ 1710).
- Under each composition strip (x 403, baseline y + 44, 16 px Inter Regular): the `secondary` metrics for that mix, "Diff understood 61.8% · Dead clicks 1.2 · Import completed 78.1%", in `text` on the winner's row and `muted` on the others.
- Winner badge: aligned with the confirmation line (centre y − 2). Under it, `verdict` (15 px `muted`, wrapped to 136 px, left-aligned at x 1720); it must end above the next row's early line.
- Steps: frame 1 strips only, frame 2 adds the early results (with the axis), frame 3 adds the confirmation, secondary metrics, badge and verdict. The step count is 3 when `early` is present, else 2.
- SVG gids: `early-a` / `arm-a` (and b, c), `winner`, `verdict`.

## Bump chart
- When `faceoff.early` exists, the "Face-off: mixed flows" group gets two columns: "10,000" (from `early`) and "30,000" (from the confirmation). Group sample text: "mixed flows". The early column has `callout: "faceoff_early"` and the confirmation column `callout: "faceoff_confirm"` (texts in `bump.callouts`). Ranks and clear flags come from each column's rates and win probabilities vs A, as for every other column.
- The outcome panel now reads `Mix A` with three lines; check it still fits its band (shrink lines to 17 px if needed).

## Method map
- Panel 4 caption is longer now (it explains the bracket): wrap it to the panel's width, two lines max, shrink to 15 px if needed.
- Panel 5: with `winner` set, the big cylinder shows mix A solid, "Mix A wins" (18 px Inter SemiBold) under it, then the panel's `winner_note` (15 px `muted`). Scale text from the panel's `scale`.

## Ladder and totals
- The face-off row is a normal done row (40,000, its outcome).
- Totals line: write "so far" only when `totals.final` is not true. With the data now: "398,500 simulated reviewers · 1,200,000+ flag requests · more than 24× the 50,000 requests a month on Flagsmith Cloud …" (keep the rest of the existing sentence).

## README (on this branch)
- Line with the method-map alt: replace "three lanes swap pieces in parallel in three Flagsmith environments, and the three mixed flows meet in a face-off to find the best mixed flow" with "three lanes swap pieces in parallel, each in its own Flagsmith environment, and the three mixed flows meet in a face-off: Guided with Workbench's sign-in wins".
- swap-faceoff alt: "The three mixed flows side by side, each with the pieces its lane kept, and their Journey completed rates: at 10,000 reviewers Canvas's mix led, and with 30,000 Guided's and Canvas's mixes are level at 37.0% and 36.9%, with Guided's mix ahead on understanding the diff and on dead clicks, so it is the pick".

## Tests
- bump_data with `early`: two face-off columns with the right ranks (early C, A, B; confirmation A, C, B) and clear flags (early C clear, B not; confirmation B clear, C not).
- Totals text without "so far" when final.
- Face-off step count 3 with `early`.
