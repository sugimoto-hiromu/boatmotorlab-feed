"""Use the independently verified, one-time incident recovery input."""
import gzip
import json
from functools import lru_cache
from pathlib import Path

SEED = Path(__file__).resolve().parent.parent / "recovery" / "2026-11-results.json.gz"


@lru_cache(maxsize=1)
def recovery_days():
    if not SEED.exists():
        return {}
    with gzip.open(SEED, "rt", encoding="utf-8") as source:
        return json.load(source)
