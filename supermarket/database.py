from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3


class DatabaseManager:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    @contextmanager
    def connect(self, write: bool = False):
        with closing(sqlite3.connect(self.path)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            with connection:
                if write:
                    connection.execute("BEGIN IMMEDIATE")
                yield connection

    def initialise(self):
        schema = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
        with self.connect() as connection:
            connection.executescript(schema)
