"""Render experiment charts in both themes, with optional animation frames and SVGs."""

import argparse
import math
import os
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import combinations, pairwise
from pathlib import Path

# Keep plotting caches writable in restricted development environments.
os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "code-flow-matplotlib"))
os.environ.setdefault("XDG_CACHE_HOME", str(Path(tempfile.gettempdir()) / "code-flow-cache"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from chart_data import (
    Point,
    bump_data,
    clear_flags,
    combined_tile_indexes,
    dodge,
    faceoff_interval,
    faceoff_step_count,
    interval_points,
    ladder_rows,
    ladder_totals_text,
    lane_cells,
    load_data,
    method_lane_segments,
    method_mix_segments,
    method_pieces,
    ranks,
)
from matplotlib import font_manager
from matplotlib.artist import Artist
from matplotlib.axes import Axes
from matplotlib.backend_bases import RendererBase
from matplotlib.colors import to_rgb
from matplotlib.figure import Figure
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, PathPatch, Wedge
from matplotlib.path import Path as PlotPath
from matplotlib.text import Text
from matplotlib.ticker import FixedLocator, FuncFormatter
from matplotlib.transforms import Bbox


@dataclass
class Canvas:
    """Figure, design-coordinate axes, theme colors and bundled fonts."""

    fig: Figure
    ax: Axes
    colors: dict[str, str]
    fonts: dict[str, FontProperties]

    def text(
        self,
        x: float,
        y: float,
        label: str,
        size: float = 19,
        weight: str = "Regular",
        color: str = "text",
        width: float | None = None,
        wrap: bool = False,
        minimum: float | None = None,
        balanced: bool = False,
        **kwargs,
    ) -> Text:
        artist = self.ax.text(
            x,
            y,
            label,
            fontsize=size * 0.72,
            fontproperties=self.fonts[weight],
            color=self.colors.get(color, color),
            zorder=4,
            **{"va": "baseline", **kwargs},
        )
        renderer = self.fig.canvas.get_renderer()
        if width and balanced:
            artist.set_text(balanced_lines(artist, label, width, renderer))
        elif width and wrap:
            lines = []
            for paragraph in label.split("\n"):
                line = ""
                for word in paragraph.split():
                    candidate = f"{line} {word}".strip()
                    artist.set_text(candidate)
                    if artist.get_window_extent(renderer).width > width * 2 and line:
                        lines.append(line)
                        line = word
                    else:
                        line = candidate
                lines.append(line)
            artist.set_text("\n".join(lines))
        if width:
            while artist.get_window_extent(renderer).width > width * 2:
                size -= 0.25
                if minimum is not None and size < minimum:
                    break
                artist.set_fontsize(size * 0.72)
        if "\n" in artist.get_text() and artist.get_va() == "baseline":
            artist.set_va("top")
            artist.set_y(y - size * 0.8)
        return artist

    def line(
        self, xs: list, ys: list, color: str = "grid", width: float = 1, **kwargs
    ) -> list[Line2D]:
        return self.ax.plot(
            xs,
            ys,
            color=self.colors.get(color, color),
            lw=width * 0.72,
            solid_capstyle="round",
            zorder=0.5,
            **kwargs,
        )

    def circle(self, x: float, y: float, radius: float, fill: str, **kwargs) -> Circle:
        patch = Circle((x, y), radius, facecolor=fill, zorder=3, **kwargs)
        self.ax.add_patch(patch)
        return patch

    def panel(
        self,
        x: float,
        y: float,
        width: float,
        height: float,
        fill: str,
        radius: float = 4,
        **kwargs,
    ) -> FancyBboxPatch:
        patch = FancyBboxPatch(
            (x, y),
            width,
            height,
            boxstyle=f"round,pad=0,rounding_size={radius}",
            facecolor=fill,
            zorder=3,
            **kwargs,
        )
        self.ax.add_patch(patch)
        return patch


class SvgGroup(Artist):
    """Keep related artists together under a stable SVG group without rasterizing."""

    def __init__(self, artists: list[Artist], gid: str) -> None:
        super().__init__()
        self.artists = artists
        self.set_zorder(3)
        self.set_gid(gid)

    def draw(self, renderer: RendererBase) -> None:
        renderer.open_group("chart", gid=self.get_gid())
        for artist in sorted(self.artists, key=lambda item: item.get_zorder()):
            artist.draw(renderer)
        renderer.close_group("chart")


@contextmanager
def svg_group(c: Canvas, gid: str) -> Iterator[None]:
    before = set(c.ax.get_children())
    yield
    artists = [artist for artist in c.ax.get_children() if artist not in before]
    for artist in artists:
        artist.remove()
        artist.set_figure(c.fig)
        artist.axes = c.ax
    c.ax.add_artist(SvgGroup(artists, gid))


def balanced_lines(artist: Text, label: str, width: float, renderer: RendererBase) -> str:
    """Prefer punctuation breaks, then balance the fewest fitting lines."""
    words = label.split()
    widths = {}
    for start in range(len(words)):
        for end in range(start + 1, len(words) + 1):
            artist.set_text(" ".join(words[start:end]))
            widths[start, end] = artist.get_window_extent(renderer).width / 2
    for count in range(1, len(words) + 1):
        best, best_score = None, (math.inf, math.inf)
        for breaks in combinations(range(1, len(words)), count - 1):
            ends = (0, *breaks, len(words))
            lengths = [widths[a, b] for a, b in pairwise(ends)]
            if max(lengths) > width:
                continue
            mean = sum(lengths) / count
            punctuation = sum(words[index - 1].endswith((":", ",")) for index in breaks)
            score = (-punctuation, sum((length - mean) ** 2 for length in lengths))
            if score < best_score:
                best_score = score
                best = "\n".join(" ".join(words[a:b]) for a, b in pairwise(ends))
        if best is not None:
            return best
    return label


def make_canvas(theme: str, fonts: dict[str, FontProperties]) -> Canvas:
    tokens = ["bg", "text", "muted", "grid", "band", "flow_a", "flow_b", "flow_c", "neutral"]
    palette = (
        "#FFFFFF #17151F #5A5670 #E6E3F0 #F3F2F8 #5B3DF5 #E8590C #0E9F8A #8E8AA3"
        if theme == "light"
        else "#131218 #EDEBF5 #A29EB6 #2B2935 #1E1C27 #8B78FF #E2621F #14AE97 #6F6A85"
    )
    colors = dict(zip(tokens, palette.split()))
    fig = plt.figure(figsize=(19.2, 10.8), dpi=200, facecolor=colors["bg"])
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, 1920), ylim=(1080, 0))
    ax.axis("off")
    ax.set_zorder(2)
    return Canvas(fig, ax, colors, fonts)


def frame(c: Canvas, title: str, subtitle: str) -> None:
    c.text(64, 84, title, 46, "Display").set_gid("title")
    c.text(64, 124, subtitle, 22, color="muted", width=1536, minimum=20)
    c.text(1856, 84, "code-flow × Flagsmith", 20, "Medium", "muted", ha="right")


def footers(c: Canvas, lines: list[str], ys: list[int]) -> None:
    with svg_group(c, "footer"):
        for line, y in zip(lines, ys):
            c.text(64, y, line, 17, color="muted", width=1792)


def ladder_chain(c: Canvas, rows: list[dict], height: float) -> list[float]:
    """Connect the app-flow stages with dots and downward arrows."""
    centres = [
        206 + (i + 0.5) * height for i, row in enumerate(rows) if row["family"] == "app_flow"
    ]
    if not centres:
        return centres
    c.line([146, 146], [centres[0], centres[-1]], "flow_a", 2)
    for index, y in enumerate(centres):
        c.circle(146, y, 6, c.colors["bg"])
        c.circle(146, y, 4, c.colors["flow_a"])
        if index:
            middle = (centres[index - 1] + y) / 2
            c.ax.add_patch(
                FancyArrowPatch(
                    (146, middle - 5),
                    (146, middle + 5),
                    arrowstyle="-|>",
                    mutation_scale=7,
                    color=c.colors["flow_a"],
                )
            )

    return centres


