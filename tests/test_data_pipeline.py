from hashlib import sha256
from pathlib import Path
import unittest

from supermarket.data_cleaner import DataCleaner
from supermarket.data_loader import DataLoader


class TestDataPipeline(unittest.TestCase):
    def test_coursework_csv(self):
        project = Path(__file__).resolve().parent.parent
        csv_path = project / "data" / "Supermarket_dataset_PAI.csv"
        original_digest = sha256(csv_path.read_bytes()).hexdigest()

        raw = DataLoader().load(csv_path)
        cleaned, rejected, summary = DataCleaner().clean(raw)

        self.assertEqual(len(raw), 38765)
        self.assertEqual(len(cleaned), 38765)
        self.assertTrue(rejected.empty)
        self.assertEqual(summary["unique_members"], 3898)
        self.assertEqual(summary["unique_items"], 167)
        self.assertEqual(summary["unique_baskets"], 14963)
        self.assertEqual(summary["exact_duplicate_groups"], 732)
        self.assertEqual(summary["additional_exact_duplicate_rows"], 759)
        self.assertEqual(summary["additional_repeated_purchase_rows"], 759)
        self.assertEqual(summary["item_names_changed"], 823)
        self.assertEqual(cleaned["Date"].min(), "2014-01-01")
        self.assertEqual(cleaned["Date"].max(), "2015-12-30")
        self.assertEqual(cleaned.iloc[0]["Basket_id"], "1808_2015-07-21")
        self.assertEqual(sha256(csv_path.read_bytes()).hexdigest(), original_digest)
