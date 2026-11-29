"""Verify chart evidence, statistics, validation and isolated rendering."""

import copy
import math
import sys
from pathlib import Path
from statistics import median

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "charts"))
from chart_data import (
    Interval,
    Point,
    bump_data,
    clear_flags,
    column_interval,
    combined_tile_indexes,
    dodge,
    estimate,
    faceoff_step_count,
    interval_points,
    ladder_rows,
    ladder_totals_text,
    load_data,
    ranks,
    swap_reviewers,
    validate,
)


@pytest.fixture
def data():
    return load_data(Path(__file__).resolve().parents[2] / "docs/charts/experiments.json")


def test_canvas_interval_and_probability():
    result = estimate(0.36, 0.387, 342, 305)
    assert result.low == pytest.approx(-14.0, abs=0.2)
    assert result.high == pytest.approx(29.0, abs=0.2)
    assert result.win == pytest.approx(75.5, abs=0.2)
    assert round(result.win) == 75


def test_signin_interval_uses_counts():
    result = estimate(331 / 635, 414 / 665, 635, 665)
    assert result.low == pytest.approx(8.1, abs=0.2)
    assert result.high == pytest.approx(30.8, abs=0.2)


def test_rank_and_win_tie_break(data):
    first = data["bump"]["columns"][0]
    assert ranks(first) == {"c": 1, "a": 2, "b": 3}
    assert ranks({"rates": dict.fromkeys("abc", 30), "win": {"b": 70, "c": 40}}) == {
        "b": 1,
        "a": 2,
        "c": 3,
    }


def test_clear_rules(data):
    columns = data["bump"]["columns"]
    threshold = data["bump"]["clear_threshold"]
    assert clear_flags(columns[0], threshold) == {"a": False, "b": True, "c": False}
    confirm = next(c for c in columns if c["group"] == "confirm")
    assert clear_flags(confirm, threshold) == dict.fromkeys("abc", True)
    ablation = [c for c in columns if c["group"] == "ablation"][-1]
    assert clear_flags(ablation, threshold) == dict.fromkeys("abc", False)
    assert clear_flags({"win": {"b": 95, "c": 5}}, 95) == dict.fromkeys("abc", True)


def test_points_use_reported_and_computed_intervals(data):
    columns = data["bump"]["columns"]
    assert column_interval(columns[0], "c").source == "flagsmith"
    computed = column_interval(columns[1], "c")
    assert computed.source == "computed"
    expected = estimate(0.302, 0.388, 1000 / 3, 1000 / 3)
    assert (computed.lift, computed.low, computed.high, computed.win) == pytest.approx(
        (expected.lift, expected.low, expected.high, expected.win)
    )
    points = interval_points(data)
    assert len(points) == len(data["intervals"]["points"]) + 2 * (len(columns) + 2)
    point = next(p for p in points if p.id == "best_of_three:Whole apps:c")
    assert point.x == 305
    assert point.family == "c"
    for column in columns:
        for flow in "bc":
            assert column_interval(column, flow).win == pytest.approx(column["win"][flow], abs=1.5)


def test_dodge_spreads_in_data_order_with_bounded_offsets(data):
    points = interval_points(data)
    result = dodge(points)
    assert [p.id for p in result] == [p.id for p in points]
    # These sample-size clusters are disjoint; their centres must use the raw x median.
    for low, high in [(90, 100), (300, 352), (400, 430), (650, 670), (3300, 3400), (9800, 10000)]:
        cluster = [p for p in result if low <= p.x <= high]
        centre = median(p.x for p in cluster)
        offsets = [math.log(p.display_x / centre) for p in cluster]
        assert max(abs(v) for v in offsets) <= 0.15000001
        assert offsets == sorted(offsets)
    assert all(p.display_x == 0 for p in points)


def test_dodge_pair_singleton_and_empty():
    value = Interval(0, -1, 1, 50)
    pair = dodge([Point("a", "b", "", 100, value), Point("b", "c", "", 110, value)])
    assert [math.log(p.display_x / 105) for p in pair] == pytest.approx([-0.04, 0.04])
    assert dodge([Point("one", "b", "", 500, value)])[0].display_x == 500
    assert dodge([]) == []