def ladder_result(c: Canvas, row: dict, centre: float, maximum: int) -> None:
    """Draw a reviewer bar or an upcoming-stage outline."""
    if row.get("reviewers") or (row["status"] == "running" and row.get("planned_reviewers")):
        done = row.get("reviewers") or 0
        planned = row.get("planned_reviewers")
        length = max(4, done / maximum * 480) if done else 0
        fill = c.colors["flow_a" if row["family"] == "app_flow" else "neutral"]
        if planned:
            c.panel(
                780,
                centre - 12,
                max(4, planned / maximum * 480),
                24,
                "none",
                edgecolor=c.colors["muted"],
                linewidth=1.5 * 0.72,
                linestyle="--",
            )
        if done:
            c.panel(780, centre - 12, length, 24, fill, linewidth=0)
            c.ax.add_patch(
                plt.Rectangle(
                    (780, centre - 12), min(4, length), 24, facecolor=fill, linewidth=0, zorder=3
                )
            )
        label = (
            f"{done:,} of {planned:,}" if planned else f"{done:,}" + row.get("reviewers_note", "")
        )
        value = c.text(
            790 + length,
            centre,
            label,
            20,
            "SemiBold",
            va="center",
        )
        if planned:
            value.set_bbox({"facecolor": c.colors["bg"], "edgecolor": "none", "pad": 4 * 0.72})
            outline_end = 780 + max(4, planned / maximum * 480)
            label_width = value.get_window_extent(c.fig.canvas.get_renderer()).width / 2
            if 790 + length + label_width > outline_end:
                value.set_x(outline_end + 10)
        result = row.get("outcome") or (
            "Running now" if row["status"] == "running" else "Results land here"
        )
        c.text(1360, centre, result, 19, width=496, wrap=True, va="center")
    else:
        c.panel(
            780, centre - 12, 150, 24, "none", edgecolor=c.colors["muted"], linewidth=1.5 * 0.72
        )
        c.text(
            855,
            centre,
            "Running now" if row["status"] == "running" else "Next",
            17,
            "Medium",
            "muted",
            ha="center",
            va="center",
        )
        c.text(1360, centre, "Results land here", 19, color="muted", va="center")


def ladder_row(
    c: Canvas, row: dict, centre: float, height: float, maximum: int, first: bool
) -> None:
    """Draw one stage, its row divider and result."""
    c.line([64, 1856], [centre + height / 2] * 2)
    c.text(64, centre, row["date"], 18, "Medium", "muted", va="center")
    if first:
        c.text(64, centre + 27, "app_flow", 15, "SemiBold", "muted")
    c.text(170, centre - 4, row["name"], 23, "SemiBold", width=580)
    c.text(170, centre + 20, row["question"], 18, color="muted", width=580)
    ladder_result(c, row, centre, maximum)


def ladder_footer(c: Canvas, data: dict) -> None:
    """Draw reviewer totals and the fixed ladder footnotes."""
    c.text(
        64,
        1000,
        ladder_totals_text(data["totals"]),
        22,
        "SemiBold",
        width=1792,
    )
    lines = [
        (
            "Simulated reviewers: behaviour comes from the simulator's assumptions, so these "
            "runs test the method and Flagsmith's analysis, not real users."
        )
    ]
    if any(row.get("reviewers_note") for row in data["ladder"]):
        lines.append("*" + data["seed_caveat"])
    footers(c, lines, [1030, 1054])


def ladder(c: Canvas, data: dict, step: int | None = None) -> None:
    """Draw the stage ladder from reviewer counts and outcomes."""
    frame(
        c,
        "Every experiment, and what it led to",
        "Simulated reviewers sent through our self-hosted Flagsmith, 26–29 Nov 2026. "
        "Each stage's result decided the next one.",
    )
    for x, label in [(170, "Stage"), (780, "Simulated reviewers"), (1360, "Result")]:
        c.text(x, 188, label, 17, "SemiBold", "muted")
    rows = ladder_rows(data)
    height = (930 - 206) / len(rows)
    maximum = max(max(row["reviewers"] or 0, row.get("planned_reviewers", 0)) for row in rows)
    visible = rows[:step]
    centres = ladder_chain(c, visible, height)
    for index, row in enumerate(visible):
        centre = 206 + (index + 0.5) * height
        with svg_group(c, f"row-{index + 1:02d}"):
            ladder_row(c, row, centre, height, maximum, bool(centres) and centre == centres[0])
    if step is None or step >= len(rows):
        ladder_footer(c, data)


def blend(color: str, bg: str) -> tuple:
    return tuple(0.18 * a + 0.82 * b for a, b in zip(to_rgb(color), to_rgb(bg)))


def legend(c: Canvas, entries: list[tuple[str, str]], interval: bool = False) -> None:
    x = 64
    for token, label in entries:
        c.circle(x + 9, 169, 9, c.colors[token])
        artist = c.text(x + 28, 176, label, 22, "Medium")
        x += 28 + artist.get_window_extent(c.fig.canvas.get_renderer()).width / 2 + 36
    x += 20
    for solid, label in [
        (True, "Interval clears zero" if interval else "Clear gap to A (≥ 95%)"),
        (False, "Too close to call"),
    ]:
        c.circle(
            x + 11,
            169,
            8 if interval else 11,
            (
                c.colors["muted"]
                if solid
                else c.colors["bg"]
                if interval
                else blend(c.colors["muted"], c.colors["bg"])
            ),
            edgecolor=c.colors["muted"],
            linewidth=0.72,
        )
        if not interval:
            c.text(
                x + 11,
                169,
                "1",
                14,
                "Bold",
                ha="center",
                va="center",
                color="white" if solid else "text",
            )
        artist = c.text(x + 30, 176, label, 20, color="muted")
        x += 30 + artist.get_window_extent(c.fig.canvas.get_renderer()).width / 2 + 36


def bump_headers(
    c: Canvas,
    groups: list[dict],
    columns: list[dict],
    xs: list[float],
    visible: int | None = None,
) -> None:
    seen_groups = {column["group"] for column in columns[:visible]}
    for group in groups:
        if group["id"] not in seen_groups:
            continue
        positions = [x for x, col in zip(xs, columns) if col["group"] == group["id"]]
        if not positions:
            continue
        left, right = min(positions) - 22, max(positions) + 22
        width = right - left + (120 if len(positions) == 1 else 0)
        label = c.text(
            (left + right) / 2,
            248,
            group["label"],
            21,
            "SemiBold",
            ha="center",
            width=width,
            balanced=True,
        )
        extra = label.get_text().count("\n") * 24
        label.set_y(label.get_position()[1] - extra)
        c.text((left + right) / 2, 274, group["sample"], 19, color="muted", ha="center")
        c.line([left, right], [288, 288], width=2)
    # Labels on alternating baselines must also fit alongside same-tier neighbours.
    for index, (x, column) in enumerate(zip(xs[:visible], columns[:visible])):
        c.text(
            x,
            326 + 24 * (index % 2),
            column["label"],
            17,
            color="muted",
            ha="center",
            width=102,
            minimum=15,
        ).set_gid(f"col-{index + 1:02d}")


def padded_box(box: Bbox, gap: float) -> Bbox:
    """Expand a display-coordinate rectangle by a design-pixel clearance."""
    return Bbox.from_extents(box.x0 - gap * 2, box.y0 - gap * 2, box.x1 + gap * 2, box.y1 + gap * 2)


def callout_leader(c: Canvas, x: float, artist: Text) -> Bbox:
    """Return the measured display bounds of a callout's vertical leader."""
    top = c.ax.transData.transform((x, 730))
    bottom = c.ax.transData.transform((x, artist.get_position()[1] - 22))
    return Bbox.from_extents(top[0], bottom[1], top[0], top[1])


def bump_callouts(c: Canvas, data: dict, columns: list[dict], xs: list[float]) -> None:
    """Place balanced callouts with measured text and leader clearances."""
    placed = []
    renderer = c.fig.canvas.get_renderer()
    callouts = [
        (x, column["callout"])
        for x, column in zip(xs, columns)
        if column.get("callout") and column["callout"] != "stacking_kept"
    ]
    for index, (x, key) in enumerate(callouts):
        # Leave clearance for the next leader, even when it needs a lower tier.
        next_x = callouts[index + 1][0] if index + 1 < len(callouts) else math.inf
        right_edge = 1856 if key == "faceoff_confirm" else 1600
        left_width = min(300, right_edge - (x - 10), next_x - 25 - (x - 10))
        previous_x = callouts[index - 1][0] if index else -math.inf
        right_width = min(300, x + 10 - (previous_x + 25))
        if right_width < 180:
            right_width = 300
        for tier in range(4):
            # On lower tiers, favor the side with more room next to the leaders.
            align_right = left_width < 180 or (tier > 0 and right_width >= left_width)
            artist = c.text(
                x + 10 if align_right else x - 10,
                790 + 80 * tier,
                data["bump"]["callouts"][key],
                19,
                "Medium",
                width=right_width if align_right else left_width,
                balanced=True,
                ha="right" if align_right else "left",
            )
            box = artist.get_window_extent(renderer)
            leader = callout_leader(c, x, artist)
            collision = any(
                padded_box(other, 24).overlaps(box)
                or padded_box(other, 24).overlaps(leader)
                or padded_box(other_leader, 24).overlaps(box)
                for other, other_leader in placed
            )
            if not collision:
                break
            artist.remove()
        else:
            raise ValueError("Callouts cannot fit with 24 design pixels of clearance")
        placed.append((box, leader))
        c.line([x, x], [730, artist.get_position()[1] - 22], "muted", 1.5)


