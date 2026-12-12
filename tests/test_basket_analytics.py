from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from supermarket.basket_analytics import BasketAnalytics
from supermarket.basket_repository import BasketRepository
from supermarket.database import DatabaseManager
from supermarket.data_cleaner import DataCleaner
from supermarket.data_loader import REQUIRED_COLUMNS


class TestBasketAnalytics(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=".")
        self.addCleanup(tmp.cleanup)
        database = DatabaseManager(Path(tmp.name) / "analytics.sqlite3")
        database.initialise()
        self.repo = BasketRepository(database)
        self.analytics = BasketAnalytics(database)
        rows = [
            ("5", "01-07-2015", "bread"),
            ("5", "01-07-2015", "bread"),
            ("5", "01-07-2015", "milk"),
            ("5", "02-07-2015", "milk"),
            ("5", "02-07-2015", "apples"),
            ("7", "01-08-2015", "apples"),
            ("7", "01-08-2015", "milk"),
        ]
        data = pd.DataFrame(rows, columns=list(REQUIRED_COLUMNS))
        cleaned, _, _ = DataCleaner().clean(data)
        self.repo.import_cleaned(cleaned)
        self.repo.add_basket(7, "2015-08-02")
        self.repo.add_item("unused")
        self.repo.add_member(8)

    def test_summary_and_distribution_use_quantities_and_include_empty_baskets(self):
        self.assertEqual(self.analytics.summary(), {
            "baskets": 4, "unique_members": 2, "unique_items": 3, "total_records": 7,
            "average_basket_size": 1.75, "min_basket_size": 0, "max_basket_size": 3,
        })
        self.assertEqual(self.analytics.basket_size_distribution(), [
            {"basket_size": 0, "basket_count": 1},
            {"basket_size": 2, "basket_count": 2},
            {"basket_size": 3, "basket_count": 1},
        ])

    def test_item_and_member_rankings(self):
        self.assertEqual(self.analytics.item_frequencies(), [
            {"description": "milk", "purchases": 3, "basket_count": 3},
            {"description": "apples", "purchases": 2, "basket_count": 2},
            {"description": "bread", "purchases": 2, "basket_count": 1},
        ])
        self.assertEqual([r["description"] for r in self.analytics.item_frequencies(least_first=True)],
                         ["apples", "bread", "milk"])
        self.assertEqual(self.analytics.member_activity(), [
            {"member_number": 5, "purchases": 5, "basket_count": 2},
            {"member_number": 7, "purchases": 2, "basket_count": 2},
        ])

    def test_daily_and_monthly_activity(self):
        self.assertEqual(self.analytics.activity_over_time("day", member_number=5), [
            {"period": "2015-07-01", "basket_count": 1, "purchases": 3},
            {"period": "2015-07-02", "basket_count": 1, "purchases": 2},
        ])
        self.assertEqual(self.analytics.activity_over_time("month"), [
            {"period": "2015-07", "basket_count": 2, "purchases": 5},
            {"period": "2015-08", "basket_count": 2, "purchases": 2},
        ])
        with self.assertRaisesRegex(ValueError, "day or month"):
            self.analytics.activity_over_time("year")

    def test_combined_filters_keep_the_other_items_in_matching_baskets(self):
        filters = {
            "member_number": 5, "item_description": " MILK ", "start_date": "2015-07-01",
            "end_date": "2015-07-02", "min_size": 3, "max_size": 3,
        }
        self.assertEqual([r["basket_id"] for r in self.repo.find_baskets(**filters)], ["5_2015-07-01"])
        self.assertEqual([r["description"] for r in self.repo.find_basket_items(**filters)], ["bread", "milk"])
        self.assertEqual(self.analytics.summary(**filters)["total_records"], 3)
        self.assertEqual(self.analytics.summary(**filters)["unique_items"], 2)
        self.assertEqual(len(self.repo.find_baskets(purchase_date="2015-08-01")), 1)
        self.assertEqual(len(self.repo.find_baskets(max_size=0)), 1)
        self.assertEqual(len(self.repo.find_baskets(start_date="2015-07-02", end_date="2015-07-02")), 1)

    def test_empty_results_and_invalid_filters(self):
        search = {"item_description": "' OR 1 = 1"}
        self.assertEqual(self.repo.find_baskets(**search), [])
        self.assertEqual(self.analytics.item_frequencies(**search), [])
        self.assertTrue(all(value == 0 for value in self.analytics.summary(**search).values()))
        for filters in (
            {"start_date": "2015-08-01", "end_date": "2015-07-01"},
            {"min_size": 3, "max_size": 2},
            {"min_size": -1},
            {"purchase_date": "2015-02-29"},
        ):
            with self.subTest(filters=filters):
                with self.assertRaises(ValueError):
                    self.repo.find_baskets(**filters)

    def test_statistics_change_after_quantity_and_item_edits(self):
        bread = next(row["item_id"] for row in self.repo.list_items() if row["description"] == "bread")
        self.repo.update_basket_item("5_2015-07-01", bread, 5)
        self.assertEqual(self.analytics.summary()["total_records"], 10)
        self.assertEqual(self.analytics.item_frequencies()[0]["purchases"], 5)
        self.repo.delete_basket("5_2015-07-01")
        self.assertEqual(self.analytics.summary()["total_records"], 4)
        self.assertEqual(self.analytics.summary()["unique_items"], 2)
