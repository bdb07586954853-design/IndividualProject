from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from supermarket.data_loader import DataLoader, REQUIRED_COLUMNS


class TestDataLoader(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=".")
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "input.csv"
        self.loader = DataLoader()

    def write_csv(self, content, encoding="utf-8"):
        self.path.write_text(content, encoding=encoding)

    def test_reads_reordered_columns_and_preserves_field_text(self):
        self.write_csv(
            ' itemDescription ,Note,Date,Member_number\n'
            '"bread, rolls",x,01-07-2015,0005\n'
            '\n'
            'NA,y,, 5 \n',
            encoding="utf-8-sig",
        )

        data = self.loader.load(self.path)

        self.assertEqual(tuple(data.columns), REQUIRED_COLUMNS)
        self.assertEqual(
            list(data.itertuples(index=False, name=None)),
            [("0005", "01-07-2015", "bread, rolls"), (" 5 ", "", "NA")],
        )

    def test_empty_and_missing_header_columns(self):
        for content in ("", "Member_number,Date\n5,01-07-2015\n"):
            with self.subTest(content=content):
                self.write_csv(content)
                with self.assertRaisesRegex(ValueError, "Missing required columns: .*itemDescription"):
                    self.loader.load(self.path)

    def test_duplicate_column_names(self):
        self.write_csv("Member_number,Date,itemDescription, Date \n")
        with self.assertRaisesRegex(ValueError, "duplicate column names"):
            self.loader.load(self.path)

    def test_short_and_long_records_raise_an_error(self):
        for row in ("5,01-07-2015", "5,01-07-2015,bread,extra"):
            with self.subTest(row=row):
                self.write_csv(f"Member_number,Date,itemDescription\n{row}\n")
                with self.assertRaisesRegex(ValueError, "line 2"):
                    self.loader.load(self.path)

    def test_unclosed_quote_raises_an_error(self):
        self.write_csv('Member_number,Date,itemDescription\n5,01-07-2015,"bread\n')
        with self.assertRaisesRegex(ValueError, "Invalid CSV"):
            self.loader.load(self.path)

    def test_invalid_encoding_raises_an_error(self):
        self.path.write_bytes(b"Member_number,Date,itemDescription\n5,01-07-2015,\xff\n")
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            self.loader.load(self.path)

    def test_header_only_loads_an_empty_frame(self):
        self.write_csv("Member_number,Date,itemDescription\n")
        data = self.loader.load(self.path)
        self.assertTrue(data.empty)
        self.assertEqual(tuple(data.columns), REQUIRED_COLUMNS)

    def test_missing_file_raises_an_error(self):
        with self.assertRaises(FileNotFoundError):
            self.loader.load(self.path)
