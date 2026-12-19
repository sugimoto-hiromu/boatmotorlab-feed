#!/usr/bin/env python3
"""日次更新: 直近N日の競走成績・番組表を取得(取得済みは再取得しない)→ real_data.json と manifest.json を出力する。
使い方: daily_update.py WORKDIR OUTDIR [日数=183]
cron(GitHub Actions)から毎日1回。WORKDIRはキャッシュして使い回す。"""
import os, sys, subprocess
from datetime import datetime, timedelta, timezone

here = os.path.dirname(os.path.abspath(__file__))

def update(work, out, days, today):
    # 当日の成績は場ごとに順次公開され、朝は空でも HTTP 200 になる。
    # キャッシュに当日分が残っていても、集計は前日まで。番組表のみ当日まで必須。
    last_result = (today - timedelta(days=1)).isoformat()
    start = (today - timedelta(days=days)).isoformat()
    os.makedirs(os.path.join(work, "txt"), exist_ok=True)
    os.makedirs(out, exist_ok=True)
    subprocess.run([sys.executable, "-I", os.path.join(here, "fetch_mbrace.py"),
                    start, today.isoformat(), work, today.isoformat(), last_result], check=True)
    subprocess.run([sys.executable, "-I", os.path.join(here, "build_real_data.py"), "build", work,
                    os.path.join(out, "real_data.json"), start, last_result], check=True)


if __name__ == "__main__":
    jst = datetime.now(timezone(timedelta(hours=9))).date()
    update(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 183, jst)
