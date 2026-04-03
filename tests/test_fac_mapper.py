import csv
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

import fac_mapper

REPO_ROOT = Path(__file__).resolve().parent.parent


def write_csv(path, fieldnames, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


class FacMapperTests(unittest.TestCase):
    def test_main_writes_json_and_issue_reports(self):
        with tempfile.TemporaryDirectory() as tempdir:
            tmp_path = Path(tempdir)
            fangraphs_path = tmp_path / "fangraphs.csv"
            idmap_path = tmp_path / "idmap.csv"
            outdir = tmp_path / "out"

            write_csv(
                fangraphs_path,
                ["MLBAMID", "NameASCII", "Dollars", "Team", "POS"],
                [
                    {"MLBAMID": "111", "NameASCII": "Player A", "Dollars": "$20", "Team": "ATL", "POS": "1B"},
                    {"MLBAMID": "111", "NameASCII": "Player A", "Dollars": "$20", "Team": "ATL", "POS": "1B"},
                    {"MLBAMID": "222", "NameASCII": "Player B", "Dollars": "$9", "Team": "NYM", "POS": "SP"},
                    {"MLBAMID": "333", "NameASCII": "Player C", "Dollars": "$7", "Team": "SEA", "POS": "OF"},
                    {"MLBAMID": "444", "NameASCII": "Player D", "Dollars": "$5", "Team": "LAD", "POS": "SS"},
                ],
            )
            write_csv(
                idmap_path,
                ["MLBAMID", "YAHOOID", "YAHOONAME"],
                [
                    {"MLBAMID": "111", "YAHOOID": "9001", "YAHOONAME": "Player A"},
                    {"MLBAMID": "222", "YAHOOID": "", "YAHOONAME": "Player B"},
                    {"MLBAMID": "333", "YAHOOID": "9003", "YAHOONAME": "Player C"},
                ],
            )

            exit_code = fac_mapper.main(
                [
                    "--fangraphs",
                    str(fangraphs_path),
                    "--idmap",
                    str(idmap_path),
                    "--outdir",
                    str(outdir),
                    "--outname",
                    "merged.json",
                    "--output-issues",
                    "all",
                ]
            )

            self.assertEqual(exit_code, 0)

            merged_rows = json.loads((outdir / "merged.json").read_text(encoding="utf-8"))
            self.assertEqual(
                merged_rows,
                [
                    {
                        "YAHOOID": "9001",
                        "Dollars": 20,
                        "YAHOONAME": "Player A",
                        "Team": "ATL",
                        "Position": "1B",
                    },
                    {
                        "YAHOOID": "9003",
                        "Dollars": 7,
                        "YAHOONAME": "Player C",
                        "Team": "SEA",
                        "Position": "OF",
                    },
                ],
            )
            self.assertEqual(len(list(outdir.glob("nomatch-*.csv"))), 1)
            self.assertEqual(len(list(outdir.glob("incomplete-*.csv"))), 1)

    def test_default_output_dir_uses_current_working_directory(self):
        with tempfile.TemporaryDirectory() as tempdir:
            tmp_path = Path(tempdir)
            write_csv(
                tmp_path / "fangraphs.csv",
                ["MLBAMID", "NameASCII", "Dollars", "Team", "POS"],
                [{"MLBAMID": "111", "NameASCII": "Player A", "Dollars": "$20", "Team": "ATL", "POS": "1B"}],
            )
            write_csv(
                tmp_path / "idmap.csv",
                ["MLBAMID", "YAHOOID", "YAHOONAME"],
                [{"MLBAMID": "111", "YAHOOID": "9001", "YAHOONAME": "Player A"}],
            )

            previous_cwd = Path.cwd()
            os.chdir(tmp_path)
            try:
                exit_code = fac_mapper.main(
                    [
                        "--fangraphs",
                        "fangraphs.csv",
                        "--idmap",
                        "idmap.csv",
                        "--outname",
                        "result",
                    ]
                )
            finally:
                os.chdir(previous_cwd)

            self.assertEqual(exit_code, 0)
            self.assertTrue((tmp_path / "export" / "result.json").exists())

    def test_run_returns_friendly_error_for_missing_file(self):
        with tempfile.TemporaryDirectory() as tempdir:
            tmp_path = Path(tempdir)
            write_csv(
                tmp_path / "idmap.csv",
                ["MLBAMID", "YAHOOID", "YAHOONAME"],
                [{"MLBAMID": "111", "YAHOOID": "9001", "YAHOONAME": "Player A"}],
            )

            stderr_buffer = io.StringIO()
            with redirect_stderr(stderr_buffer):
                exit_code = fac_mapper.run(
                    [
                        "--fangraphs",
                        str(tmp_path / "missing.csv"),
                        "--idmap",
                        str(tmp_path / "idmap.csv"),
                    ]
                )

            self.assertEqual(exit_code, 1)
            self.assertIn("Error: Fangraphs CSV file not found", stderr_buffer.getvalue())

    def test_example_files_match_expected_output(self):
        examples_dir = REPO_ROOT / "examples"

        with tempfile.TemporaryDirectory() as tempdir:
            outdir = Path(tempdir) / "out"

            exit_code = fac_mapper.main(
                [
                    "--fangraphs",
                    str(examples_dir / "fangraphs-hitters.csv"),
                    str(examples_dir / "fangraphs-pitchers.csv"),
                    "--idmap",
                    str(examples_dir / "player-id-map.csv"),
                    "--outdir",
                    str(outdir),
                    "--outname",
                    "example-output.json",
                    "--output-issues",
                    "all",
                ]
            )

            self.assertEqual(exit_code, 0)
            self.assertEqual(
                json.loads((outdir / "example-output.json").read_text(encoding="utf-8")),
                json.loads((examples_dir / "expected-output.json").read_text(encoding="utf-8")),
            )

            nomatch_path = next(outdir.glob("nomatch-*.csv"))
            incomplete_path = next(outdir.glob("incomplete-*.csv"))

            self.assertEqual(
                nomatch_path.read_text(encoding="utf-8").strip(),
                (examples_dir / "expected-nomatch.csv").read_text(encoding="utf-8").strip(),
            )
            self.assertEqual(
                incomplete_path.read_text(encoding="utf-8").strip(),
                (examples_dir / "expected-incomplete.csv").read_text(encoding="utf-8").strip(),
            )


if __name__ == "__main__":
    unittest.main()
