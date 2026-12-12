from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

import pandas as pd

from supermarket.basket_repository import BasketRepository
from supermarket.data_cleaner import DataCleaner
from supermarket.data_loader import REQUIRED_COLUMNS
from supermarket.database import DatabaseManager


class TestBasketRepository(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=".")
        self.addCleanup(tmp.cleanup)
        self.database = DatabaseManager(Path(tmp.name) / "baskets.sqlite3")
        self.database.initialise()
        self.repo = BasketRepository(self.database)

    def cleaned_data(self, rows):
        source = pd.DataFrame(rows, columns=list(REQUIRED_COLUMNS))
        cleaned, _, _ = DataCleaner().clean(source)
        return cleaned

    def test_schema_creates_four_tables_and_required_indexes(self):
        self.database.initialise()
        with self.database.connect() as connection:
            tables = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            self.assertEqual({row[0] for row in tables}, {"members", "items", "transactions", "basket_items"})
            basket_indexes = connection.execute("PRAGMA index_list('transactions')").fetchall()
            item_indexes = connection.execute("PRAGMA index_list('basket_items')").fetchall()
            self.assertIn("idx_transactions_date", {row["name"] for row in basket_indexes})
            self.assertIn("idx_basket_items_item", {row["name"] for row in item_indexes})
            self.assertEqual(connection.execute("PRAGMA foreign_keys").fetchone()[0], 1)

    def test_import_groups_quantities_and_guards_against_running_twice(self):
        cleaned = self.cleaned_data([
            ("5", "01-07-2015", " Bread "),
            ("5", "01-07-2015", "bread"),
            ("5", "02-07-2015", "bread"),
            ("7", "01-07-2015", "milk"),
        ])
        self.repo.import_cleaned(cleaned)
        with self.assertRaisesRegex(ValueError, "already has data"):
            self.repo.import_cleaned(cleaned)
        self.assertEqual(self.repo.list_members(), [{"member_number": 5}, {"member_number": 7}])
        self.assertEqual(self.repo.get_basket("5_2015-07-01")["basket_size"], 2)
        self.assertEqual(self.repo.list_basket_items("5_2015-07-02")[0]["quantity"], 1)

        self.repo.import_cleaned(cleaned.iloc[-1:], replace=True)
        self.assertIsNone(self.repo.get_basket("5_2015-07-01"))
        self.assertEqual(self.repo.list_members(), [{"member_number": 7}])

    def test_empty_and_failed_replacement_preserve_the_existing_data(self):
        cleaned = self.cleaned_data([("5", "01-07-2015", "bread")])
        self.repo.import_cleaned(cleaned)
        with self.assertRaisesRegex(ValueError, "no valid purchases"):
            self.repo.import_cleaned(cleaned.iloc[:0], replace=True)
        invalid = cleaned.assign(Date="2015-02-29")
        with self.assertRaises(sqlite3.IntegrityError):
            self.repo.import_cleaned(invalid, replace=True)
        self.assertEqual(self.repo.get_basket("5_2015-07-01")["basket_size"], 1)
        self.assertEqual(self.repo.list_basket_items("5_2015-07-01")[0]["description"], "bread")

    def test_member_item_basket_and_line_crud(self):
        self.repo.add_member(5)
        self.repo.add_member(6)
        item_id = self.repo.add_item(" Whole  Milk ")
        self.assertEqual(self.repo.list_items(), [{"item_id": item_id, "description": "whole milk"}])
        basket_id = self.repo.add_basket(5, "2024-02-29")
        stable_id = self.repo.get_basket(basket_id)["transaction_id"]
        self.repo.add_basket_item(basket_id, item_id)
        self.repo.update_basket_item(basket_id, item_id, 3)
        self.repo.update_item(item_id, "UHT-Milk")
        self.repo.update_member(5, 50)
        self.assertIsNone(self.repo.get_basket(basket_id))
        basket_id = self.repo.update_basket("50_2024-02-29", 6, "2024-03-01")
        self.assertEqual(basket_id, "6_2024-03-01")
        self.assertEqual(self.repo.get_basket(basket_id)["transaction_id"], stable_id)
        self.assertEqual(self.repo.get_basket(basket_id)["basket_size"], 3)
        self.assertEqual(self.repo.list_basket_items(basket_id), [
            {"item_id": item_id, "description": "uht-milk", "quantity": 3},
        ])
        self.repo.delete_basket_item(basket_id, item_id)
        self.assertEqual(self.repo.get_basket(basket_id)["basket_size"], 0)
        self.repo.add_basket_item(basket_id, item_id)
        self.repo.delete_basket(basket_id)
        self.repo.delete_item(item_id)
        self.repo.delete_member(50)
        self.repo.delete_member(6)
        self.assertEqual(self.repo.list_items(), [])
        self.assertEqual(self.repo.list_members(), [])

    def test_constraints_reject_invalid_writes_and_preserve_references(self):
        self.repo.add_member(5)
        first_basket = self.repo.add_basket(5, "2015-07-01")
        other_basket = self.repo.add_basket(5, "2015-07-02")
        item = self.repo.add_item("bread")
        self.repo.add_basket_item(first_basket, item)
        invalid_writes = [
            (self.repo.add_member, (0,)),
            (self.repo.add_item, ("  ",)),
            (self.repo.add_item, ("Bread",)),
            (self.repo.add_basket, (8, "2015-07-01")),
            (self.repo.add_basket, (5, "2015-07-01")),
            (self.repo.update_basket, (other_basket, 5, "2015-07-01")),
            (self.repo.add_basket_item, (first_basket, item)),
            (self.repo.add_basket_item, (other_basket, item + 1)),
            (self.repo.update_basket_item, (first_basket, item, 0)),
            (self.repo.update_basket_item, (first_basket, item, 1.5)),
            (self.repo.delete_member, (5,)),
            (self.repo.delete_item, (item,)),
        ]
        for operation, args in invalid_writes:
            with self.subTest(operation=operation.__name__, args=args):
                with self.assertRaises(sqlite3.IntegrityError):
                    operation(*args)
        with self.assertRaisesRegex(ValueError, "YYYY-MM-DD"):
            self.repo.add_basket(5, "2015-02-29")
        self.assertEqual(self.repo.get_basket(first_basket)["basket_size"], 1)

    def test_missing_records_and_literal_sql_punctuation(self):
        self.repo.add_member(5)
        basket = self.repo.add_basket(5, "2015-07-01")
        label = "baker's bread"
        item_id = self.repo.add_item(label)
        self.repo.add_basket_item(basket, item_id)
        self.assertEqual(self.repo.list_basket_items(basket)[0]["description"], label)
        self.assertIsNone(self.repo.get_basket(basket + "' OR 1 = 1"))
        with self.assertRaises(KeyError):
            self.repo.delete_basket("missing")
        with self.assertRaises(KeyError):
            self.repo.add_basket_item("missing", item_id)
        with self.assertRaises(KeyError):
            self.repo.update_basket_item(basket, item_id + 1, 2)
