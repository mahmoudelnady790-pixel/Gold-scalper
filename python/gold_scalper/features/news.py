"""News blackout (layer for D9). Events come from mql5 Scripts/GoldScalper/ExportNewsCalendar.mq5,
which writes Files/GoldScalper/news_events.csv: time_server;currency;importance;name (server time)."""

from __future__ import annotations

import bisect
import csv
from datetime import datetime, timedelta
from pathlib import Path


def load_events(path: Path, currencies=("USD",), min_importance: int = 3) -> list[datetime]:
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter=";"):
            if row["currency"] in currencies and int(row["importance"]) >= min_importance:
                out.append(datetime.strptime(row["time_server"], "%Y.%m.%d %H:%M"))
    return sorted(out)


def in_blackout(events: list[datetime], t: datetime, before_min: int, after_min: int) -> bool:
    """True if an event is within [t - after, t + before]. With both windows 0 it is never a blackout."""
    if before_min <= 0 and after_min <= 0:
        return False
    i = bisect.bisect_left(events, t - timedelta(minutes=after_min))
    return i < len(events) and events[i] <= t + timedelta(minutes=before_min)
