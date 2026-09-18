"""Small on-disk state: which stories have already been opened."""

from __future__ import annotations

import json
import os
from pathlib import Path


def state_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME")
    root = Path(base) if base else Path.home() / ".local" / "state"
    return root / "hn-tui" / "visited.json"


class VisitedStore:
    """Remembers opened story ids so the list can dim them. Never fatal if it fails."""

    def __init__(self, path: Path | None = None, limit: int = 2000) -> None:
        self.path = path if path is not None else state_path()
        self.limit = limit
        self.order: list[int] = []
        self.ids: set[int] = set()
        self.load()

    def load(self) -> None:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            self.order = [int(i) for i in data.get("visited", [])][-self.limit :]
        except (OSError, ValueError, AttributeError):
            self.order = []
        self.ids = set(self.order)

    def add(self, item_id: int) -> None:
        if item_id in self.ids:
            return
        self.ids.add(item_id)
        self.order.append(item_id)
        if len(self.order) > self.limit:
            dropped = self.order[: -self.limit]
            self.order = self.order[-self.limit :]
            self.ids.difference_update(dropped)
        self.save()

    def __contains__(self, item_id: object) -> bool:
        return item_id in self.ids

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps({"visited": self.order}), encoding="utf-8")
        except OSError:
            pass  # A read-only home is not a reason to stop reading Hacker News.
