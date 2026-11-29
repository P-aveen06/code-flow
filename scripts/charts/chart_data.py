"""Load experiment evidence and compute chart statistics without plotting dependencies."""

import json
import math
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import NormalDist, median
from typing import Any


@dataclass(frozen=True)
class Interval:
    lift: float
    low: float
    high: float
    win: float
    source: str = "computed"


@dataclass(frozen=True)
class Point:
    id: str
    family: str
    label: str
    x: float
    interval: Interval
    display_x: float = 0


def estimate(p0: float, p1: float, n0: float, n1: float) -> Interval:
    """Return relative percentage lift, delta interval and normal win probability."""
    if not 0 < p0 < 1 or not 0 <= p1 <= 1 or min(n0, n1) <= 0:
        raise ValueError("Rates must be fractions and exposures must be positive")
    lift = p1 / p0 - 1
    variance = p1 * (1 - p1) / n1 / p0**2 + p1**2 * (1 - p0) / n0 / p0**3
    error = math.sqrt(variance)
    win = NormalDist().cdf(lift / error) if error else float(lift > 0)
    return Interval(lift * 100, (lift - 1.96 * error) * 100, (lift + 1.96 * error) * 100, win * 100)


def lane_cells(data: dict) -> dict[str, list[dict]]:
    """Return ordered piece cells per lane, rejecting unsupported swap decisions."""
    swap = data["swap_stacking"]
    pieces = {piece["id"] for piece in swap["pieces"]}
    result = {}
    for lane in swap["lanes"]:
        baseline = lane["baseline"]
        context = f"Lane {lane['id']}"
        if baseline not in "abc" or len(baseline) != 1:
            raise ValueError(f"{context}: invalid baseline {baseline}")
        if lane.get("running") is not None and lane["running"] not in pieces:
            raise ValueError(f"{context}: unknown running piece {lane['running']}")
        rounds = {}
        for round_ in lane["rounds"]:
            piece, kept = round_["piece"], round_["kept"]
            context = f"Lane {lane['id']}, piece {piece}"
            if piece not in pieces:
                raise ValueError(f"{context}: unknown piece")
            if piece in rounds:
                raise ValueError(f"{context}: duplicate round")
            if kept not in ("a", "b", "c"):
                raise ValueError(f"{context}: invalid kept flow {kept}")
            challengers = set("abc") - {baseline}
            if not challengers <= round_["win"].keys():
                raise ValueError(f"{context}: missing challenger win probability")
            if kept != baseline and round_["win"][kept] < swap["threshold"]:
                raise ValueError(f"{context}: swapped piece is below threshold")
            if kept == baseline and any(
                round_["win"][flow] >= swap["threshold"] for flow in challengers
            ):
                raise ValueError(f"{context}: held piece has a challenger at threshold")
            rounds[piece] = round_
        cells = []
        for piece in swap["pieces"]:
            round_ = rounds.get(piece["id"])
            if round_:
                state = "swapped" if round_["kept"] != baseline else "held"
            elif piece["id"] == lane.get("running"):
                state = "running"
            else:
                state = "pending"
            cells.append(
                {
                    **piece,
                    "state": state,
                    "kept": round_["kept"] if round_ else None,
                    "win": dict(round_["win"]) if round_ else {},
                }
            )
        result[lane["id"]] = cells
    return result


def combined_tile_indexes(lane: dict, piece_ids: list[str]) -> list[int]:
    """Return the indexes of combined-round pieces in the chart's display order."""
    combined_pieces = {round_["piece"] for round_ in lane["rounds"] if round_.get("combined")}
    return [index for index, piece in enumerate(piece_ids) if piece in combined_pieces]


def swap_reviewers(data: dict) -> int:
    """Count reviewers once per completed round, plus any face-off reviewers."""
    swap = data["swap_stacking"]
    rounds = {round_["round"] for lane in swap["lanes"] for round_ in lane["rounds"]}
    faceoff = swap.get("faceoff") or {}
    early = faceoff.get("early") or {}
    return (
        len(rounds) * swap["reviewers_per_round"]
        + faceoff.get("reviewers", 0)
        + early.get("reviewers", 0)
    )


def ladder_rows(data: dict) -> list[dict]:
    """Keep explicit reviewer counts and resolve rows marked for a derived count."""
    return [
        {
            **row,
            "reviewers": swap_reviewers(data)
            if row.get("reviewers") == "from_swap"
            else row.get("reviewers"),
        }
        for row in data["ladder"]
    ]


