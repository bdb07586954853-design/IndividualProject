from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from supermarket.activity_logger import ActivityLogger
from supermarket.basket_repository import BasketRepository
from supermarket.data_cleaner import DataCleaner
from supermarket.data_loader import DataLoader
from supermarket.database import DatabaseManager


PROJECT = Path(__file__).resolve().parent.parent
SOURCE = (
    "Member_number,Date,itemDescription\n"
    "5,01-07-2015,milk\n"
    "5,01-07-2015,milk\n"
    "5,01-07-2015,bread\n"
    "7,01-08-2015,apple\n"
    "8,29-02-2015,tea\n"
)


class TestDashboard(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory(dir=PROJECT)
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        config = self.directory / "test.toml"
        config.write_text(
            '[paths]\ndataset = "source.csv"\ndatabase = "test.sqlite3"\noutput = "results"\n'
            '[defaults]\ntop_k = 3\npreview_rows = 10\n',
            encoding="utf-8",
        )
        self.source = self.directory / "source.csv"
        self.source.write_text(SOURCE, encoding="utf-8")
        override = patch.dict("os.environ", {"SUPERMARKET_CONFIG": str(config)})
        override.start()
        self.addCleanup(override.stop)
        self.database = DatabaseManager(self.directory / "test.sqlite3")
        self.repo = BasketRepository(self.database)

    def start_app(self, seed=True):
        if seed:
            self.database.initialise()
            cleaned, _, _ = DataCleaner().clean(DataLoader().load(self.source))
            self.repo.import_cleaned(cleaned)
        self.app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=20).run()
        self.assert_no_errors()

    def widget(self, kind, label):
        return next(widget for widget in self.app.get(kind) if widget.label == label)

    def page(self, name):
        self.app.sidebar.radio[0].set_value(name).run()
        self.assertEqual(self.app.title[0].value, name)
        self.assert_no_errors()

    def submit(self, label):
        self.widget("button", label).click().run()
        self.assertEqual(len(self.app.exception), 0)

    def type_text(self, label, value):
        self.widget("text_input", label).set_value(value)

    def select(self, label, value):
        self.widget("selectbox", label).select(value).run()

    def assert_no_errors(self):
        self.assertEqual([item.value for item in self.app.exception], [])
        self.assertEqual([item.value for item in self.app.error], [])

    def test_seven_pages_run_with_database_content(self):
        self.start_app()
        values = {item.label: item.value for item in self.app.metric}
        self.assertEqual(values["Purchased units"], "4")
        self.assertEqual(values["Basket item rows"], "3")
        self.assertEqual(values["Average basket size"], "2.00 units")
        for page in self.app.sidebar.radio[0].options:
            with self.subTest(page=page):
                self.page(page)

    def test_initial_import_and_repeat_requires_current_confirmation(self):
        self.start_app(seed=False)
        self.page("Data Import and Cleaning")
        self.submit("Preview and clean")
        self.assertEqual({item.label: item.value for item in self.app.metric},
                         {"Source rows": "5", "Cleaned rows": "4", "Rejected rows": "1"})
        self.submit("Import into SQLite")
        self.assertTrue(self.repo.has_data())
        self.repo.add_item("manual edit")

        self.submit("Import into SQLite")
        self.assertTrue(any("Confirm replacement" in warning.value for warning in self.app.warning))
        self.assertIn("manual edit", [item["description"] for item in self.repo.list_items()])

        self.widget("checkbox", "I confirm replacement of all database records.").check()
        self.submit("Import into SQLite")
        self.assert_no_errors()
        self.assertTrue(any("imported" in message.value for message in self.app.success))
        self.assertNotIn("manual edit", [item["description"] for item in self.repo.list_items()])
        self.assertEqual(self.repo.get_basket("5_2015-07-01")["basket_size"], 3)
        self.assertFalse(self.widget("checkbox", "I confirm replacement of all database records.").value)

    def test_member_validation_and_deletion_confirmation(self):
        self.start_app()
        self.page("Data Management")
        self.widget("radio", "Action").set_value("Create").run()
        self.type_text("Member number", "3.5")
        self.submit("Save member")
        self.assertIn("positive integer", self.app.error[0].value)
        self.type_text("Member number", "5010")
        self.submit("Save member")
        self.assert_no_errors()
        self.assertIn({"member_number": 5010}, self.repo.list_members())

        self.widget("radio", "Action").set_value("Delete").run()
        self.select("Current member number", 5010)
        self.submit("Delete record")
        self.assertTrue(any("Confirm deletion" in warning.value for warning in self.app.warning))
        self.assertIn({"member_number": 5010}, self.repo.list_members())
        self.widget("checkbox", "I confirm deletion of the selected record.").check()
        self.submit("Delete record")
        self.assert_no_errors()
        self.assertNotIn({"member_number": 5010}, self.repo.list_members())
        lines = ActivityLogger(self.directory / "results" / "activity.log").recent()
        self.assertTrue(any(line.endswith("create member failed") for line in lines))
        self.assertTrue(any(line.endswith("delete member success") for line in lines))
        self.assertTrue(all("5010" not in line for line in lines))

    def test_product_basket_and_basket_item_forms(self):
        self.start_app()
        self.page("Data Management")
        self.select("Record type", "Products")
        self.widget("radio", "Action").set_value("Create").run()
        self.type_text("Product name", "  Oat  Drink ")
        self.submit("Save product")
        self.assertIn("oat drink", [row["description"] for row in self.repo.list_items()])

        self.select("Record type", "Baskets")
        self.type_text("Purchase date (YYYY-MM-DD)", "2015-02-29")
        self.submit("Save basket")
        self.assertIn("YYYY-MM-DD", self.app.error[0].value)
        self.type_text("Purchase date (YYYY-MM-DD)", "2015-08-10")
        self.submit("Save basket")
        self.assertEqual(self.repo.get_basket("5_2015-08-10")["basket_size"], 0)

        self.select("Record type", "Basket items")
        self.select("Basket ID", "5_2015-08-10")
        self.select("Product", "oat drink")
        self.type_text("Quantity", "2")
        self.submit("Save basket item")
        self.assertEqual(self.repo.get_basket("5_2015-08-10")["basket_size"], 2)

    def test_statistic_and_recommendation_refresh_after_item_edit(self):
        self.start_app()
        self.page("Item Recommendation")
        self.select("Product", "milk")
        self.assertEqual(self.app.dataframe[0].value["Product"].tolist(), ["bread"])
        self.assertEqual(self.app.dataframe[0].value["Shared baskets"].tolist(), [1])

        self.page("Data Management")
        self.select("Record type", "Basket items")
        self.widget("radio", "Action").set_value("Update").run()
        self.select("Product", "milk")
        self.type_text("Quantity", "4")
        self.submit("Save basket item")
        self.page("Dashboard")
        self.assertEqual(self.widget("metric", "Purchased units").value, "6")
        self.page("Item Recommendation")
        self.select("Product", "milk")
        self.assertEqual(self.app.dataframe[0].value["Shared baskets"].tolist(), [1])

        self.page("Data Management")
        self.select("Record type", "Basket items")
        self.widget("radio", "Action").set_value("Delete").run()
        self.select("Product", "bread")
        self.widget("checkbox", "I confirm deletion of the selected record.").check()
        self.submit("Delete record")
        self.page("Item Recommendation")
        self.select("Product", "milk")
        self.assertTrue(any("same basket" in item.value for item in self.app.info))

    def test_filtered_results_invalid_input_empty_result_and_export(self):
        self.start_app()
        self.page("Search and Filter")
        self.type_text("Member number", "5")
        self.type_text("Product name", "MILK")
        self.type_text("Start date (YYYY-MM-DD)", "2015-07-01")
        self.type_text("Minimum basket size", "3")
        self.submit("Search baskets")
        self.assertEqual(self.app.dataframe[1].value["Product"].tolist(), ["bread", "milk"])
        self.page("Reports and Logs")
        self.widget("radio", "Report scope").set_value("Last search").run()
        self.submit("Save PNG to output folder")
        chart = self.directory / "results" / "top_items.png"
        self.assertTrue(chart.read_bytes().startswith(b"\x89PNG"))

        self.page("Search and Filter")
        self.type_text("End date (YYYY-MM-DD)", "2015-02-29")
        self.submit("Search baskets")
        self.assertIn("YYYY-MM-DD", self.app.error[0].value)
        self.type_text("End date (YYYY-MM-DD)", "")
        self.type_text("Product name", "unknown item")
        self.submit("Search baskets")
        self.assert_no_errors()
        self.assertTrue(any("0 baskets" in heading.value for heading in self.app.subheader))

    def test_database_error_is_readable(self):
        self.database.path.write_text("invalid database contents", encoding="utf-8")
        self.app = AppTest.from_file(str(PROJECT / "app.py"), default_timeout=20).run()
        self.assertEqual(len(self.app.exception), 0)
        self.assertIn("configured SQLite file", self.app.error[0].value)
