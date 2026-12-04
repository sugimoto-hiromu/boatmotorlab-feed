"""Compare official qualifying starts against the generated usage intervals."""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from build_real_data import NOT_A_RUN
from mbrace_parse import decode, parse_k


def audit(raw_dir, feed_path, first, last):
    data = json.loads(feed_path.read_text())
    expected, matched = Counter(), Counter()
    official, intervals = defaultdict(list), defaultdict(list)
    for path in sorted(raw_dir.glob("K*.TXT")):
        stamp = path.stem[1:]
        day = f"20{stamp[:2]}-{stamp[2:4]}-{stamp[4:]}"
        if first <= day <= last:
            for row in parse_k(decode(path)):
                if row["code"] not in NOT_A_RUN:
                    key = row["venue"], row["motor"], row["racer_no"]
                    official[key].append((day, row["finish"]))
                    expected[day, row["venue"]] += 1
    for row in data["usages"]:
        _, venue, motor, *_ = row["motorId"].split("-")
        key = venue, int(motor), int(row["racerId"][2:])
        intervals[key].append(row)
    samples = 0
    for key, starts in official.items():
        for day, _ in starts:
            if any(u["startDate"] <= day <= u["endDate"] for u in intervals[key]):
                matched[day, key[0]] += 1
        for u in intervals[key]:
            if not first <= u["startDate"] <= u["endDate"] <= last:
                continue
            finishes = Counter(f for d, f in starts if u["startDate"] <= d <= u["endDate"])
            actual = (sum(finishes.values()), *(finishes[n] for n in (1, 2, 3)))
            published = tuple(u[field] for field in ("raceCount", "firstPlaceCount", "secondPlaceCount", "thirdPlaceCount"))
            if actual != published:
                raise ValueError(f"official count mismatch: {u['usageId']}: {actual} != {published}")
            samples += 1
    print("date,venue,official_starts,matched_starts")
    for day, venue in sorted(expected):
        print(f"{day},{venue},{expected[day, venue]},{matched[day, venue]}")
    if not expected or expected != matched:
        raise ValueError(f"official coverage incomplete: {sum(expected.values()) - sum(matched.values())} starts")
    print(f"Verified {sum(matched.values())} starts and {samples} full usage intervals")


if __name__ == "__main__":
    audit(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:5])