@pytest.mark.parametrize(
    "problem, message",
    [
        ("rate", "rates"),
        ("group", "group"),
        ("callout", "callout"),
        ("track", "track point"),
        ("reviewers", "reviewers"),
    ],
)
def test_validation_rejects_incomplete_evidence(data, problem, message):
    broken = copy.deepcopy(data)
    first = broken["bump"]["columns"][0]
    if problem == "rate":
        del first["rates"]["a"]
    elif problem == "group":
        first["group"] = "missing"
    elif problem == "callout":
        first["callout"] = "missing"
    elif problem == "track":
        broken["intervals"]["tracks"]["flow_view"]["points"].append("missing")
    else:
        broken["ladder"][0]["reviewers"] = None
    with pytest.raises(ValueError, match=message):
        validate(broken)


def test_future_faceoff_uses_supplied_data_without_mutation(data):
    data["swap_stacking"]["faceoff"] = None
    before = copy.deepcopy(data)
    assert len(bump_data(data)[1]) == len(data["bump"]["columns"])
    data["swap_stacking"]["faceoff"] = {
        "label": "Mixed flows",
        "reviewers": 9000,
        "rates": {"a": 35, "b": 34, "c": 36},
        "win": {"b": 30, "c": 70},
    }
    groups, columns = bump_data(data)
    assert groups[-1]["label"] == "Face-off"
    assert columns[-1]["rates"] == data["swap_stacking"]["faceoff"]["rates"]
    validate(data)
    assert data["bump"] == before["bump"]


def test_bump_adds_early_and_confirmation_faceoff_columns(data):
    groups, columns = bump_data(data)
    assert groups[-1] == {
        "id": "faceoff",
        "label": "Face-off",
        "sample": "mixed flows",
    }
    early, confirmation = [column for column in columns if column["group"] == "faceoff"]
    assert (early["label"], early["reviewers"], early["callout"]) == (
        "10,000",
        10000,
        "faceoff_early",
    )
    assert (confirmation["label"], confirmation["reviewers"], confirmation["callout"]) == (
        "30,000",
        30000,
        "faceoff_confirm",
    )
    assert ranks(early) == {"c": 1, "a": 2, "b": 3}
    assert ranks(confirmation) == {"a": 1, "c": 2, "b": 3}
    threshold = data["bump"]["clear_threshold"]
    assert clear_flags(early, threshold) == {"a": False, "b": False, "c": True}
    assert clear_flags(confirmation, threshold) == {"a": False, "b": True, "c": False}


def test_ladder_totals_omit_so_far_when_final(data):
    totals = data["totals"]
    assert ladder_totals_text(totals) == (
        "398,500 simulated reviewers · 1,200,000+ flag requests · more than 24× the "
        "50,000 requests a month on Flagsmith Cloud Free, so Flagsmith runs self-hosted in Docker"
    )
    assert "simulated reviewers so far ·" in ladder_totals_text({**totals, "final": False})
    faceoff = next(row for row in ladder_rows(data) if row["id"] == "faceoff")
    assert faceoff["status"] == "done"
    assert faceoff["reviewers"] == 40000


def test_faceoff_step_count(data):
    assert faceoff_step_count(data) == 3
    data["swap_stacking"]["faceoff"].pop("early")
    assert faceoff_step_count(data) == 2


@pytest.mark.parametrize("rates", [(0, 0.5, 10, 10), (0.5, 2, 10, 10), (0.5, 0.5, 0, 10)])
def test_invalid_estimation_inputs(rates):
    with pytest.raises(ValueError):
        estimate(*rates)


