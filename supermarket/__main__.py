import argparse
import json
from pathlib import Path
import sqlite3

from supermarket.basket_analytics import BasketAnalytics
from supermarket.basket_repository import BasketRepository
from supermarket.data_cleaner import DataCleaner
from supermarket.data_loader import DataLoader
from supermarket.database import DatabaseManager


DEFAULT_DATASET = Path(__file__).resolve().parent.parent / "data" / "Supermarket_dataset_PAI.csv"


def analyse(database, args):
    filters = {
        "member_number": args.member,
        "item_description": args.item,
        "purchase_date": args.date,
        "start_date": args.start_date,
        "end_date": args.end_date,
        "min_size": args.min_size,
        "max_size": args.max_size,
    }
    return BasketAnalytics(database).report(
        top_k=args.top_k, period=args.period, recommend=args.recommend, **filters,
    )


def main():
    parser = argparse.ArgumentParser(
        prog="python -m supermarket",
        description="Clean a supermarket CSV, import it into SQLite or analyse baskets.",
    )
    parser.add_argument("csv_path", nargs="?", type=Path, default=DEFAULT_DATASET)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--import-db", type=Path, metavar="PATH", help="Import cleaned purchases into SQLite.")
    mode.add_argument("--analyse-db", type=Path, metavar="PATH", help="Read basket statistics and item pairs.")
    parser.add_argument("--replace", action="store_true", help="Replace the contents of the import database.")
    parser.add_argument("--member", type=int, help="Filter analysis by member number.")
    parser.add_argument("--item", help="Filter analysis to baskets containing this item.")
    parser.add_argument("--date", help="Filter analysis by an exact date (YYYY-MM-DD).")
    parser.add_argument("--start-date", help="First date to include (YYYY-MM-DD).")
    parser.add_argument("--end-date", help="Last date to include (YYYY-MM-DD).")
    parser.add_argument("--min-size", type=int, help="Minimum basket size in units.")
    parser.add_argument("--max-size", type=int, help="Maximum basket size in units.")
    parser.add_argument("--period", choices=("day", "month"), default="month")
    parser.add_argument("--recommend", metavar="ITEM", help="Show related items in the selected baskets.")
    parser.add_argument("--top-k", type=int, default=5, help="Number of entries in each ranking.")
    args = parser.parse_args()

    if args.replace and args.import_db is None:
        parser.error("--replace requires --import-db.")
    if args.recommend is not None and args.analyse_db is None:
        parser.error("--recommend requires --analyse-db.")

    try:
        if args.analyse_db is not None:
            if not args.analyse_db.is_file():
                raise FileNotFoundError(f"Database file not found: {args.analyse_db}")
            summary = analyse(DatabaseManager(args.analyse_db), args)
        else:
            raw_data = DataLoader().load(args.csv_path)
            cleaned, _, summary = DataCleaner().clean(raw_data)
            if args.import_db is not None:
                database = DatabaseManager(args.import_db)
                database.initialise()
                BasketRepository(database).import_cleaned(cleaned, replace=args.replace)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))

    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
