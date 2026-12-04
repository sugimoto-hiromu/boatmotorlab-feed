import unittest

from mbrace_parse import parse_b


class ProgramRatesTest(unittest.TestCase):
    def test_full_width_rate_columns_keep_all_six_boats(self):
        cases = (
            ("20", "7", 2, 8, 33, "  8100.00 33 30.00"),
            ("18", "9", 4, 61, 33, " 61 37.60 33100.00"),
            ("18", "9", 4, 61, 33, " 61100.0033100.00"),
        )
        for venue, race, special, motor, boat_no, columns in cases:
            with self.subTest(columns=columns):
                lines = [venue + "BBGN", f" {race}R 予選"]
                for boat in range(1, 7):
                    values = columns if boat == special else " 42 33.33 21 35.51"
                    lines.append(f"{boat} 3401上田隆章59香川54B1 4.64100.00 4.79100.00{values} 531")
                rows = parse_b("\n".join(lines + [venue + "BEND"]))
                self.assertEqual([r["boat"] for r in rows], list(range(1, 7)))
                self.assertEqual((rows[special - 1]["motor"], rows[special - 1]["boat_no"]), (motor, boat_no))


if __name__ == "__main__":
    unittest.main()