def ladder_totals_text(totals: dict) -> str:
    """Format the totals line for completed and in-progress experiments."""
    multiple = totals["flag_requests_floor"] // totals["cloud_free_requests_per_month"]
    so_far = "" if totals.get("final") is True else " so far"
    return (
        f"{totals['reviewers']:,} simulated reviewers{so_far} · "
        f"{totals['flag_requests_floor']:,}+ flag requests · more than {multiple}× the "
        f"{totals['cloud_free_requests_per_month']:,} requests a month on Flagsmith Cloud "
        "Free, so Flagsmith runs self-hosted in Docker"
    )


def faceoff_step_count(data: dict) -> int:
    """Count the composition and result frames in the face-off sequence."""
    faceoff = data["swap_stacking"].get("faceoff") or {}
    return 3 if faceoff.get("early") else 2


def faceoff_interval(arm: dict, control_rate: float | None = None) -> tuple[float, float]:
    """Project supplied relative lift bounds onto the control rate, or estimate rate bounds."""
    if "lift" in arm and control_rate is not None:
        _, low, high = arm["lift"]
        return control_rate * (1 + low / 100), control_rate * (1 + high / 100)
    p = arm["rate"] / 100
    if not 0 <= p <= 1 or arm["exposures"] <= 0:
        raise ValueError("Face-off rates and exposures must be valid")
    half = 1.96 * math.sqrt(p * (1 - p) / arm["exposures"]) * 100
    return arm["rate"] - half, arm["rate"] + half


def faceoff_column(result: dict, label: str, **fields: str) -> dict:
    """Adapt an arms block or an older column to the bump chart."""
    column = {**result, "group": "faceoff", "label": label, **fields}
    if "arms" not in result:
        return column

    arms = result["arms"]
    column["rates"] = {flow: arm["rate"] for flow, arm in arms.items()}
    column["exposures"] = {flow: arm["exposures"] for flow, arm in arms.items()}
    if result["control"] == "a":
        column["win"] = {flow: arms[flow]["win"] for flow in "bc"}
        column["lift"] = {flow: arms[flow]["lift"] for flow in "bc" if "lift" in arms[flow]}
    else:
        column["win"] = {
            flow: estimate(
                arms["a"]["rate"] / 100,
                arms[flow]["rate"] / 100,
                arms["a"]["exposures"],
                arms[flow]["exposures"],
            ).win
            for flow in "bc"
        }
    return column


def bump_data(data: dict[str, Any]) -> tuple[list[dict], list[dict]]:
    """Append the face-off rounds when their results are available."""
    groups = list(data["bump"]["groups"])
    columns = list(data["bump"]["columns"])
    faceoff = data["swap_stacking"].get("faceoff")
    if faceoff:
        early = faceoff.get("early")
        groups.append(
            {
                "id": "faceoff",
                "label": "Face-off",
                "sample": "mixed flows" if early else f"{faceoff['reviewers']:,}",
            }
        )
        if early:
            columns.extend(
                [
                    faceoff_column(early, f"{early['reviewers']:,}", callout="faceoff_early"),
                    faceoff_column(faceoff, f"{faceoff['reviewers']:,}", callout="faceoff_confirm"),
                ]
            )
        else:
            columns.append(faceoff_column(faceoff, faceoff.get("label", "Mixed flows")))
    return groups, columns


def ranks(column: dict) -> dict[str, int]:
    order = sorted(
        "abc", key=lambda flow: (-column["rates"][flow], -column.get("win", {}).get(flow, 50))
    )
    return {flow: index + 1 for index, flow in enumerate(order)}


def clear_flags(column: dict, threshold: float) -> dict[str, bool]:
    clear = {
        flow: column["win"][flow] >= threshold or column["win"][flow] <= 100 - threshold
        for flow in "bc"
    }
    return {"a": all(clear.values()), **clear}


def column_interval(column: dict, flow: str) -> Interval:
    exposures = column.get("exposures", dict.fromkeys("abc", column["reviewers"] / 3))
    interval = estimate(
        column["rates"]["a"] / 100, column["rates"][flow] / 100, exposures["a"], exposures[flow]
    )
    if flow in column.get("lift", {}):
        lift, low, high = column["lift"][flow]
        return Interval(lift, low, high, column["win"][flow], "flagsmith")
    return interval