def outcome_panel(c: Canvas, data: dict) -> None:
    outcome = data["bump"]["outcome"]
    last_line = c.text(1753, 511, outcome["title"], 24, "SemiBold", ha="center", width=206)
    for i, line in enumerate(outcome["lines"]):
        last_line = c.text(
            1753, 544 + i * 25, line, 19, color="muted", ha="center", width=206, minimum=17
        )
    text_bottom = last_line.get_window_extent(c.fig.canvas.get_renderer()).y0
    _, bottom = c.ax.transData.inverted().transform((0, text_bottom))
    top = 396
    c.panel(1640, top, 226, bottom + 24 - top, c.colors["band"], 12, linewidth=0)
    c.circle(1753, 450, 30, c.colors[f"flow_{outcome['flow']}"])
    c.text(
        1753,
        450,
        data["flows"][outcome["flow"]]["letter"],
        26,
        "Bold",
        color="white",
        va="center",
        ha="center",
    )


def bump_lines(
    c: Canvas, data: dict, flow: str, color: str, xs: list, ys: list, clears: list
) -> None:
    """Draw the starting flow label and smooth rank connections."""
    c.text(
        236,
        ys[0],
        f"{data['flows'][flow]['letter']} {data['flows'][flow]['name']}",
        24,
        "SemiBold",
        ha="right",
        va="center",
    )
    for i in range(1, len(xs)):
        middle = (xs[i - 1] + xs[i]) / 2
        path = PlotPath(
            [(xs[i - 1], ys[i - 1]), (middle, ys[i - 1]), (middle, ys[i]), (xs[i], ys[i])],
            [PlotPath.MOVETO] + [PlotPath.CURVE4] * 3,
        )
        c.ax.add_patch(
            PathPatch(
                path,
                gid=f"line-{flow}-{i:02d}-{i + 1:02d}",
                facecolor="none",
                edgecolor=color,
                lw=4 * 0.72,
                capstyle="round",
                zorder=2,
                alpha=1 if clears[i - 1][flow] and clears[i][flow] else 0.4,
            )
        )


def bump_nodes(
    c: Canvas, flow: str, color: str, xs: list, ys: list, positions: list, clears: list
) -> None:
    """Draw solid or faded numbered nodes over rank connections."""
    for i, (x, y) in enumerate(zip(xs, ys)):
        with svg_group(c, f"node-{flow}-{i + 1:02d}"):
            c.circle(x, y, 25, c.colors["bg"])
            clear = clears[i][flow]
            c.circle(
                x,
                y,
                21,
                color if clear else blend(color, c.colors["bg"]),
                edgecolor=color,
                linewidth=0 if clear else 2.5 * 0.72,
            )
            number = c.text(
                x,
                y,
                str(positions[i][flow]),
                20,
                "Bold" if clear else "SemiBold",
                va="center",
                ha="center",
            )
            if clear:
                number.set_color("white")


def bump_footer(c: Canvas, data: dict) -> None:
    """Draw the fixed bump-chart methodology footnotes."""
    footers(
        c,
        [
            (
                "Simulated reviewers: behaviour comes from simulator/experiments/app_flow.yaml, "
                "so these runs test the method and Flagsmith's analysis, not real users."
            ),
            (
                "Ranks follow Flagsmith's Journey completed rate in each round; a faded node "
                "means its gap to A did not reach 95%."
            ),
            "*" + data["seed_caveat"],
        ],
        [1000, 1026, 1052],
    )


def bump(c: Canvas, data: dict, step: int | None = None) -> None:
    """Draw flow ranks, callouts and the chosen outcome."""
    frame(
        c,
        "Where each flow ranked, round by round",
        "Rank on Journey completed: understood the diff, then reached a second branch's "
        "flow view. Rates from Flagsmith Experimentation.",
    )
    with svg_group(c, "legend"):
        legend(
            c,
            [
                (f"flow_{key}", f"{flow['letter']} {flow['name']}")
                for key, flow in data["flows"].items()
            ],
        )
    groups, columns = bump_data(data)
    pitch = (1590 - 280 - 20 * (len(groups) - 1)) / (len(columns) - 1)
    xs, gaps = [], 0
    for i, column in enumerate(columns):
        if i and column["group"] != columns[i - 1]["group"]:
            gaps += 20
        xs.append(280 + i * pitch + gaps)
    bump_headers(c, groups, columns, xs, visible=step)
    columns, xs = columns[:step], xs[:step]
    positions = [ranks(column) for column in columns]
    clears = [clear_flags(column, data["bump"]["clear_threshold"]) for column in columns]
    for rank in range(1, 4):
        c.line([250, 1620], [440 + (rank - 1) * 130] * 2)
    for flow in "cba":
        color = c.colors[f"flow_{flow}"]
        ys = [440 + (rank[flow] - 1) * 130 for rank in positions]
        bump_lines(c, data, flow, color, xs, ys, clears)
        bump_nodes(c, flow, color, xs, ys, positions, clears)
    bump_callouts(c, data, columns, xs)
    if step is None or step >= len(bump_data(data)[1]):
        outcome_panel(c, data)
    bump_footer(c, data)


def noise_band(c: Canvas, ax: Axes, data: dict) -> None:
    """Draw the noise envelope and its label below zero at the wide left end."""
    p = data["intervals"]["noise_band_base_rate"] / 100
    ns = [math.exp(math.log(60) + i / 199 * math.log(25000 / 60)) for i in range(200)]
    hs = [1.96 * math.sqrt(2 * p * (1 - p) / n) / p * 100 for n in ns]
    ax.fill_between(ns, [-h for h in hs], hs, color=c.colors["band"])
    for sign in (-1, 1):
        ax.plot(ns, [sign * h for h in hs], color=c.colors["muted"], lw=2 * 0.72, linestyle=":")
    ax.text(
        90,
        -22,
        "Too close to call\nat 95%",
        ha="center",
        va="center",
        fontproperties=c.fonts["Medium"],
        fontsize=18 * 0.72,
        color=c.colors["muted"],
    )
    ax.annotate(
        f"({p * 100:g}% base rate)",
        (90, -22),
        xytext=(0, -30),
        textcoords="offset points",
        ha="center",
        fontsize=15 * 0.72,
        fontproperties=c.fonts["Regular"],
        color=c.colors["muted"],
    )


def interval_axes(c: Canvas, data: dict) -> Axes:
    ax = c.fig.add_axes((150 / 1920, 180 / 1080, 1490 / 1920, 680 / 1080), facecolor=c.colors["bg"])
    ax.set(xscale="log", xlim=(60, 25000), ylim=(-50, 80))
    ax.xaxis.set_major_locator(FixedLocator([100, 300, 1000, 3000, 10000]))
    ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:,.0f}"))
    ax.xaxis.set_minor_locator(FixedLocator([]))
    ax.yaxis.set_major_locator(FixedLocator(list(range(-40, 81, 20))))
    ax.yaxis.set_major_formatter(
        FuncFormatter(lambda v, _: "0%" if v == 0 else f"{'+' if v > 0 else '−'}{abs(v):.0f}%")
    )
    ax.tick_params(colors=c.colors["muted"], labelsize=20 * 0.72, length=0, pad=10)
    for label in ax.get_xticklabels() + ax.get_yticklabels():
        label.set_fontproperties(c.fonts["Regular"])
        label.set_fontsize(20 * 0.72)
    for side, spine in ax.spines.items():
        spine.set_visible(side in ("left", "bottom"))
        spine.set_color(c.colors["grid"])
        spine.set_linewidth(0.72)
    ax.set_axisbelow(True)
    ax.grid(axis="y", color=c.colors["grid"], linewidth=0.72)
    ax.axhline(0, color=c.colors["muted"], linewidth=1.5 * 0.72)
    for setter, label in [
        (ax.set_xlabel, "Reviewers per variant (log scale)"),
        (ax.set_ylabel, "Lift vs control"),
    ]:
        setter(
            label,
            fontproperties=c.fonts["Medium"],
            fontsize=21 * 0.72,
            color=c.colors["muted"],
            labelpad=17,
        )
    ax.xaxis.labelpad = 5
    noise_band(c, ax, data)
    return ax


def label_surface(c: Canvas, ax: Axes, artist: Text, base_rate: float) -> tuple[Bbox, str | None]:
    """Measure the padded box and classify it against both band edges."""
    renderer = c.fig.canvas.get_renderer()
    artist.get_window_extent(renderer)
    artist.update_bbox_position_size(renderer)
    box = artist.get_bbox_patch().get_window_extent(renderer)
    if not ax.bbox.contains(box.x0, box.y0) or not ax.bbox.contains(box.x1, box.y1):
        return box, None
    (left, low), (right, high) = ax.transData.inverted().transform(box.get_points())
    half_widths = [
        1.96 * math.sqrt(2 * base_rate * (1 - base_rate) / n) / base_rate * 100
        for n in (left, right)
    ]
    if low >= -min(half_widths) and high <= min(half_widths):
        return box, "band"
    if low > max(half_widths) or high < -max(half_widths):
        return box, "bg"
    return box, None


