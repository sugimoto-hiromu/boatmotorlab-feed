"""Build a deterministic recovery input from local official archives."""
import gzip
import json
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

from audit_coverage import INCIDENT_MINIMUM_STARTS
from build_real_data import NOT_A_RUN
from mbrace_parse import decode, parse_b, parse_k, racer_names_from_k


def generate(source, target):
    rows = {}
    for offset in range(20):
        day = date(2026, 11, 12) + timedelta(days=offset)
        stamp = day.strftime("%y%m%d")
        raw = decode(source / f"K{stamp}.TXT")
        results = parse_k(raw)
        starters = sum(row["code"] not in NOT_A_RUN for row in results)
        if starters != INCIDENT_MINIMUM_STARTS[day.isoformat()]:
            raise ValueError(f"{day}: verified result counts differ ({starters})")
        program = parse_b(decode(source / f"B{stamp}.TXT"))
        if not program:
            raise ValueError(f"{day}: no program rows")
        # Store daily counts, not race-by-race details or original files.
        counts = Counter((r["venue"], r["motor"], r["racer_no"], r["finish"] or 0,
                          r["code"] in NOT_A_RUN) for r in results)
        rates = {(r["venue"], r["motor"]): r["motor_two_rate"] for r in program}
        rows[day.isoformat()] = {
            "k": [[*key, count] for key, count in sorted(counts.items())],
            "b": [[*key, rate] for key, rate in sorted(rates.items())],
            "names": racer_names_from_k(raw),
        }
    payload = json.dumps(rows, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    target.write_bytes(gzip.compress(payload.encode(), mtime=0))


if __name__ == "__main__":
    generate(Path(sys.argv[1]), Path(sys.argv[2]))
