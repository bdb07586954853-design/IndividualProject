import csv
from io import BytesIO, TextIOWrapper
from pathlib import Path

import pandas as pd


REQUIRED_COLUMNS = ("Member_number", "Date", "itemDescription")


class DataLoader:
    def load(self, file_path: str | Path) -> pd.DataFrame:
        path = Path(file_path)
        with path.open(encoding="utf-8-sig", newline="") as csv_file:
            return self._read(csv_file)

    def load_bytes(self, content: bytes) -> pd.DataFrame:
        with TextIOWrapper(BytesIO(content), encoding="utf-8-sig", newline="") as csv_file:
            return self._read(csv_file)

    def _read(self, csv_file) -> pd.DataFrame:
        reader = csv.reader(csv_file, strict=True)
        try:
            header = next(reader, [])
            columns = [column.strip() for column in header]
            missing_columns = [name for name in REQUIRED_COLUMNS if name not in columns]
            if missing_columns:
                raise ValueError("Missing required columns: " + ", ".join(missing_columns))
            if len(set(columns)) != len(columns):
                raise ValueError("CSV contains duplicate column names.")

            positions = [columns.index(name) for name in REQUIRED_COLUMNS]
            rows = []
            for row in reader:
                if not row:
                    continue
                if len(row) != len(columns):
                    raise ValueError(
                        f"CSV record ending on line {reader.line_num} has {len(row)} fields. "
                        f"Expected {len(columns)}."
                    )
                rows.append([row[position] for position in positions])
        except UnicodeDecodeError as error:
            raise ValueError("The CSV must use UTF-8 encoding.") from error
        except csv.Error as error:
            raise ValueError(f"Invalid CSV near line {reader.line_num}: {error}") from error

        return pd.DataFrame(rows, columns=list(REQUIRED_COLUMNS), dtype="string")