def direct_labels(
    c: Canvas, ax: Axes, points: list[Point], occupied: list[Bbox], base_rate: float
) -> list[Bbox]:
    """Place earlier-experiment labels beside dots without intersecting occupied boxes."""
    labels = []
    for point in points:
        if point.family != "earlier":
            continue
        directions = [(12, -12), (-12, -12), (0, 20), (0, -20), (12, 28), (12, -28)]
        offsets = [(dx * scale, dy * scale) for scale in (1, 1.5, 2, 3) for dx, dy in directions]
        for offset in offsets:
            artist = ax.annotate(
                point.label,
                (point.display_x, point.interval.lift),
                zorder=5,
                bbox={"facecolor": c.colors["bg"], "edgecolor": "none", "pad": 1.44},
                xytext=offset,
                textcoords="offset points",
                ha="left" if offset[0] > 0 else "right" if offset[0] < 0 else "center",
                va="center",
                fontsize=18 * 0.72,
                fontproperties=c.fonts["Regular"],
                color=c.colors["text"],
            )
            box, surface = label_surface(c, ax, artist, base_rate)
            if surface and not any(box.overlaps(other) for other in occupied):
                artist.get_bbox_patch().set_facecolor(c.colors[surface])
                occupied.append(box)
                labels.append(box)
                break
            artist.remove()
        else:
            raise ValueError(f"No clear label position for {point.label}")
    return labels


def arrow_samples(arrow: FancyArrowPatch) -> list[tuple[float, float]]:
    """Sample each rendered arrow segment densely in display coordinates."""
    path = arrow.get_path().transformed(arrow.get_transform())
    return [tuple(curve(i / 1000)) for curve, _ in path.iter_bezier() for i in range(1001)]


def point_box_distance(point: tuple[float, float], box: Bbox) -> float:
    """Measure the shortest display-coordinate distance from a point to a rectangle."""
    x, y = point
    return math.hypot(max(box.x0 - x, 0, x - box.x1), max(box.y0 - y, 0, y - box.y1))


def rising_track_path(ax: Axes, a: Point, b: Point) -> PlotPath:
    """Route a cubic upward from its source before crossing to its destination."""
    start, end = [ax.transData.transform((p.display_x, p.interval.lift)) for p in (a, b)]
    # Display coordinates keep the control points independent of the logarithmic x scale.
    # Start and end ten design pixels above their dots to leave the node rings visible.
    vertices = [
        (start[0], start[1] + 20),
        (start[0], start[1] + 320),
        (end[0], start[1] + 320),
        (end[0], end[1] + 20),
    ]
    return PlotPath(
        ax.transAxes.inverted().transform(vertices), [PlotPath.MOVETO] + [PlotPath.CURVE4] * 3
    )


def track_arrow(
    c: Canvas, ax: Axes, a: Point, b: Point, points: list[Point], labels: list[Bbox]
) -> FancyArrowPatch:
    """Draw tracks and verify the upward Canvas route clears dots and direct labels."""
    options = (
        {
            "posA": (a.display_x, a.interval.lift),
            "posB": (b.display_x, b.interval.lift),
            "connectionstyle": "arc3,rad=-0.2",
            "shrinkA": 10 * 0.72,
            "shrinkB": 10 * 0.72,
        }
        if a.family == "earlier"
        else {"path": rising_track_path(ax, a, b), "transform": ax.transAxes}
    )
    arrow = FancyArrowPatch(
        **options, arrowstyle="-|>", mutation_scale=12, lw=2 * 0.72, color=c.colors["text"]
    )
    ax.add_patch(arrow)
    if a.family != "earlier":
        centres = [
            ax.transData.transform((p.display_x, p.interval.lift))
            for p in points
            if p.id not in (a.id, b.id)
        ]
        samples = arrow_samples(arrow)
        dot_gap = min(math.dist(sample, centre) for sample in samples for centre in centres)
        label_gap = min(
            (point_box_distance(sample, box) for sample in samples for box in labels),
            default=math.inf,
        )
        if min(dot_gap, label_gap) < 12 * 2:
            raise ValueError("Canvas track needs 12 design pixels of clearance")
    return arrow


def track_label(
    c: Canvas,
    ax: Axes,
    track: dict,
    index: int,
    a: Point,
    b: Point,
    occupied: list[Bbox],
    base_rate: float,
) -> None:
    """Place a balanced track label in open space above its arrow."""
    x = math.sqrt(a.display_x * b.display_x)
    y = 62 if index == 0 else 43
    design = c.ax.transData.inverted().transform(ax.transData.transform((x, y)))
    artist = c.text(
        *design,
        track["label"],
        19,
        "Medium",
        width=340,
        balanced=True,
        ha="center",
        va="center",
        bbox={"facecolor": c.colors["bg"], "edgecolor": "none", "pad": 6 * 0.72},
    )
    for _ in range(50):
        box, surface = label_surface(c, ax, artist, base_rate)
        if surface and not any(box.overlaps(other) for other in occupied):
            artist.get_bbox_patch().set_facecolor(c.colors[surface])
            occupied.append(box)
            return
        artist.set_y(artist.get_position()[1] - 15)
    raise ValueError("No clear track label position")


def interval_annotations(c: Canvas, ax: Axes, data: dict, points: list[Point]) -> None:
    """Draw direct labels, routed track arrows and balanced track labels."""
    occupied = []
    base_rate = data["intervals"]["noise_band_base_rate"] / 100
    for point in points:
        px, py = ax.transData.transform((point.display_x, point.interval.lift))
        occupied.append(Bbox.from_bounds(px - 20, py - 20, 40, 40))
        for end in (point.interval.low, point.interval.high):
            ex, ey = ax.transData.transform((point.display_x, end))
            occupied.append(Bbox.from_bounds(ex - 4, ey - 4, 8, 8))
    lookup = {point.id: point for point in points}
    tracks = []
    for index, track in enumerate(data["intervals"]["tracks"].values()):
        for first, second in zip(track["points"], track["points"][1:]):
            a, b = lookup[first], lookup[second]
            arrow = track_arrow(c, ax, a, b, points, [])
            occupied.extend(Bbox.from_bounds(x - 4, y - 4, 8, 8) for x, y in arrow_samples(arrow))
            tracks.append((track, index, a, b))
    direct_labels(c, ax, points, occupied, base_rate)
    for track, index, a, b in tracks:
        track_label(c, ax, track, index, a, b, occupied, base_rate)


def draw_points(c: Canvas, ax: Axes, points: list[Point], track_ids: set[str]) -> None:
    """Draw interval whiskers and dots with tracked points on top."""
    for point in sorted(points, key=lambda p: p.id in track_ids):
        color = c.colors["neutral" if point.family == "earlier" else f"flow_{point.family}"]
        value = point.interval
        tracked = point.id in track_ids
        ax.plot(
            [point.display_x] * 2,
            [value.low, value.high],
            color=color,
            alpha=1 if tracked else 0.55,
            lw=2 * 0.72,
            solid_capstyle="round",
        )
        solid = value.low > 0 or value.high < 0
        ax.plot(
            point.display_x,
            value.lift,
            "o",
            markersize=(16 if tracked else 12) * 0.72,
            markerfacecolor=color if solid else c.colors["bg"],
            markeredgecolor=c.colors["bg"] if solid else color,
            markeredgewidth=(2 if solid else 2.5) * 0.72,
        )
        confirmation_mark(c, ax, point)


def confirmation_mark(c: Canvas, ax: Axes, point: Point) -> None:
    """Mark the confirmation point with its footnote symbol."""
    if point.id.startswith("confirm:") and point.family == "c":
        ax.annotate(
            "*",
            (point.display_x, point.interval.lift),
            xytext=(10, -5),
            textcoords="offset points",
            va="center",
            color=c.colors["text"],
            fontproperties=c.fonts["SemiBold"],
            fontsize=20 * 0.72,
        )


def interval_footer(c: Canvas, data: dict) -> None:
    """Draw the fixed interval-chart methodology footnotes."""
    footers(
        c,
        [
            (
                "Simulated reviewers: behaviour comes from the simulator's assumptions, so these "
                "runs test the method and Flagsmith's analysis, not real users."
            ),
            (
                "Intervals for the per-piece, ablation and stacking rounds are computed from "
                "their rates with the formula Flagsmith's numbers follow (about 333 or 3,333 "
                "reviewers per variant). All others are Flagsmith's own."
            ),
            "*" + data["seed_caveat"],
        ],
        [1000, 1026, 1052],
    )