def test_lane_cells_follow_piece_order_and_preserve_evidence(data):
    from chart_data import lane_cells

    before = copy.deepcopy(data)
    cells = lane_cells(data)
    assert list(cells) == ["a", "b", "c"]
    assert [cell["id"] for cell in cells["a"]] == [p["id"] for p in data["swap_stacking"]["pieces"]]
    assert [cell["state"] for cell in cells["a"]] == [
        "held",
        "held",
        "held",
        "held",
        "held",
        "swapped",
        "held",
        "held",
        "held",
        "held",
        "held",
    ]
    assert cells["a"][5]["kept"] == "b"
    assert cells["b"][0]["kept"] == "a"
    assert cells["c"][0]["kept"] == "a"
    assert data == before


@pytest.mark.parametrize(
    "problem", ["piece", "kept", "swapped", "held", "missing_win", "duplicate"]
)
def test_lane_decision_validation_names_lane_and_piece(data, problem):
    from chart_data import lane_cells

    broken = copy.deepcopy(data)
    lane = broken["swap_stacking"]["lanes"][0]
    round_ = lane["rounds"][0]
    if problem == "piece":
        round_["piece"] = "unknown"
    elif problem == "kept":
        round_["kept"] = "d"
    elif problem == "swapped":
        round_["kept"] = "b"
    elif problem == "held":
        round_["win"]["b"] = 95
    elif problem == "missing_win":
        del round_["win"]["b"]
    else:
        lane["rounds"].append(copy.deepcopy(round_))
    with pytest.raises(ValueError, match=f"Lane a, piece {round_['piece']}"):
        lane_cells(broken)
    with pytest.raises(ValueError):
        validate(broken)


def test_lane_threshold_is_inclusive_and_configurable(data):
    from chart_data import lane_cells

    data["swap_stacking"]["threshold"] = 90
    round_ = data["swap_stacking"]["lanes"][0]["rounds"][0]
    data["swap_stacking"]["lanes"] = data["swap_stacking"]["lanes"][:1]
    round_["win"]["b"] = 90
    round_["kept"] = "b"
    assert lane_cells(data)["a"][0]["state"] == "swapped"


@pytest.fixture
def faceoff_data(data):
    data = copy.deepcopy(data)
    data["swap_stacking"]["faceoff"] = {
        "reviewers": 30000,
        "control": "a",
        "arms": {
            "a": {"rate": 36.9, "exposures": 10010},
            "b": {"rate": 35.0, "exposures": 9990, "win": 1.0, "lift": [-5.1, -8.2, -2.0]},
            "c": {"rate": 36.0, "exposures": 10000, "win": 20.0, "lift": [-2.4, -5.6, 0.8]},
        },
        "winner": "a",
    }
    return data


def test_swap_counts_and_ladder_resolution(data, faceoff_data):
    assert swap_reviewers(faceoff_data) == 260000
    assert swap_reviewers(data) == 270000
    data["swap_stacking"]["faceoff"] = None
    assert swap_reviewers(data) == 230000
    row = next(row for row in ladder_rows(data) if row["id"] == "swap_stacking")
    assert row["reviewers"] == 180000
    assert row["status"] == "done"
    assert "planned_reviewers" not in row
    assert data["ladder"][-2]["reviewers"] == 180000
    for lane in data["swap_stacking"]["lanes"]:
        lane["rounds"] = []
    assert swap_reviewers(data) == 0


def test_swap_reviewers_counts_distinct_round_labels():
    data = {
        "swap_stacking": {
            "reviewers_per_round": 10000,
            "lanes": [
                {"rounds": [{"round": "B1"}, {"round": "B2 combined"}, {"round": "B2 combined"}]},
                {"rounds": [{"round": "C1 combined"}, {"round": "C1 combined"}]},
            ],
        },
    }
    assert swap_reviewers(data) == 30000
    data["ladder"] = [{"id": "swap_stacking", "reviewers": "from_swap"}]
    assert ladder_rows(data)[0]["reviewers"] == 30000


def test_ladder_prefers_explicit_swap_reviewers():
    data = {"ladder": [{"id": "swap_stacking", "reviewers": 180000}]}
    assert ladder_rows(data) == data["ladder"]


