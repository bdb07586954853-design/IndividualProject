import unittest

import pandas as pd

from supermarket.data_cleaner import CLEAN_COLUMNS, DataCleaner
from supermarket.data_loader import REQUIRED_COLUMNS


class TestDataCleaner(unittest.TestCase):
    def setUp(self):
        self.cleaner = DataCleaner()

    def make_data(self, rows):
        return pd.DataFrame(rows, columns=list(REQUIRED_COLUMNS), dtype="string")

    def test_normalizes_items_dates_and_basket_ids_and_keeps_repeats(self):
        data = self.make_data([
            (" 0005 ", " 01-07-2015 ", " Whole  Milk "),
            ("5", "01-07-2015", "whole milk"),
            ("5", "01-07-2015", "whole milk"),
            ("5", "01-07-2015", "bread"),
            ("5", "02-07-2015", "bread"),
            ("6", "01-07-2015", "bread"),
        ])
        original = data.copy()

        cleaned, rejected, summary = self.cleaner.clean(data)

        pd.testing.assert_frame_equal(data, original)
        self.assertTrue(rejected.empty)
        self.assertEqual(tuple(cleaned.columns), CLEAN_COLUMNS)
        self.assertEqual(list(cleaned["Basket_id"]), [
            "5_2015-07-01", "5_2015-07-01", "5_2015-07-01", "5_2015-07-01",
            "5_2015-07-02", "6_2015-07-01",
        ])
        self.assertEqual(cleaned["itemDescription"].tolist(), ["whole milk"] * 3 + ["bread"] * 3)
        self.assertEqual(summary["exact_duplicate_groups"], 1)
        self.assertEqual(summary["additional_exact_duplicate_rows"], 1)
        self.assertEqual(summary["repeated_purchase_groups"], 1)
        self.assertEqual(summary["additional_repeated_purchase_rows"], 2)
        self.assertEqual(summary["item_names_changed"], 1)
        self.assertEqual(summary["item_name_groups_merged"], 1)
        self.assertEqual(summary["unique_baskets"], 3)

    def test_reports_multiple_reasons_and_keeps_original_rejected_values(self):
        data = self.make_data([
            ("5", "29-02-2024", "bread"),
            ("  ", "29-02-2023", pd.NA),
            ("3.5", "", "NA"),
            (pd.NA, "31-04-2015", "  "),
        ])
        data.index = [9, 50, 9, 61]

        cleaned, rejected, summary = self.cleaner.clean(data)

        self.assertEqual(cleaned["Date"].tolist(), ["2024-02-29"])
        self.assertEqual(rejected["Record_number"].tolist(), [2, 3, 4])
        self.assertEqual(rejected.iloc[0]["Member_number"], "  ")
        self.assertTrue(pd.isna(rejected.iloc[0]["itemDescription"]))
        self.assertEqual(
            rejected.iloc[0]["Reason"],
            "Missing Member_number, Missing itemDescription, Invalid date (expected DD-MM-YYYY)",
        )
        self.assertEqual(rejected.iloc[1]["Reason"], "Missing Date, Invalid member number")
        self.assertEqual(summary["missing_values"], {"Member_number": 2, "Date": 1, "itemDescription": 2})
        self.assertEqual(summary["invalid_member_rows"], 1)
        self.assertEqual(summary["invalid_date_rows"], 2)
        self.assertEqual(summary["rejected_rows"], 3)

    def test_checks_integer_limits_without_losing_precision(self):
        members = ["0", "-1", "1e2", "١٢", "1", "9223372036854775807", "9223372036854775808", "9" * 50]
        data = self.make_data([(member, "01-07-2015", "bread") for member in members])

        cleaned, rejected, summary = self.cleaner.clean(data)

        self.assertEqual(cleaned["Member_number"].tolist(), [1, 9223372036854775807])
        self.assertEqual(summary["invalid_member_rows"], 6)
        self.assertTrue((rejected["Reason"] == "Invalid member number").all())

    def test_dates_require_day_month_year_and_valid_calendar_days(self):
        dates = ["01-07-2015", "1-7-2015", "2015-07-01", "07/01/2015", "01-01-0001", "31-12-9999"]
        data = self.make_data([("5", day, "UHT-milk") for day in dates])

        cleaned, rejected, summary = self.cleaner.clean(data)

        self.assertEqual(cleaned["Date"].tolist(), ["2015-07-01", "0001-01-01", "9999-12-31"])
        self.assertEqual(cleaned["itemDescription"].tolist(), ["uht-milk"] * 3)
        self.assertEqual(rejected["Record_number"].tolist(), [2, 3, 4])
        self.assertEqual(summary["item_names_changed"], 3)

    def test_empty_and_all_rejected_inputs_return_empty_clean_frames(self):
        for rows in ([], [("", "", "")]):
            with self.subTest(rows=rows):
                cleaned, rejected, summary = self.cleaner.clean(self.make_data(rows))
                self.assertTrue(cleaned.empty)
                self.assertEqual(tuple(cleaned.columns), CLEAN_COLUMNS)
                self.assertEqual(len(rejected), len(rows))
                self.assertEqual(summary["clean_rows"], 0)
                self.assertEqual(summary["unique_baskets"], 0)
