import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import build_real_data
import check_delivery


class FirstProgramAppearanceTest(unittest.TestCase):
    def generate(self, root, omit=False):
        # 桐生 2026-12-21: 同一の初出機が1R 2号艇と10R 4号艇で使用。
        lines = ["01BBGN"]
        for race, special in [(1, 2), (10, 4)]:
            lines.append(f" {race}R 予選")
            for boat in range(1, 7):
                if boat == special:
                    if not omit:
                        lines.append(f"{boat} 4965福岡泉水29兵庫51B1 4.59 25.00 6.25 55.00 18  0.00 67  0.00")
                else:
                    lines.append(f"{boat} {4100+boat}試験太郎30東京52A2 5.20 33.00 4.80 30.00 {20+boat} 21.00 31 35.00")
        (root / "txt").mkdir()
        (root / "txt/B261221.TXT").write_text("\n".join(lines + ["01BEND"]), encoding="cp932")
        known = [{"venue": "01", "motor": 20+i, "code": "K0"} for i in range(1, 7)]
        days = {date(2026, 12, 20): {"b": [], "k": known, "names": {}}}
        with patch.object(build_real_data, "load", return_value=days):
            return build_real_data.build(str(root), str(root / "real_data.json"))

    def test_first_appearance_preserves_both_entries_without_inventing_results(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            data = self.generate(root)
            self.assertEqual([(r["raceNumber"], r["boat"], r["racerId"]) for r in data["races"]
                              if r["motorNumber"] == 18], [(1, 2, "r-4965"), (10, 4, "r-4965")])
            motors = [m for m in data["motors"] if m["motorNumber"] == 18]
            self.assertEqual(len(motors), 1)
            self.assertEqual(motors[0]["introductionDate"], "2026-12-21")
            self.assertEqual(motors[0]["activeStatus"], "active")
            self.assertEqual([e["sampleSize"] for e in data["evaluations"]
                              if e["motorId"] == motors[0]["motorId"]], [0])
            self.assertEqual((data["usages"], data["raceResults"]), ([], []))
            check_delivery.check(root, date(2026, 12, 21))

    def test_incomplete_program_still_blocks_publication(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            self.generate(root, omit=True)
            with self.assertRaisesRegex(ValueError, "incomplete or duplicate"):
                check_delivery.check(root, date(2026, 12, 21))
