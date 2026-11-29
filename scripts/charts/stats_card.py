"""Draw the light and dark README stats cards from the recorded totals."""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Theme:
    bg: str
    text: str
    muted: str
    grid: str
    band: str
    flow_a: str


@dataclass(frozen=True)
class Tile:
    value: str
    label: str
    detail: str = ""


def render_tile(tile: Tile, theme: Theme, x: int) -> str:
    detail = ""
    if tile.detail:
        detail = (
            f'\n    <text x="24" y="224" font-size="20" fill="{theme.muted}">{tile.detail}</text>'
        )
    return f'''  <g transform="translate({x} 68)">
    <rect width="288" height="264" rx="16" fill="{theme.band}" stroke="{theme.grid}"/>
    <rect x="24" y="36" width="36" height="5" rx="2.5" fill="{theme.flow_a}"/>
    <text x="24" y="147" font-size="52" font-weight="700">{tile.value}</text>
    <text x="24" y="188" font-size="20" font-weight="600">{tile.label}</text>{detail}
  </g>'''


def render_card(tiles: list[Tile], theme: Theme) -> str:
    tile_svg = "\n".join(
        render_tile(tile, theme, 48 + index * 304) for index, tile in enumerate(tiles)
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="1600" height="400"
     viewBox="0 0 1600 400" role="img" aria-labelledby="title"
     font-family="Inter, system-ui, sans-serif" fill="{theme.text}">
  <title>code-flow and Flagsmith in numbers</title>
  <rect width="1600" height="400" rx="24" fill="{theme.bg}"/>
{tile_svg}
</svg>
'''


def main() -> None:
    charts = Path(__file__).resolve().parents[2] / "docs" / "charts"
    numbers = json.loads(Path("/tmp/readme-numbers.json").read_text(encoding="utf-8"))
    totals = json.loads((charts / "experiments.json").read_text(encoding="utf-8"))["totals"]
    requests_in_millions = totals["flag_requests_floor"] / 1_000_000
    tiles = [
        Tile(
            f"{numbers['FLAGS_TOTAL']:,}",
            "Feature flags",
            f"{numbers['FLAGS_ON_PROD']:,} on in Production",
        ),
        Tile(
            f"{numbers['EXPERIMENTS_TOTAL']:,}",
            "Experiments",
            f"{numbers['EXPERIMENTS_COMPLETED']:,} completed",
        ),
        Tile(f"{totals['reviewers']:,}", "Simulated reviewers"),
        Tile(f"{requests_in_millions:g}M+", "Flag requests"),
        Tile(f"{numbers['ENVIRONMENTS_TOTAL']:,}", "Flagsmith environments"),
    ]
    light = Theme("#FFFFFF", "#17151F", "#5A5670", "#E6E3F0", "#F3F2F8", "#5B3DF5")
    dark = Theme("#131218", "#EDEBF5", "#A29EB6", "#2B2935", "#1E1C27", "#8B78FF")
    (charts / "stats.svg").write_text(render_card(tiles, light), encoding="utf-8")
    (charts / "stats-dark.svg").write_text(render_card(tiles, dark), encoding="utf-8")


if __name__ == "__main__":
    main()