def intervals(c: Canvas, data: dict, step: int | None = None) -> None:
    """Draw sample sizes, intervals and experiment tracks."""
    frame(
        c,
        "Bigger samples, sharper answers",
        "Each dot is one challenger against its control, with its 95% interval. "
        "Lift on each experiment's main metric.",
    )
    with svg_group(c, "legend"):
        legend(
            c,
            [
                ("flow_b", "Workbench vs Guided"),
                ("flow_c", "Canvas vs Guided"),
                ("neutral", "Earlier experiments: winner vs control"),
            ],
            interval=True,
        )
    ax = interval_axes(c, data)
    points = dodge(interval_points(data))
    track_ids = {
        point for track in data["intervals"]["tracks"].values() for point in track["points"]
    }
    if step is not None:
        stages = ["earlier", "best_of_three", "per_piece", "confirm", "ablation", "stacking"]
        visible = set(stages[: 0 if step == 1 else 1 if step == 2 else step])
        points = [
            p
            for p in points
            if ("earlier" if p.family == "earlier" else p.id.split(":")[0]) in visible
        ]
    draw_points(c, ax, points, track_ids)
    if step is None or step >= 5:
        interval_annotations(c, ax, data, points)
    else:
        occupied = []
        for point in points:
            px, py = ax.transData.transform((point.display_x, point.interval.lift))
            occupied.append(Bbox.from_bounds(px - 20, py - 20, 40, 40))
        direct_labels(c, ax, points, occupied, data["intervals"]["noise_band_base_rate"] / 100)
    interval_footer(c, data)


def swap_footer(c: Canvas, data: dict, faceoff: bool = False) -> None:
    """Explain the simulated evidence and the lane or face-off method."""
    swap = data["swap_stacking"]
    details = (
        "Mixed flows come from the three swap-stacking lanes; the face-off splits app_flow "
        "three ways and maps each ui_ piece to its lane's choice."
        if faceoff
        else f"{swap['reviewers_per_round']:,} reviewers per round, each sender with its own random seed. "
        "Percentages: Flagsmith's win probability for each swap against the lane's own piece on Journey completed."
    )
    with svg_group(c, "footer"):
        c.text(
            64,
            1000,
            "Simulated reviewers: behaviour comes from simulator/experiments/app_flow.yaml, "
            "so these runs test the method and Flagsmith's analysis, not real users.",
            17,
            color="muted",
            width=1792,
        )
        c.text(64, 1026, details, 17, color="muted", width=1792)
        if not faceoff and swap.get("note"):
            c.text(64, 1054, swap["note"], 15, color="muted", width=1792)


def flow_label(c: Canvas, data: dict, lane: dict, y: float, mixed: bool = False) -> None:
    """Label a lane with its baseline flow and Flagsmith environment."""
    flow = lane["baseline"]
    c.circle(86, y - 18, 22, c.colors[f"flow_{flow}"])
    c.text(86, y - 18, flow.upper(), 22, "Bold", "white", ha="center", va="center")
    letter = lane["id"].upper()
    c.text(122, y - 26, f"Mixed flow {letter}" if mixed else f"Lane {letter}", 26, "SemiBold")
    c.text(
        122,
        y + 4,
        f"from lane {letter}" if mixed else f"Starts from {data['flows'][flow]['name']}",
        17 if mixed else 19,
        color="muted",
    )
    if not mixed:
        c.text(122, y + 31, lane["environment"], 17, color="muted", width=250)


def foreground_line(c: Canvas, xs: list[float], ys: list[float], width: float = 1) -> None:
    """Draw a connector above its background."""
    for artist in c.line(xs, ys, "muted", width):
        artist.set_zorder(3.5)


def combined_round_brackets(
    c: Canvas,
    indexes: list[int],
    left: float,
    pitch: float,
    tile_width: float,
    y: float,
    label: str = "",
) -> None:
    """Bracket adjacent combined tiles without spanning other pieces."""
    spans: list[list[int]] = []
    for index in indexes:
        if not spans or index != spans[-1][-1] + 1:
            spans.append([])
        spans[-1].append(index)
    for span in spans:
        start = left + span[0] * pitch
        end = left + span[-1] * pitch + tile_width
        foreground_line(c, [start, start, end, end], [y + 6, y, y, y + 6], width=1.5)
        if label:
            c.text((start + end) / 2, y - 8, label, 14, color="muted", ha="center")


def swap_tile(
    c: Canvas, cell: dict, x: float, y: float, size: float, compact: bool = False
) -> None:
    """Draw one held, swapped, running or pending piece tile."""
    state = cell["state"]
    color = c.colors[f"flow_{cell['kept']}"] if cell["kept"] else c.colors["grid"]
    left, top = x - size / 2, y - size / 2
    radius = 8 if compact else 14
    if state in ("held", "swapped"):
        c.panel(
            left,
            top,
            size,
            size,
            color if state == "swapped" else blend(color, c.colors["bg"]),
            radius,
            edgecolor=color,
            linewidth=2.5 * 0.72,
        )
        c.text(
            x,
            y,
            cell["kept"].upper(),
            20 if compact else 28,
            "Bold",
            "white" if state == "swapped" else "text",
            ha="center",
            va="center",
        )
        if state == "swapped" and not compact:
            c.panel(
                left - 5,
                top - 5,
                size + 10,
                size + 10,
                "none",
                radius + 5,
                edgecolor=c.colors["text"],
                linewidth=3 * 0.72,
            )
            c.panel(x - 25, top - 34, 50, 22, c.colors["text"], 11, linewidth=0)
            c.text(x, top - 23, "swap", 14, "SemiBold", "bg", ha="center", va="center")
    else:
        c.panel(
            left,
            top,
            size,
            size,
            "none",
            radius,
            edgecolor=c.colors["muted" if state == "running" and not compact else "grid"],
            linewidth=(2 if state == "running" else 1.5) * 0.72,
            linestyle="--",
        )
        if state == "running" and not compact:
            c.text(x, y, "running", 14, color="muted", ha="center", va="center")


def probability_label(win: float) -> str:
    if win < 1:
        return "<1%"
    if win > 99:
        return ">99%"
    return f"{win:.0f}%"


def lanes_legend(c: Canvas, data: dict) -> None:
    """Keep all flow and tile keys on one row below the two-line subtitle."""
    with svg_group(c, "legend"):
        x = 64
        for flow, details in data["flows"].items():
            c.circle(x + 9, 210, 9, c.colors[f"flow_{flow}"])
            label = c.text(x + 28, 217, f"{flow.upper()} {details['name']}", 22, "Medium")
            x += 64 + label.get_window_extent(c.fig.canvas.get_renderer()).width / 2
        for state, label in [
            ("held", "Lane's own piece kept"),
            ("swapped", "Swap won (≥ 95%)"),
            ("running", "Running or next"),
        ]:
            # Small legend keys use the same fill and outline language as the grid.
            if state == "running":
                c.panel(
                    x,
                    198,
                    24,
                    24,
                    "none",
                    8,
                    edgecolor=c.colors["muted"],
                    linewidth=2 * 0.72,
                    linestyle="--",
                )
            else:
                swap_tile(c, {"state": state, "kept": "a"}, x + 12, 210, 24, True)
            text = c.text(x + 36, 217, label, 20, color="muted")
            x += 70 + text.get_window_extent(c.fig.canvas.get_renderer()).width / 2


def lanes(c: Canvas, data: dict, step: int | None = None) -> None:
    """Draw parallel lane decisions and their reported win probabilities."""
    frame(c, "Swap stacking: three lanes, run in parallel", "")
    c.text(
        64,
        124,
        "Each lane starts from one whole flow in its own Flagsmith environment. For each piece, "
        "we test the other two flows' versions. A swap stays only if Flagsmith is at least "
        "95% sure it beats the lane's own.",
        21,
        color="muted",
        width=1792,
        wrap=True,
    )
    lanes_legend(c, data)
    swap = data["swap_stacking"]
    cells_by_lane = lane_cells(data)
    first_x, pitch, tile_width = 420, 114, 80
    piece_ids = [piece["id"] for piece in swap["pieces"]]
    for index, piece in enumerate(swap["pieces"]):
        x = first_x + pitch * index
        c.text(x, 252, str(index + 1), 15, "Medium", "muted", ha="center")
        c.text(x, 284 + 22 * (index % 2), piece["label"], 17, color="muted", ha="center", width=145)
    for lane, y in zip(swap["lanes"], [410, 620, 830]):
        flow_label(c, data, lane, y)
        c.line([380, 1600], [y - 18] * 2)
        cells = cells_by_lane[lane["id"]]
        combined = combined_tile_indexes(lane, piece_ids)
        if combined and (step is None or combined[-1] < step):
            has_swap = any(cells[index]["state"] == "swapped" for index in combined)
            combined_round_brackets(
                c,
                combined,
                first_x - tile_width / 2,
                pitch,
                tile_width,
                y - (104 if has_swap else 88),
                f"one combined round, {swap['reviewers_per_round']:,} reviewers",
            )
        visible = []
        for index, cell in enumerate(cells):
            if step is not None and index >= step:
                cell = {**cell, "state": "pending", "kept": None, "win": {}}
            visible.append(cell)
            x = first_x + pitch * index
            with svg_group(c, f"tile-{lane['id']}-{index + 1:02d}"):
                swap_tile(c, cell, x, y - 18, tile_width)
                if cell["win"]:
                    for line, challenger in enumerate(
                        flow for flow in "abc" if flow != lane["baseline"]
                    ):
                        c.circle(x - 29, y + 47 + 23 * line, 3, c.colors[f"flow_{challenger}"])
                        c.text(
                            x - 19,
                            y + 52 + 23 * line,
                            f"{challenger.upper()} {probability_label(cell['win'][challenger])}",
                            15,
                            color="muted",
                        )
        finished = sum(cell["state"] in ("held", "swapped") for cell in visible)
        c.text(1620, y - 42, f"{finished} of {len(visible)} pieces", 19, "SemiBold", width=236)
        swaps = [cell for cell in visible if cell["state"] == "swapped"]
        if swaps:
            c.text(1620, y - 12, "Swapped in:", 17, color="muted")
            for index, cell in enumerate(swaps):
                c.text(
                    1620,
                    y + 16 + index * 24,
                    f"{cell['kept'].upper()}'s {cell['label'].lower()}",
                    17,
                    width=236,
                )
        else:
            c.text(
                1620,
                y - 12,
                "No swaps" if finished == len(visible) else "No swaps so far",
                17,
                color="muted",
            )
    swap_footer(c, data)


