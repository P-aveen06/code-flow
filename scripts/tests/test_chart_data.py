"""Verify chart evidence, statistical calculations and data validation without matplotlib."""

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
    dodge,
    estimate,
    interval_points,
    load_data,
    ranks,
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
    assert len(points) == len(data["intervals"]["points"]) + 2 * len(columns)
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
    before = copy.deepcopy(data)
    assert len(bump_data(data)[1]) == len(data["bump"]["columns"])
    data["swap_stacking"]["faceoff"] = {
        "label": "Mixed flows",
        "reviewers": 9000,
        "rates": {"a": 35, "b": 34, "c": 36},
        "win": {"b": 30, "c": 70},
    }
    groups, columns = bump_data(data)
    assert groups[-1]["label"] == "Face-off: mixed flows"
    assert columns[-1]["rates"] == data["swap_stacking"]["faceoff"]["rates"]
    validate(data)
    assert data["bump"] == before["bump"]


@pytest.mark.parametrize("rates", [(0, 0.5, 10, 10), (0.5, 2, 10, 10), (0.5, 0.5, 0, 10)])
def test_invalid_estimation_inputs(rates):
    with pytest.raises(ValueError):
        estimate(*rates)
