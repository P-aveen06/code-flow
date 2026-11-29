"""Keep atomic, cohort-scoped JSONL records and serialize writes within each lane."""

import json
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile


def now() -> str:
    return datetime.now(timezone.utc).isoformat()


def timestamp(value: object) -> datetime:
    if not isinstance(value, str) or not value:
        raise ValueError("Expected a timezone-aware ISO timestamp.")
    try:
        parsed = datetime.fromisoformat(
            value[:-1] + "+00:00" if value.endswith("Z") else value
        )
    except ValueError:
        raise ValueError("Expected a timezone-aware ISO timestamp.") from None
    if parsed.utcoffset() is None:
        raise ValueError("Expected a timezone-aware ISO timestamp.")
    return parsed


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as file:
        temporary = Path(file.name)
        try:
            file.write(text)
            file.close()
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)


class RunLog:
    def __init__(self, directory: Path, digest: str, source: str):
        self.path = directory / source
        self.digest = digest
        self.source = source

    def file(self, round_id: str) -> Path:
        if not round_id or any(
            char not in "abcdefghijklmnopqrstuvwxyz_0123456789-" for char in round_id
        ):
            raise ValueError("Invalid round ID.")
        return self.path / f"{round_id}.jsonl"

    def get(self, round_id: str) -> dict:
        try:
            row = json.loads(self.file(round_id).read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise ValueError(
                f"Round {round_id} was not found in {self.source}."
            ) from None
        if row.get("source") != self.source:
            raise ValueError("Recorded round has a different traffic source.")
        if row["config"] != self.digest:
            raise ValueError(
                "The config changed. Use a new --run-dir or restore the round's config."
            )
        return row

    def rounds(self) -> list[dict]:
        return sorted(
            (self.get(path.stem) for path in self.path.glob("*.jsonl")),
            key=lambda row: row["started"],
        )

    def save(self, row: dict) -> None:
        write_atomic(
            self.file(row["id"]),
            json.dumps(row, sort_keys=True, allow_nan=False) + "\n",
        )

    @contextmanager
    def lock(self, lane: str):
        self.path.mkdir(parents=True, exist_ok=True)
        lock = self.path / f".lane-{lane}.lock"
        try:
            lock.mkdir()
        except FileExistsError:
            raise ValueError(
                f"Lane {lane.upper()} is busy. Check for an interrupted process before removing {lock}."
            ) from None
        try:
            yield
        finally:
            lock.rmdir()
