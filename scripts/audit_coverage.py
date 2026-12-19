"""Compare official qualifying starts against the generated usage intervals."""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from datetime import date
from build_real_data import NOT_A_RUN, load

# Counts independently reproduced from the official K archives during the audit.
INCIDENT_MINIMUM_STARTS = {
    "2026-11-12": 935,
    "2026-11-13": 931,
    "2026-11-14": 1001,
    "2026-11-15": 933,
    "2026-11-16": 717,
    "2026-11-17": 792,
    "2026-11-18": 717,
    "2026-11-19": 714,
    "2026-11-20": 723,
    "2026-11-21": 1000,
    "2026-11-22": 999,
    "2026-11-23": 932,
    "2026-11-24": 998,
    "2026-11-25": 932,
    "2026-11-26": 859,
    "2026-11-27": 1000,
    "2026-11-28": 751,
    "2026-11-29": 1137,
    "2026-11-30": 861,
    "2026-12-01": 862,
    "2026-12-02": 788,
    "2026-12-03": 860,
    "2026-12-04": 934,
    "2026-12-05": 1000,
    "2026-12-06": 922,
    "2026-12-07": 786,
    "2026-12-08": 791,
    "2026-12-09": 713,
    "2026-12-10": 864,
    "2026-12-11": 930,
    "2026-12-12": 992,
    "2026-12-13": 1218,
    "2026-12-14": 999,
    "2026-12-15": 933,
    "2026-12-16": 1002,
    "2026-12-17": 930,
    "2026-12-18": 933,
}


def audit(raw_dir, feed_path, first, last):
    data = json.loads(feed_path.read_text())
    expected, matched = Counter(), Counter()
    official, intervals = defaultdict(list), defaultdict(list)
    for d, rows in load(raw_dir.parent, date.fromisoformat(first), date.fromisoformat(last)).items():
        day = d.isoformat()
        for row in rows["k"]:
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
    totals = Counter()
    for day, venue in sorted(expected):
        print(f"{day},{venue},{expected[day, venue]},{matched[day, venue]}")
        totals[day] += expected[day, venue]
    for day, minimum in INCIDENT_MINIMUM_STARTS.items():
        if first <= day <= last and totals[day] < minimum:
            raise ValueError(f"official input incomplete: {day}: {totals[day]} < {minimum} independently verified starts")
    if not expected or expected != matched:
        raise ValueError(f"official coverage incomplete: {sum(expected.values()) - sum(matched.values())} starts")
    print(f"Verified {sum(matched.values())} starts and {samples} full usage intervals")


if __name__ == "__main__":
    audit(Path(sys.argv[1]), Path(sys.argv[2]), *sys.argv[3:5])
