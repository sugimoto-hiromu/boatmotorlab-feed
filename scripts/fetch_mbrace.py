#!/usr/bin/env python3
"""mbrace 日次ファイル(競走成績K・番組表B)を取得して展開する。再開可能。
使い方: fetch_mbrace.py START END WORKDIR   (日付は YYYY-MM-DD)
- WORKDIR/lzh/ に取得、WORKDIR/txt/ に展開(Shift_JISのまま)。リポジトリには保存しない。
- 負荷配慮: 1リクエスト/秒、失敗時は最大3回再試行。未取得日は次回も確認。
"""
import sys, os, time, subprocess, tempfile
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mbrace_parse import _blocks, decode, parse_b, parse_k
from backfill_input import recovery_days

UA = "BoatMotorLab-research/1.0 (personal analysis; contact via App Store page)"

# 津「熱いぜ！夏男大集合」の開催中止。公式日程で確認済みの場・日だけを扱う。
# https://www.boatrace.jp/owpc/pc/race/raceindex?hd=20260728&jcd=09
CANCELLED = {("K260730.TXT", "09"), ("K260731.TXT", "09"), ("K260801.TXT", "09")}


def input_error(kind, path):
    content = decode(path)
    if kind == "K" and "全レース終了後に登録" in content:
        marker = "全レース終了後に登録"
        pending = [venue for venue, lines in _blocks(content, "K")
                   for line in lines if marker in line]
        unknown = [venue for venue in pending if (Path(path).name, venue) not in CANCELLED]
        if unknown or len(pending) != content.count(marker):
            return f"results not finalized: venues {unknown or 'unidentified'}"
    parse = parse_k if kind == "K" else parse_b
    if not parse(content):
        return "no readable rows"
    return None


def fetch(kind, d, work):
    yymmdd = d.strftime("%y%m%d")
    name = f"{kind.lower()}{yymmdd}"
    lzh = os.path.join(work, "lzh", f"{name}.lzh")
    txt = os.path.join(work, "txt", f"{kind.upper()}{yymmdd}.TXT")
    if os.path.exists(txt) and not input_error(kind, txt):
        return "cached"
    url = f"https://www1.mbrace.or.jp/od2/{kind.upper()}/{d.strftime('%Y%m')}/{name}.lzh"
    # Python.org版PythonはCA証明書が無いことがあるため、検証を無効化せず curl で取得する
    for attempt in range(3):
        r = subprocess.run(["curl", "-sS", "-A", UA, "--max-time", "30", "-o", lzh, "-w", "%{http_code}", url],
                           capture_output=True, text=True)
        code = r.stdout.strip()
        if r.returncode == 0 and code == "200":
            with tempfile.TemporaryDirectory(dir=os.path.dirname(txt)) as staging:
                result = subprocess.run(["bsdtar", "-xf", lzh, "-C", staging], capture_output=True)
                extracted = os.path.join(staging, os.path.basename(txt))
                if result.returncode:
                    reason = f"archive extraction failed (exit {result.returncode}): {result.stderr.decode(errors='replace').strip()}"
                elif not os.path.isfile(extracted):
                    reason = f"archive missing {os.path.basename(txt)}"
                else:
                    reason = input_error(kind, extracted)
                    if not reason:
                        os.replace(extracted, txt)
                        return "ok"
        else:
            reason = f"HTTP {code}, curl exit {r.returncode}: {r.stderr.strip()}"
        print(f"{kind} {d} attempt {attempt + 1}/3: {reason}", file=sys.stderr, flush=True)
        if attempt < 2:
            time.sleep(3 * (attempt + 1))
    return "missing" if r.returncode == 0 and code == "404" else "failed"

def main():
    start, end, work = date.fromisoformat(sys.argv[1]), date.fromisoformat(sys.argv[2]), sys.argv[3]
    os.makedirs(os.path.join(work, "lzh"), exist_ok=True)
    os.makedirs(os.path.join(work, "txt"), exist_ok=True)
    through = date.fromisoformat(sys.argv[4]) if len(sys.argv) > 4 else end
    results_end = date.fromisoformat(sys.argv[5]) if len(sys.argv) > 5 else end
    d, stats, failures = start, {}, []
    while d <= end:
        for kind in ("K", "B"):
            if kind == "K" and d > results_end:
                continue
            recovered = recovery_days().get(d.isoformat(), {})
            if recovered.get(kind.lower()):
                stats["verified recovery"] = stats.get("verified recovery", 0) + 1
                continue
            s = fetch(kind, d, work)
            stats[s] = stats.get(s, 0) + 1
            if s == "failed" or (s == "missing" and d <= through):
                failures.append(f"{kind} {d}: {s}")
            if s != "cached":
                time.sleep(1.0)
        d += timedelta(days=1)
    print(stats)
    if failures:
        sys.exit("Required data unavailable: " + ", ".join(failures))

if __name__ == "__main__":
    main()