def test_combined_tile_indexes_follow_each_chart_order(data):
    swap = data["swap_stacking"]
    tile_order = [piece["id"] for piece in swap["pieces"]]
    journey_order = data["method"]["journey_order"]
    lane_a, lane_b, lane_c = swap["lanes"]
    assert combined_tile_indexes(lane_a, tile_order) == []
    assert combined_tile_indexes(lane_a, journey_order) == []
    for lane in (lane_b, lane_c):
        assert combined_tile_indexes(lane, tile_order) == [5, 6, 7, 8, 9, 10]
        assert combined_tile_indexes(lane, journey_order) == [1, 6, 7, 8, 9, 10]


def test_faceoff_arms_feed_bump_and_absolute_intervals(faceoff_data):
    from chart_data import faceoff_interval

    validate(faceoff_data)
    column = bump_data(faceoff_data)[1][-1]
    assert column["label"] == "Mixed flows"
    assert column["rates"] == {"a": 36.9, "b": 35.0, "c": 36.0}
    assert column["win"] == {"b": 1.0, "c": 20.0}
    assert column_interval(column, "b").low == -8.2
    assert faceoff_interval(
        faceoff_data["swap_stacking"]["faceoff"]["arms"]["b"], 36.9
    ) == pytest.approx((33.8742, 36.162))
    assert faceoff_interval(faceoff_data["swap_stacking"]["faceoff"]["arms"]["a"]) == pytest.approx(
        (35.9547, 37.8453), abs=0.001
    )


def test_faceoff_filled_and_partial_rendering(faceoff_data, tmp_path):
    """Exercise the filled renderer in-process, in both themes."""
    pytest.importorskip("matplotlib")
    import build_charts as charts
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    folder = Path(__file__).resolve().parents[1] / "charts"
    fonts = {}
    for path in (folder / "fonts").glob("*.ttf"):
        key = "Display" if "Display" in path.stem else path.stem.split("-")[-1]
        fonts[key] = font_manager.FontProperties(fname=str(path))
    data = faceoff_data
    for theme in ("light", "dark"):
        for step in (1, 2):
            c = charts.make_canvas(theme, fonts)
            charts.faceoff(c, data, step)
            path = tmp_path / f"filled-{theme}-{step}.png"
            c.fig.savefig(path)
            assert plt.imread(path).shape[:2] == (2160, 3840)
            groups = {a.get_gid(): a for a in c.ax.get_children() if a.get_gid()}
            assert all(f"strip-{flow}" in groups for flow in "abc")
            if step == 1:
                assert "arm-a" not in groups
            else:
                assert all(f"arm-{flow}" in groups for flow in "abc")
                labels = [
                    a.get_text()
                    for group in groups.values()
                    if isinstance(group, charts.SvgGroup)
                    for a in group.artists
                    if isinstance(a, charts.Text)
                ]
                assert "Winner" in labels
                assert "36.9%" in labels
                assert "vs mix A: 1% to win" in labels
                c.fig.savefig(tmp_path / f"filled-{theme}.svg")
            plt.close(c.fig)
    # Every full chart also accepts the new arms-shaped face-off evidence.
    for draw in (charts.ladder, charts.bump, charts.intervals, charts.lanes):
        c = charts.make_canvas("light", fonts)
        draw(c, data)
        c.fig.canvas.draw()
        plt.close(c.fig)
    assert 'id="arm-a"' in (tmp_path / "filled-light.svg").read_text()


def test_method_segments_follow_journey_and_preserve_evidence(data):
    from chart_data import method_lane_segments, method_mix_segments, method_pieces

    before = copy.deepcopy(data)
    segments = method_lane_segments(data, "a")
    assert [s["piece"] for s in segments] == data["method"]["journey_order"]
    by_piece = {s["piece"]: s for s in segments}
    assert by_piece["signin_layout"] == {
        "piece": "signin_layout",
        "fill": "flow_b",
        "state": "solid",
        "ring": True,
    }
    assert by_piece["landing_layout"]["state"] == "solid"
    assert by_piece["landing_layout"]["ring"] is False
    assert by_piece["font_family"]["state"] == "solid"
    assert by_piece["font_weight"]["state"] == "solid"
    assert by_piece["font_weight"]["fill"] == "flow_a"
    for lane in data["swap_stacking"]["lanes"]:
        source = method_lane_segments(data, lane["id"])
        mix = method_mix_segments(data, lane["id"])
        assert mix == [
            {**s, "state": "faded" if s["state"] == "running" else s["state"]} for s in source
        ]
    assert [p["id"] for p in method_pieces(data)] == data["method"]["journey_order"]
    assert data == before


