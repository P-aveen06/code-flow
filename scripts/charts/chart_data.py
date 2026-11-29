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


def bump_data(data: dict[str, Any]) -> tuple[list[dict], list[dict]]:
    """Include the future face-off only when the data supplies its column."""
    groups = list(data["bump"]["groups"])
    columns = list(data["bump"]["columns"])
    # Future face-off: use the same rates/exposures/win schema as a bump column.
    faceoff = data["swap_stacking"].get("faceoff")
    if faceoff:
        groups.append(
            {
                "id": "faceoff",
                "label": "Face-off: mixed flows",
                "sample": f"{faceoff['reviewers']:,}",
            }
        )
        columns.append({**faceoff, "group": "faceoff"})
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
    groups, columns = bump_data(data)
    group_ids = {group["id"] for group in groups}
    for column in columns:
        if set(column["rates"]) != set("abc"):
            raise ValueError("Every bump column needs rates for a, b and c")
        if column["group"] not in group_ids:
            raise ValueError(f"Unknown bump group: {column['group']}")
        if "callout" in column and column["callout"] not in data["bump"]["callouts"]:
            raise ValueError(f"Unknown callout: {column['callout']}")
    for row in data["ladder"]:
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