def interval_points(data: dict) -> list[Point]:
    points = []
    for point in data["intervals"]["points"]:
        lift, low, high = point["lift"]
        computed = estimate(
            point["rate_control"] / 100,
            point["rate_variant"] / 100,
            point["n_control"],
            point["n_variant"],
        )
        points.append(
            Point(
                point["id"],
                point["family"],
                point["label"],
                point["n_variant"],
                Interval(lift, low, high, computed.win, "flagsmith"),
            )
        )
    if data["intervals"]["from_bump"]:
        for column in bump_data(data)[1]:
            for flow in "bc":
                x = column.get("exposures", {}).get(flow, column["reviewers"] / 3)
                points.append(
                    Point(
                        f"{column['group']}:{column['label']}:{flow}",
                        flow,
                        column["label"],
                        x,
                        column_interval(column, flow),
                    )
                )
    return points


def dodge(points: list[Point]) -> list[Point]:
    """Cluster nearby sample sizes, then spread in input order about their median."""
    clusters: list[list[int]] = []
    for index in sorted(range(len(points)), key=lambda i: points[i].x):
        if not clusters or points[index].x > min(points[i].x for i in clusters[-1]) * 1.25:
            clusters.append([])
        clusters[-1].append(index)
    result = list(points)
    for cluster in clusters:
        cluster.sort()
        centre = median(points[i].x for i in cluster)
        spread = 0.04 if len(cluster) == 2 else 0.15
        for position, index in enumerate(cluster):
            offset = spread * (2 * position / (len(cluster) - 1) - 1) if len(cluster) > 1 else 0
            result[index] = replace(points[index], display_x=centre * math.exp(offset))
    return result


def validate(data: dict) -> None:
    lane_cells(data)
    method_pieces(data)
    groups, columns = bump_data(data)
    group_ids = {group["id"] for group in groups}
    for column in columns:
        if set(column["rates"]) != set("abc"):
            raise ValueError("Every bump column needs rates for a, b and c")
        if column["group"] not in group_ids:
            raise ValueError(f"Unknown bump group: {column['group']}")
        if "callout" in column and column["callout"] not in data["bump"]["callouts"]:
            raise ValueError(f"Unknown callout: {column['callout']}")
    for row in ladder_rows(data):
        if row["status"] == "done" and not row.get("reviewers"):
            raise ValueError(f"Completed ladder stage needs reviewers: {row['id']}")
    ids = {point.id for point in interval_points(data)}
    for track in data["intervals"]["tracks"].values():
        for point_id in track["points"]:
            if point_id not in ids:
                raise ValueError(f"Unknown track point: {point_id}")


def load_data(path: Path) -> dict:
    data = json.loads(path.read_text())
    validate(data)
    return data


def method_pieces(data: dict) -> list[dict]:
    """Resolve journey order and reject missing, repeated or unknown pieces."""
    pieces = {piece["id"]: piece for piece in data["swap_stacking"]["pieces"]}
    method = data["method"]
    order = method["journey_order"]
    if len(order) != len(set(order)) or set(order) != set(pieces):
        raise ValueError("method journey_order must name every real piece exactly once")
    if not set(method["key_pieces"]) <= pieces.keys():
        raise ValueError("method key_pieces must name real pieces")
    for experiment in method["feature_experiments"]:
        if experiment["piece"] not in pieces:
            raise ValueError("method feature experiment must name a real piece")
    return [dict(pieces[piece]) for piece in order]


def method_lane_segments(data: dict, lane_id: str) -> list[dict]:
    """Describe cylinder segments in journey order without plotting or mutation."""
    pieces = method_pieces(data)
    cells = {cell["id"]: cell for cell in lane_cells(data)[lane_id]}
    lane = next(lane for lane in data["swap_stacking"]["lanes"] if lane["id"] == lane_id)
    return [
        {
            "piece": piece["id"],
            "fill": f"flow_{cells[piece['id']]['kept'] or lane['baseline']}",
            "state": "solid"
            if cells[piece["id"]]["kept"]
            else ("running" if cells[piece["id"]]["state"] == "running" else "faded"),
            "ring": cells[piece["id"]]["state"] == "swapped",
        }
        for piece in pieces
    ]


def method_mix_segments(data: dict, lane_id: str) -> list[dict]:
    """Use the lane's choices, with all unfinished pieces faded in the mix."""
    return [
        {**segment, "state": "faded" if segment["state"] == "running" else segment["state"]}
        for segment in method_lane_segments(data, lane_id)
    ]