def faceoff_legend(c: Canvas, early: dict, confirmation: dict | None) -> None:
    """Key the hollow early marks and solid confirmation marks."""
    with svg_group(c, "legend"):
        x = 64
        for result, description, hollow in (
            (early, "early result", True),
            (confirmation, "confirmation, three seeds", False),
        ):
            if result is None:
                continue
            c.circle(
                x + 8,
                169,
                8,
                c.colors["bg" if hollow else "muted"],
                edgecolor=c.colors["muted"],
                linewidth=2 * 0.72 if hollow else 0,
            )
            label = c.text(
                x + 28, 176, f"{result['reviewers']:,} reviewers: {description}", 20, color="muted"
            )
            x += 28 + label.get_window_extent(c.fig.canvas.get_renderer()).width / 2 + 36


def faceoff_x(rate: float) -> float:
    """Leave space to the right of the axis for value labels."""
    return 1080 + (rate - 30) * 54


def faceoff_arm(
    c: Canvas, lane: dict, result: dict, y: float, early: dict | None = None, hollow: bool = False
) -> None:
    """Draw one result line, including its sample tag and comparison label."""
    flow = lane["id"]
    arm = result["arms"][flow]
    color = c.colors[f"flow_{lane['baseline']}"]
    low, high = faceoff_interval(arm, result["arms"][result["control"]]["rate"])
    left, right = faceoff_x(low), faceoff_x(high)
    with svg_group(c, f"{'early' if hollow else 'arm'}-{flow}"):
        c.line([left, right], [y, y], color, 1.5 if hollow else 2, alpha=0.45 if hollow else 1)
        c.circle(
            faceoff_x(arm["rate"]),
            y,
            8 if hollow else 9,
            c.colors["bg"] if hollow else color,
            edgecolor=color if hollow else c.colors["bg"],
            linewidth=2 * 0.72,
        )
        label_box = {"facecolor": c.colors["bg"], "edgecolor": "none", "pad": 4 * 0.72}
        c.text(
            1068,
            y,
            f"{result['reviewers']:,}",
            14,
            color="muted",
            ha="right",
            va="center",
            bbox=label_box,
        )
        labels = [
            c.text(
                right + 14,
                y,
                f"{arm['rate']:.1f}%",
                16 if hollow else 20,
                "Regular" if hollow else "SemiBold",
                "muted" if hollow else "text",
                va="center",
                bbox=label_box,
            )
        ]
        if not hollow and flow != result["control"]:
            comparison = (
                f"vs mix {result['control'].upper()}: {probability_label(arm['win'])} to win"
            )
            if early and early["control"] == result["control"]:
                comparison += f" · early {probability_label(early['arms'][flow]['win'])}"
            labels.append(c.text(right + 14, y + 37, comparison, 17, color="muted", bbox=label_box))
        renderer = c.fig.canvas.get_renderer()
        for label in labels:
            width = label.get_window_extent(renderer).width / 2
            label.set_x(min(right + 14, 1704 - width))


def faceoff_winner(c: Canvas, y: float, verdict: str | None) -> None:
    """Place the winner badge and its explanation beside the confirmation."""
    with svg_group(c, "winner"):
        c.panel(1720, y - 19, 136, 38, c.colors["text"], 19, linewidth=0)
        c.text(1788, y, "Winner", 18, "SemiBold", "bg", ha="center", va="center")
    if verdict:
        c.text(1720, y + 29, verdict, 15, color="muted", width=136, wrap=True, va="top").set_gid(
            "verdict"
        )


def faceoff(c: Canvas, data: dict, step: int | None = None) -> None:
    """Compare mixed-flow compositions and show each round of evidence."""
    swap = data["swap_stacking"]
    result = swap.get("faceoff")
    early = result.get("early") if result else None
    show_results = step is None or step >= 2
    show_confirmation = step is None or step >= faceoff_step_count(data)
    subtitle = (
        f"An early {early['reviewers']:,}-reviewer result, made more accurate with "
        f"{result['reviewers']:,}."
        if early
        else "One Flagsmith experiment, simulated reviewers."
    )
    frame(
        c,
        "Face-off: the three mixed flows, head to head",
        f"Each mixed flow keeps the pieces its lane chose. {subtitle}",
    )
    if early and show_results:
        faceoff_legend(c, early, result if show_confirmation else None)
    cells_by_lane = lane_cells(data)
    for index, piece in enumerate(swap["pieces"]):
        c.text(
            403 + 56 * index,
            285,
            piece["label"],
            14,
            color="muted",
            ha="center",
            va="bottom",
            width=52,
            wrap=True,
        )
    if result and show_results:
        for tick in range(30, 41, 2):
            x = faceoff_x(tick)
            c.line([x, x], [300, 900])
            c.text(x, 931, f"{tick}%", 18, color="muted", ha="center")
        c.line([faceoff_x(30), faceoff_x(40)], [900, 900])
        c.text(faceoff_x(35), 968, "Journey completed", 21, "Medium", "muted", ha="center")
    for lane, y in zip(swap["lanes"], [380, 590, 800]):
        flow = lane["id"]
        flow_label(c, data, lane, y, mixed=True)
        with svg_group(c, f"strip-{flow}"):
            for index, cell in enumerate(cells_by_lane[flow]):
                swap_tile(c, cell, 403 + 56 * index, y - 18, 46, True)
        if not show_results:
            continue
        if result is None:
            with svg_group(c, f"arm-{flow}"):
                c.panel(
                    1080,
                    y - 53,
                    620,
                    70,
                    "none",
                    12,
                    edgecolor=c.colors["muted"],
                    linewidth=1.5 * 0.72,
                    linestyle="--",
                )
                c.text(
                    1390,
                    y - 18,
                    "Runs after the three lanes finish",
                    19,
                    "Medium",
                    "muted",
                    ha="center",
                    va="center",
                )
            continue
        if early:
            faceoff_arm(c, lane, early, y - 46, hollow=True)
        if show_confirmation:
            faceoff_arm(c, lane, result, y - 2, early=early)
            winner = flow == result.get("winner")
            if result.get("secondary"):
                metrics = " · ".join(
                    f"{metric['label']} {metric[flow]:.1f}{metric['unit']}"
                    for metric in result["secondary"].values()
                )
                c.text(403, y + 44, metrics, 16, color="text" if winner else "muted")
            if winner:
                faceoff_winner(c, y - 2, result.get("verdict"))
    swap_footer(c, data, faceoff=True)


def tint(color: str | tuple, target: str, amount: float) -> tuple:
    """Mix colors for the cylinder's curved faces and translucent states."""
    return tuple(a * (1 - amount) + b * amount for a, b in zip(to_rgb(color), to_rgb(target)))


