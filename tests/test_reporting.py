import csv
from io import StringIO
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from supermarket.activity_logger import ActivityLogger
from supermarket.basket_analytics import BasketAnalytics
from supermarket.basket_repository import BasketRepository
from supermarket.config import load_config
from supermarket.data_cleaner import DataCleaner
from supermarket.data_loader import DataLoader
from supermarket.database import DatabaseManager
from supermarket.input_validation import parse_integer, validate_product_name
from supermarket.report_exporter import ReportExporter
from supermarket.visualisation import VisualisationService


CSV_TEXT = (
    "Member_number,Date,itemDescription\n"
    "5,01-07-2015,Milk\n"
    "5,01-07-2015,milk\n"
    "5,01-07-2015,bread\n"
    "6,20-08-2015,\"=some, product\"\n"
)
PNG_HEADER = b"\x89PNG\r\n\x1a\n"


def read_csv(content):
    return list(csv.DictReader(StringIO(content.decode("utf-8-sig"))))


class TestReporting(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(dir=".")
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        database = DatabaseManager(self.directory / "baskets.sqlite3")
        database.initialise()
        self.repo = BasketRepository(database)
        self.analytics = BasketAnalytics(database)
        cleaned, _, _ = DataCleaner().clean(DataLoader().load_bytes(CSV_TEXT.encode("utf-8-sig")))
        self.repo.import_cleaned(cleaned)
        self.exports = ReportExporter(self.directory / "output")

    def test_filtered_export_preserves_complete_baskets_and_quantities(self):
        basket_rows = self.repo.find_baskets(item_description="milk")
        detail_rows = self.repo.find_basket_items(item_description="milk")
        csv_rows = read_csv(self.exports.filtered_csv(detail_rows))
        self.assertEqual([(row["description"], row["quantity"]) for row in csv_rows],
                         [("bread", "1"), ("milk", "2")])
        self.assertEqual(read_csv(self.exports.filtered_csv(basket_rows, details=False))[0]["basket_size"], "3")

    def test_empty_and_spreadsheet_safe_csv(self):
        self.assertEqual(read_csv(self.exports.filtered_csv([])), [])
        self.assertIn(b"basket_id", self.exports.filtered_csv([]))
        rows = self.repo.find_basket_items(member_number=6)
        content = self.exports.filtered_csv(rows)
        self.assertEqual(read_csv(content)[0]["description"], "'=some, product")
        self.assertEqual(self.exports.save("filtered.csv", content).read_bytes(), content)
        with self.assertRaises(ValueError):
            self.exports.save("../outside.csv", content)

    def test_analysis_csv_distinguishes_volume_lines_and_shared_baskets(self):
        report = self.analytics.report()
        self.assertTrue(self.repo.has_data())
        rows = read_csv(self.exports.analysis_csv(report, self.analytics.detail_count()))
        summary = {row["metric"]: (row["value"], row["unit"]) for row in rows if row["section"] == "summary"}
        self.assertEqual(summary["total_records"], ("4", "purchased units"))
        self.assertEqual(summary["detail_rows"], ("3", "database rows"))
        pair = next(row for row in rows if row["section"] == "common_pairs")
        self.assertEqual((pair["label"], pair["related_item"], pair["value"], pair["unit"]),
                         ("bread", "milk", "1", "shared baskets"))

    def test_overflowing_quantity_changes_roll_back(self):
        bread = next(row["item_id"] for row in self.repo.list_items() if row["description"] == "bread")
        with self.assertRaisesRegex(sqlite3.OperationalError, "integer overflow"):
            self.repo.update_basket_item("5_2015-07-01", bread, 2**63 - 1)
        with self.assertRaisesRegex(sqlite3.OperationalError, "integer overflow"):
            self.repo.add_basket_item("6_2015-08-20", bread, 2**63 - 1)
        self.assertEqual(self.analytics.summary()["total_records"], 4)
        self.assertEqual(self.analytics.detail_count(), 3)

    def test_invalid_member_types_cannot_create_an_automatic_number(self):
        for wrong in (None, False, "123.0"):
            with self.subTest(value=wrong):
                with self.assertRaisesRegex(ValueError, "Member number"):
                    self.repo.add_member(wrong)
        self.assertEqual(self.repo.list_members(), [{"member_number": 5}, {"member_number": 6}])

    def test_five_database_charts_render_as_png(self):
        report = self.analytics.report()
        service = VisualisationService()
        figures = [
            service.top_items(report["most_purchased"]),
            service.top_members(report["active_members"]),
            service.activity(report["basket_activity"]),
            service.basket_sizes(report["basket_sizes"]),
            service.cooccurrence_graph(report["common_pairs"]),
        ]
        self.assertEqual([figure.axes[0].get_title() for figure in figures], [
            "Top 10 Most Frequently Purchased Items", "Top 10 Most Active Members", "Monthly Basket Activity",
            "Basket Size Distribution", "Item Co-occurrence Graph",
        ])
        self.assertEqual(figures[0].axes[0].patches[0].get_width(), 2)
        self.assertEqual(list(figures[2].axes[0].lines[0].get_ydata()), [1, 1])
        self.assertEqual([bar.get_height() for bar in figures[3].axes[0].patches], [1, 1])
        self.assertIn("shared baskets", figures[-1].axes[0].get_xlabel())
        for position, figure in enumerate(figures):
            with self.subTest(chart=figure.axes[0].get_title()):
                path = self.directory / "png" / f"{position}.png"
                service.save_png(figure, path)
                self.assertEqual(path.read_bytes()[:8], PNG_HEADER)
                self.assertGreater(path.stat().st_size, 1000)

    def test_empty_charts_and_focused_graph(self):
        service = VisualisationService()
        empty = self.analytics.report(member_number=50)
        for figure in (service.top_items(empty["most_purchased"]), service.activity(empty["basket_activity"]),
                       service.basket_sizes(empty["basket_sizes"]), service.cooccurrence_graph(empty["common_pairs"])):
            with self.subTest(chart=figure.axes[0].get_title()):
                self.assertIn("selection", figure.axes[0].texts[0].get_text())
                self.assertTrue(service.png_bytes(figure).startswith(PNG_HEADER))
        report = self.analytics.report(recommend="milk")
        focused = service.cooccurrence_graph(report["recommendations"], focus="milk")
        self.assertEqual(len(focused.axes[0].lines), 1)
        self.assertIn("milk", [text.get_text() for text in focused.axes[0].texts])


class TestApplicationSettings(unittest.TestCase):
    def test_csv_upload_checks_encoding_header_and_row_width(self):
        loader = DataLoader()
        self.assertEqual(len(loader.load_bytes(CSV_TEXT.encode("utf-8-sig"))), 4)
        for content, error in ((b"wrong,Date,itemDescription\n", "Missing required columns"),
                               (b"Member_number,Date,itemDescription\n5,01-07-2015\n", "fields"),
                               (b"Member_number,Date,itemDescription\n5,01-07-2015,\xff\n", "UTF-8")):
            with self.subTest(content=content):
                with self.assertRaisesRegex(ValueError, error):
                    loader.load_bytes(content)

    def test_settings_use_paths_relative_to_configuration(self):
        with TemporaryDirectory(dir=".") as temporary:
            path = Path(temporary).resolve() / "settings.toml"
            settings = (
                '[paths]\ndataset = "data/source.csv"\ndatabase = "data/store.sqlite3"\noutput = "results"\n'
                '[defaults]\ntop_k = 3\npreview_rows = 12\n'
            )
            path.write_text(settings, encoding="utf-8")
            config = load_config(path)
            self.assertEqual(config.dataset_path, path.parent / "data/source.csv")
            self.assertEqual(config.output_dir, path.parent / "results")
            self.assertEqual((config.top_k, config.preview_rows), (3, 12))
            path.write_text(settings.replace("top_k = 3", "top_k = 0"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "positive integers"):
                load_config(path)
            path.write_text(settings.replace("data/store.sqlite3", "data/source.csv"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "separate files"):
                load_config(path)

    def test_member_size_quantity_and_product_input_validation(self):
        self.assertEqual(parse_integer(" 00012 ", "Member number"), 12)
        self.assertEqual(parse_integer("0", "Basket size", minimum=0), 0)
        self.assertEqual(validate_product_name("  Whole  MILK "), "whole milk")
        for value in ("0", "-2", "3.5", "+3", "١", "9223372036854775808", "9" * 5000):
            with self.subTest(value=value[:40]):
                with self.assertRaisesRegex(ValueError, "positive integer"):
                    parse_integer(value, "Quantity")
        for value in ("", " \t", "item\0"):
            with self.assertRaisesRegex(ValueError, "valid product"):
                validate_product_name(value)

    def test_logs_capture_action_and_outcome_and_can_be_read(self):
        with TemporaryDirectory(dir=".") as temporary:
            activity = ActivityLogger(Path(temporary) / "logs" / "activity.log")
            self.assertEqual(activity.recent(), [])
            activity.record("import", "csv_preview")
            activity.record("update", "basket_item", "failed")
            activity.record("export", "chart_png")
            lines = activity.recent()
            self.assertEqual(len(lines), 3)
            self.assertTrue(lines[0].endswith("INFO import csv_preview success"))
            self.assertTrue(lines[1].endswith("WARNING update basket_item failed"))
            self.assertEqual(activity.recent(1), lines[-1:])