@pytest.mark.parametrize("field", ["journey_order", "key_pieces"])
def test_method_rejects_unknown_piece(data, field):
    data["method"][field][0] = "missing"
    with pytest.raises(ValueError, match=field):
        validate(data)


@pytest.mark.parametrize("change", ["duplicate", "missing"])
def test_method_requires_complete_journey(data, change):
    order = data["method"]["journey_order"]
    if change == "duplicate":
        order[-1] = order[0]
    else:
        order.pop()
    with pytest.raises(ValueError, match="journey_order"):
        validate(data)


def test_method_rendering_bounds_steps_and_svg(data, faceoff_data):
    """Keep both themes contained and preserve nested animation groups and winner state."""
    import io
    import xml.etree.ElementTree as ET

    pytest.importorskip("matplotlib")
    import build_charts as charts
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    fonts = {}
    folder = Path(__file__).resolve().parents[1] / "charts"
    for path in (folder / "fonts").glob("*.ttf"):
        key = "Display" if "Display" in path.stem else path.stem.split("-")[-1]
        fonts[key] = font_manager.FontProperties(fname=str(path))

    def descendants(artist):
        yield artist
        if isinstance(artist, charts.SvgGroup):
            for child in artist.artists:
                yield from descendants(child)

    pending = copy.deepcopy(data)
    pending["swap_stacking"]["faceoff"] = None
    boxes = [
        (64, 196, 604, 566),
        (640, 196, 1196, 566),
        (1232, 196, 1856, 566),
        (64, 606, 1290, 1000),
        (1326, 606, 1856, 1000),
    ]
    for theme in ("light", "dark"):
        for step in range(1, 6):
            c = charts.make_canvas(theme, fonts)
            charts.method(c, pending, step)
            c.fig.canvas.draw()
            groups = {a.get_gid(): a for a in c.ax.get_children() if a.get_gid()}
            assert {f"panel-{i}" for i in range(1, step + 1)} <= groups.keys()
            assert f"panel-{step + 1}" not in groups
            for i in range(1, 5):
                assert (f"arrow-{i}-{i + 1}" in groups) == (i < step)
            assert ("footer" in groups) == (step == 5)
            for i, (x0, y0, x1, y1) in enumerate(boxes[:step], 1):
                for artist in descendants(groups[f"panel-{i}"]):
                    if isinstance(artist, charts.Text):
                        bounds = artist.get_window_extent(c.fig.canvas.get_renderer())
                        corners = c.ax.transData.inverted().transform(bounds.get_points())
                        assert corners[:, 0].min() >= x0
                        assert corners[:, 0].max() <= x1
                        assert corners[:, 1].min() >= y0
                        assert corners[:, 1].max() <= y1
            if step == 5:
                svg = io.StringIO()
                c.fig.savefig(svg, format="svg")
                root = ET.fromstring(svg.getvalue())
                ids = [node.attrib["id"] for node in root.iter() if "id" in node.attrib]
                assert len(ids) == len(set(ids))
                for gid in (
                    "title",
                    "footer",
                    "arrow-3-4",
                    "cyl-mix-a",
                    "cyl-best-mix",
                    "seg-lane-a-signin_layout",
                    "seg-best-mix-buttons",
                ):
                    assert gid in ids
            plt.close(c.fig)
        c = charts.make_canvas(theme, fonts)
        charts.method(c, faceoff_data)
        labels = [
            a.get_text()
            for artist in c.ax.get_children()
            for a in descendants(artist)
            if isinstance(a, charts.Text)
        ]
        assert "Mix A wins" in labels
        assert "?" not in labels
        plt.close(c.fig)