def draw_cylinder(
    c: Canvas, x: float, y: float, length: float, height: float, segments: list[dict], gid: str
) -> None:
    """Draw a segmented cylinder with curved caps, a sheen and stable SVG groups."""
    pitch = length / len(segments)
    cap = height * 0.32
    with svg_group(c, f"cyl-{gid}"):
        for index, segment in enumerate(segments):
            state = segment["state"]
            color = c.colors.get(segment["fill"], segment["fill"]) or c.colors["grid"]
            fill = (
                "none"
                if state == "pending"
                else c.colors["grid"]
                if state == "off"
                else tint(color, c.colors["bg"], 0.7)
                if state in ("faded", "running")
                else color
            )
            left = x + index * pitch
            edge = c.colors["muted"] if state == "pending" else c.colors["text"]
            with svg_group(c, f"seg-{gid}-{segment['piece']}"):
                body = c.panel(
                    left + 1,
                    y - height / 2,
                    pitch - 2,
                    height,
                    fill,
                    0,
                    edgecolor=edge if state in ("pending", "running") else "none",
                    linewidth=(2.5 if state == "running" else 1.5) * 0.72,
                    linestyle="--",
                )
                if state not in ("pending", "off"):
                    sheen = c.panel(
                        left + 1,
                        y - height / 2,
                        pitch - 2,
                        height * 0.28,
                        "white",
                        0,
                        alpha=0.18 if c.colors["bg"] == "#FFFFFF" else 0.08,
                        linewidth=0,
                    )
                    sheen.set_clip_path(body)
                ends = []
                if index == 0:
                    ends.append("left")
                if index == len(segments) - 1:
                    ends.append("right")
                for end in ends:
                    # The left half-cap sits behind the body; the right face closes it.
                    pending = state == "pending"
                    face = (
                        "none"
                        if pending
                        else (
                            tint(fill, "#000000", 0.15)
                            if end == "left"
                            else tint(fill, "#FFFFFF", 0.12)
                        )
                    )
                    if end == "left":
                        patch = Wedge(
                            (x, y),
                            height / 2,
                            90,
                            270,
                            facecolor=face,
                            edgecolor=edge if pending else "none",
                            linestyle="--",
                            linewidth=1.5 * 0.72,
                            zorder=3,
                            transform=matplotlib.transforms.Affine2D()
                            .scale(0.32, 1)
                            .translate(x * 0.68, 0)
                            + c.ax.transData,
                        )
                    else:
                        patch = Ellipse(
                            (x + length, y),
                            cap,
                            height,
                            facecolor=face,
                            edgecolor=edge if pending else tint(fill, "#000000", 0.15),
                            linewidth=1.5 * 0.72,
                            linestyle="--" if pending else "-",
                            zorder=3,
                        )
                    c.ax.add_patch(patch)
                if segment["ring"]:
                    # Keep the outline clear of neighboring fills and outlines.
                    ring_left, ring_right = left - 3, left + pitch + 3
                    if index > 0:
                        ring_left = left + (2 if segments[index - 1]["ring"] else 0.5)
                    if index + 1 < len(segments):
                        ring_right = left + pitch - (2 if segments[index + 1]["ring"] else 0.5)
                    c.panel(
                        ring_left,
                        y - height / 2 - 3,
                        ring_right - ring_left,
                        height + 6,
                        "none",
                        3,
                        edgecolor=c.colors["text"],
                        linewidth=3 * 0.72,
                    )


def method_node(c: Canvas, x: float, y: float, flow: str, radius: float) -> None:
    c.circle(x, y, radius, c.colors[f"flow_{flow}"])
    c.text(x, y, flow.upper(), radius * 1.15, "Bold", "white", ha="center", va="center")


def method_lanes_caption(c: Canvas, x: float, y: float, caption: str, width: float) -> None:
    """Fit the longer lane caption into the space above the piece labels."""
    first, separator, last = caption.rpartition(". ")
    preferred = f"{first}.\n{last}" if separator else caption
    artist = c.text(x, y, preferred, 17, color="muted", va="top")
    renderer = c.fig.canvas.get_renderer()
    for size in (17, 16, 15):
        artist.set_fontsize(size * 0.72)
        artist.set_text(preferred)
        if artist.get_window_extent(renderer).width > width * 2:
            artist.set_text(balanced_lines(artist, caption, width, renderer))
        if artist.get_text().count("\n") < 2:
            break


def method_header(c: Canvas, panel: dict, number: int, box: tuple) -> None:
    x, y, width, height = box
    c.panel(x, y, width, height, c.colors["band"], 16, linewidth=0)
    c.circle(x + 29, y + 31, 17, c.colors["text"])
    c.text(x + 29, y + 31, str(number), 18, "Bold", "bg", ha="center", va="center")
    # Reserve independent columns so long scale lines cannot collide with the title.
    title_width = 280 if number == 4 else 205
    c.text(x + 56, y + 39, panel["title"], 25, "SemiBold", width=title_width)
    c.text(
        x + width - 20,
        y + 37,
        panel["scale"],
        16,
        "Medium",
        "muted",
        width=width - title_width - 90,
        ha="right",
    )
    if number == 4:
        method_lanes_caption(c, x + 20, y + 52, panel["caption"], width - 40)
    else:
        c.text(x + 20, y + 72, panel["caption"], 17, color="muted", width=width - 40, wrap=True)


def method_inside(c: Canvas, data: dict) -> None:
    labels = {piece["id"]: piece["label"] for piece in method_pieces(data)}
    for index, experiment in enumerate(data["method"]["feature_experiments"]):
        y = 332 + index * 73
        draw_cylinder(
            c,
            90,
            y + 1,
            26,
            30,
            [{"piece": experiment["piece"], "fill": "neutral", "state": "solid", "ring": False}],
            f"feature-{experiment['flag']}",
        )
        c.text(103, y + 35, labels[experiment["piece"]], 13, color="muted", ha="center", width=65)
        c.text(148, y - 18, f"{experiment['label']} · {experiment['flag']}", 16, "Medium", "muted")
        # Fit the complete variant row as a unit, retaining the requested padding and gaps.
        widths = []
        names = [
            ("✓ " if i == experiment["winner"] else "") + name
            for i, name in enumerate(experiment["variants"])
        ]
        size = 16
        while True:
            widths = []
            for name in names:
                text = c.text(0, 0, name, size)
                widths.append(text.get_window_extent(c.fig.canvas.get_renderer()).width / 2 + 28)
                text.remove()
            if sum(widths) + 8 * (len(widths) - 1) <= 432:
                break
            size -= 0.25
        x = 148
        for i, (name, width) in enumerate(zip(names, widths)):
            winner = i == experiment["winner"]
            c.panel(
                x,
                y - 4,
                width,
                30,
                c.colors["text"] if winner else "none",
                15,
                edgecolor="none" if winner else c.colors["grid"],
                linewidth=1.5 * 0.72,
            )
            c.text(
                x + width / 2,
                y + 11,
                name,
                size,
                color="bg" if winner else "muted",
                ha="center",
                va="center",
            )
            x += width + 8
    c.text(84, 545, data["method"]["panels"][0]["result"], 18, "Medium", width=500)


def method_whole(c: Canvas, data: dict) -> None:
    column = next(col for col in data["bump"]["columns"] if col["group"] == "best_of_three")
    for flow, y in zip("abc", (330, 400, 470)):
        method_node(c, 684, y, flow, 15)
        segments = [
            {"piece": p["id"], "fill": f"flow_{flow}", "state": "solid", "ring": False}
            for p in method_pieces(data)
        ]
        draw_cylinder(c, 720, y, 290, 40, segments, f"whole-{flow}")
        c.text(1030, y + 6, f"{column['rates'][flow]:.1f}%", 18, "SemiBold")
        if flow == "b":
            c.panel(1030, y + 17, 42, 26, "none", 13, edgecolor=c.colors["muted"], linewidth=0.72)
            c.text(1051, y + 30, "out", 15, color="muted", ha="center", va="center")
    foreground_line(c, [1107, 1116, 1116, 1107], [330, 330, 470, 470])
    c.text(1132, 400, "too close", 14, color="muted", rotation=90, ha="center", va="center")
    c.text(660, 530, data["method"]["panels"][1]["result"], 18, "Medium", width=480, wrap=True)


def method_single_pieces(c: Canvas, data: dict) -> None:
    pieces = method_pieces(data)
    keys = data["method"]["key_pieces"]
    for mode, y in [("ablation", 362), ("stacking", 471)]:
        c.text(1294, y - 41, mode.title(), 15, "SemiBold", "muted")
        segments = [
            {
                "piece": p["id"],
                "fill": "flow_a" if mode == "stacking" and p["id"] in keys else "neutral",
                "state": ("off" if p["id"] in keys else "solid")
                if mode == "ablation"
                else ("solid" if p["id"] in keys else "faded"),
                "ring": p["id"] in keys,
            }
            for p in pieces
        ]
        draw_cylinder(c, 1324, y, 420, 40, segments, mode)
        c.text(1276, y + 43, data["method"]["panels"][2][mode], 16, width=560, wrap=True)
    for i, piece in enumerate(pieces):
        if piece["id"] in keys:
            c.text(
                1324 + (i + 0.5) * 420 / 11,
                300 if i % 2 else 332,
                piece["label"],
                13,
                color="muted",
                ha="center",
                width=70,
                wrap=True,
            )


