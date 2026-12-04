"""Reject unusable feeds before publishing."""
import hashlib
import json
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo


def check(directory, today):
    manifest = json.loads((directory / "manifest.json").read_text())
    raw = (directory / "real_data.json").read_bytes()
    feed = json.loads(raw)
    if (manifest["version"], manifest["file"], manifest["bytes"], manifest["sha256"]) != (
        1, "real_data.json", len(raw), hashlib.sha256(raw).hexdigest()
    ) or len(raw) > 40_000_000:
        raise ValueError("manifest integrity check failed")
    as_of = date.fromisoformat(feed["meta"]["generatedFor"])
    age = (today - as_of).days
    if feed["meta"]["generatedFor"] != manifest["generatedFor"] or not 0 <= age < 2:
        raise ValueError(f"stale or invalid data: {as_of}, age={age} days")
    groups = defaultdict(Counter)
    dates = set()
    for row in feed["races"]:
        dates.add(date.fromisoformat(row["date"]))
        groups[row["date"], row["venueId"], row["raceNumber"]][row["boat"]] += 1
    if len(dates) != 1 or not 0 <= (next(iter(dates)) - as_of).days <= 1:
        raise ValueError(f"invalid lineup date: {dates}")
    expected = Counter(range(1, 7))
    bad = {key: dict(boats) for key, boats in groups.items() if boats != expected}
    if bad:
        raise ValueError(f"incomplete or duplicate lineup rows: {bad}")
    print(f"Feed validated: {as_of}, age={age} days, {len(groups)} complete races")


if __name__ == "__main__":
    check(Path(sys.argv[1]), datetime.now(ZoneInfo("Asia/Tokyo")).date())
