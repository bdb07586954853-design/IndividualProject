from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from supermarket.database import DatabaseManager


PROJECT = Path(__file__).resolve().parent.parent


class TestApplication(unittest.TestCase):
    def run_app(self, *arguments):
        result = subprocess.run(
            [sys.executable, "-B", "-m", "supermarket", *map(str, arguments)],
            cwd=PROJECT, capture_output=True, text=True, check=True,
        )
        return json.loads(result.stdout)

    def test_import_and_analyse_original_csv_through_command_line(self):
        source = PROJECT / "data" / "Supermarket_dataset_PAI.csv"
        before = sha256(source.read_bytes()).hexdigest()
        with TemporaryDirectory(dir=PROJECT) as temp:
            path = Path(temp) / "application.sqlite3"
            imported = self.run_app("--import-db", path)
            report = self.run_app("--analyse-db", path, "--recommend", "whole milk", "--top-k", 3)
            filtered = self.run_app(
                "--analyse-db", path, "--member", 1808, "--item", "tropical fruit",
                "--start-date", "2015-07-01", "--end-date", "2015-07-31", "--min-size", 2,
                "--recommend", "tropical fruit",
            )
            with DatabaseManager(path).connect() as connection:
                details = connection.execute("SELECT COUNT(*), SUM(quantity) FROM basket_items").fetchone()
                self.assertEqual(tuple(details), (38006, 38765))
                self.assertEqual(connection.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(connection.execute("PRAGMA foreign_key_check").fetchall(), [])

        self.assertEqual(imported["clean_rows"], 38765)
        self.assertEqual(report["summary"]["total_records"], 38765)
        self.assertEqual(report["summary"]["baskets"], 14963)
        self.assertEqual(report["summary"]["unique_members"], 3898)
        self.assertEqual(report["summary"]["unique_items"], 167)
        self.assertEqual(report["summary"]["min_basket_size"], 2)
        self.assertEqual(report["summary"]["max_basket_size"], 11)
        self.assertEqual(report["most_purchased"][0]["purchases"], 2502)
        self.assertEqual(report["least_purchased"][0]["description"], "kitchen utensil")
        self.assertEqual(report["active_members"][0]["member_number"], 3180)
        self.assertEqual(report["common_pairs"][0], {
            "item_a": "other vegetables", "item_b": "whole milk", "shared_baskets": 222,
        })
        self.assertEqual(report["recommendations"], [
            {"description": "other vegetables", "shared_baskets": 222},
            {"description": "rolls/buns", "shared_baskets": 209},
            {"description": "soda", "shared_baskets": 174},
        ])
        self.assertEqual(filtered["summary"]["baskets"], 1)
        self.assertEqual(filtered["summary"]["total_records"], 3)
        self.assertEqual(filtered["recommendations"], [
            {"description": "candy", "shared_baskets": 1},
            {"description": "rolls/buns", "shared_baskets": 1},
        ])
        self.assertEqual(sha256(source.read_bytes()).hexdigest(), before)