def method_lanes(c: Canvas, data: dict) -> None:
    pieces = method_pieces(data)
    piece_ids = [piece["id"] for piece in pieces]
    left, length = 300, 820
    pitch = length / len(pieces)
    for i, piece in enumerate(pieces):
        c.text(
            left + (i + 0.5) * pitch,
            708,
            piece["label"],
            14,
            color="muted",
            width=70,
            wrap=True,
            ha="center",
            va="top",
        )
    foreground_line(c, [290, 282, 282, 290], [778, 778, 958, 958])
    c.text(266, 868, "in parallel", 14, color="muted", rotation=90, ha="center", va="center")
    for lane, y in zip(data["swap_stacking"]["lanes"], (778, 868, 958)):
        method_node(c, 108, y - 4, lane["baseline"], 16)
        c.text(137, y - 3, f"Lane {lane['id'].upper()}", 19, "SemiBold")
        c.text(96, y + 23, lane["environment"], 14, color="muted", width=154)
        segments = method_lane_segments(data, lane["id"])
        draw_cylinder(c, left, y, length, 44, segments, f"lane-{lane['id']}")
        combined = combined_tile_indexes(lane, piece_ids)
        has_swap = any(segments[index]["ring"] for index in combined)
        combined_round_brackets(c, combined, left, pitch, pitch, y - (56 if has_swap else 38))
        for i, segment in enumerate(segments):
            if segment["ring"]:
                x = left + (i + 0.5) * pitch
                c.panel(x - 24, y - 45, 48, 22, c.colors["text"], 11, linewidth=0)
                c.text(x, y - 34, "swap", 13, "SemiBold", "bg", ha="center", va="center")
        c.text(1145, y + 5, f"{len(lane['rounds'])} / {len(segments)}", 16, "Medium", "muted")


def method_faceoff(c: Canvas, data: dict) -> None:
    for lane, y in zip(data["swap_stacking"]["lanes"], (714, 764, 814)):
        method_node(c, 1398, y, lane["baseline"], 11)
        draw_cylinder(
            c, 1420, y, 300, 28, method_mix_segments(data, lane["id"]), f"mix-{lane['id']}"
        )
        # Route around the mixes, meeting above the large cylinder's right half.
        curve = PlotPath(
            [(1725, y), (1770, y), (1770, 840), (1770, 860)],
            [PlotPath.MOVETO, PlotPath.CURVE4, PlotPath.CURVE4, PlotPath.CURVE4],
        )
        c.ax.add_patch(
            PathPatch(
                curve, fill=False, edgecolor=c.colors["muted"], linewidth=2 * 0.72, zorder=3.5
            )
        )
    c.ax.add_patch(
        FancyArrowPatch(
            (1770, 860),
            (1770, 891),
            arrowstyle="-|>",
            mutation_scale=13,
            linewidth=2 * 0.72,
            color=c.colors["muted"],
            shrinkA=0,
            shrinkB=0,
            zorder=3.5,
        )
    )
    panel = data["method"]["panels"][4]
    c.text(1420, 870, panel["best"], 17, "SemiBold")
    result = data["swap_stacking"].get("faceoff")
    if result and result.get("winner"):
        segments = [{**s, "state": "solid"} for s in method_mix_segments(data, result["winner"])]
    else:
        segments = [
            {"piece": p["id"], "fill": None, "state": "pending", "ring": False}
            for p in method_pieces(data)
        ]
    draw_cylinder(c, 1420, 913, 380, 52, segments, "best-mix")
    if result and result.get("winner"):
        c.text(1420, 963, f"Mix {result['winner'].upper()} wins", 18, "SemiBold")
        if panel.get("winner_note"):
            c.text(1420, 985, panel["winner_note"], 15, color="muted", width=410)
    else:
        c.text(
            1610,
            913,
            "?",
            40,
            "Bold",
            "muted",
            ha="center",
            va="center",
            bbox={"facecolor": c.colors["band"], "edgecolor": "none", "pad": 3},
        )
        c.text(1420, 971, panel["placeholder"], 16, color="muted", width=410)


def method(c: Canvas, data: dict, step: int | None = None) -> None:
    """Explain the five experimental scales, revealing one panel per frame."""
    with svg_group(c, "title"):
        c.text(64, 77, "From single flags to the best mixed flow", 46, "Display")
        c.text(
            64,
            120,
            "Each flow is a cylinder of 11 pieces, and every piece has its own Flagsmith flag. "
            "We tested ideas inside pieces, then whole cylinders, then single pieces, then "
            "swapped pieces in three parallel lanes, and let the mixed flows meet.",
            21,
            color="muted",
            width=1792,
            wrap=True,
        )
    boxes = [
        (64, 196, 540, 370),
        (640, 196, 520, 370),
        (1256, 196, 600, 370),
        (64, 606, 1186, 394),
        (1346, 606, 510, 394),
    ]
    draws = [method_inside, method_whole, method_single_pieces, method_lanes, method_faceoff]
    for i in range(step or 5):
        with svg_group(c, f"panel-{i + 1}"):
            method_header(c, data["method"]["panels"][i], i + 1, boxes[i])
            draws[i](c, data)
    routes = [
        ((606, 381), (638, 381), None, None),
        ((1162, 381), (1254, 381), (1208, 343), data["method"]["arrows"][0]),
        ((1320, 568), (1200, 604), (1070, 585), data["method"]["arrows"][1]),
        ((1252, 803), (1344, 803), (1298, 765), data["method"]["arrows"][2]),
    ]
    for i, (start, end, label_pos, label) in enumerate(routes):
        if step is not None and step < i + 2:
            continue
        with svg_group(c, f"arrow-{i + 1}-{i + 2}"):
            c.ax.add_patch(
                FancyArrowPatch(
                    start,
                    end,
                    arrowstyle="-|>",
                    mutation_scale=13,
                    linewidth=2.5 * 0.72,
                    color=c.colors["muted"],
                    zorder=4,
                    connectionstyle="arc3,rad=0.15" if i == 2 else "arc3",
                )
            )
            if label:
                c.text(
                    *label_pos,
                    label,
                    15,
                    "Medium",
                    "muted",
                    width=220 if i == 2 else 84,
                    wrap=True,
                    ha="center",
                    va="center",
                    bbox={"facecolor": c.colors["bg"], "edgecolor": "none", "pad": 4 * 0.72},
                )
    if step is None or step == 5:
        footers(
            c,
            [
                "Simulated reviewers: behaviour comes from the simulator's assumptions, so these runs test the method and Flagsmith's analysis, not real users.",
                "Each cylinder is one flow: 11 segments, one per piece, coloured by whose version it uses. Every piece is its own ui_* flag in Flagsmith.",
            ],
            [1030, 1054],
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        choices=["ladder", "bump", "intervals", "lanes", "faceoff", "method"],
        action="append",
    )
    parser.add_argument("--theme", choices=["light", "dark", "both"], default="both")
    parser.add_argument("--out", type=Path, default=Path("docs/charts"))
    parser.add_argument("--steps", type=Path, help="Write progressive PNG frames to this directory")
    parser.add_argument(
        "--svg", action="store_true", help="Also write SVGs with stable animation IDs"
    )
    args = parser.parse_args()
    matplotlib.rcParams["svg.fonttype"] = "path"
    folder = Path(__file__).resolve().parent
    fonts = {}
    for path in sorted((folder / "fonts").glob("*.ttf")):
        font_manager.fontManager.addfont(str(path))
        key = "Display" if "Display" in path.stem else path.stem.split("-")[-1]
        fonts[key] = font_manager.FontProperties(fname=str(path))
    data = load_data(folder.parents[1] / "docs/charts/experiments.json")
    args.out.mkdir(parents=True, exist_ok=True)
    charts = {
        "ladder": (ladder, "experiment-ladder"),
        "bump": (bump, "rank-bump"),
        "intervals": (intervals, "sample-size"),
        "lanes": (lanes, "swap-lanes"),
        "faceoff": (faceoff, "swap-faceoff"),
        "method": (method, "method-map"),
    }
    for theme in ["light", "dark"] if args.theme == "both" else [args.theme]:
        for name in args.only or charts:
            draw, filename = charts[name]
            canvas = make_canvas(theme, fonts)
            draw(canvas, data)
            output = args.out / f"{filename}{'-dark' if theme == 'dark' else ''}.png"
            canvas.fig.savefig(output, dpi=200, facecolor=canvas.colors["bg"])
            if args.svg:
                canvas.fig.savefig(output.with_suffix(".svg"), facecolor=canvas.colors["bg"])
            plt.close(canvas.fig)
            print(output)
            if args.steps:
                count = {
                    "ladder": len(data["ladder"]),
                    "bump": len(bump_data(data)[1]),
                    "intervals": 6,
                    "method": 5,
                    "lanes": len(data["swap_stacking"]["pieces"]),
                    "faceoff": faceoff_step_count(data),
                }[name]
                directory = args.steps / output.stem
                directory.mkdir(parents=True, exist_ok=True)
                for step in range(1, count + 1):
                    canvas = make_canvas(theme, fonts)
                    draw(canvas, data, step=step)
                    canvas.fig.savefig(
                        directory / f"{step:02d}.png", dpi=200, facecolor=canvas.colors["bg"]
                    )
                    plt.close(canvas.fig)
                print(f"{directory}: {count} frames")


if __name__ == "__main__":
    main()
