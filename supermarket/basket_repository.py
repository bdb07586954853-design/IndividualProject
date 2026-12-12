from collections import Counter
from datetime import date

import pandas as pd

from supermarket.data_cleaner import MAX_MEMBER_NUMBER, normalise_item_name
from supermarket.data_loader import REQUIRED_COLUMNS
from supermarket.database import DatabaseManager


BASKET_FIELDS = """
    SELECT t.transaction_id, t.basket_id, t.member_number, t.purchase_date,
           COALESCE(SUM(bi.quantity), 0) AS basket_size
    FROM transactions AS t
    LEFT JOIN basket_items AS bi ON bi.transaction_id = t.transaction_id
"""
HAS_DATA = """
    SELECT EXISTS(SELECT 1 FROM members)
        OR EXISTS(SELECT 1 FROM items)
        OR EXISTS(SELECT 1 FROM transactions)
"""


def validate_iso_date(value: str) -> str:
    try:
        if date.fromisoformat(value).isoformat() == value:
            return value
    except (TypeError, ValueError):
        pass
    raise ValueError("Enter a valid date in YYYY-MM-DD format.")


def select_baskets_sql(
    *, member_number=None, item_description=None, purchase_date=None,
    start_date=None, end_date=None, min_size=None, max_size=None,
):
    if start_date is not None and end_date is not None:
        if validate_iso_date(start_date) > validate_iso_date(end_date):
            raise ValueError("The start date must be on or before the end date.")
    for size in (min_size, max_size):
        if size is not None and (type(size) is not int or not 0 <= size <= MAX_MEMBER_NUMBER):
            raise ValueError("Basket size must be a non-negative integer within the SQLite integer range.")
    if min_size is not None and max_size is not None and min_size > max_size:
        raise ValueError("The minimum basket size must not exceed the maximum.")

    conditions = []
    parameters = []
    if member_number is not None:
        if type(member_number) is not int or not 0 < member_number <= MAX_MEMBER_NUMBER:
            raise ValueError("Member number must be a positive integer within the SQLite integer range.")
        conditions.append("t.member_number = ?")
        parameters.append(member_number)
    for day, condition in (
        (purchase_date, "t.purchase_date = ?"),
        (start_date, "t.purchase_date >= ?"),
        (end_date, "t.purchase_date <= ?"),
    ):
        if day is not None:
            conditions.append(condition)
            parameters.append(validate_iso_date(day))
    if item_description is not None:
        # Product filters match whole baskets. / 商品筛选匹配整个购物篮。
        conditions.append("""
            EXISTS (
                SELECT 1 FROM basket_items AS matched
                JOIN items AS i ON i.item_id = matched.item_id
                WHERE matched.transaction_id = t.transaction_id AND i.description = ?
            )
        """)
        parameters.append(normalise_item_name(item_description))

    sql = BASKET_FIELDS
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " GROUP BY t.transaction_id"
    sizes = []
    for size, condition in ((min_size, "basket_size >= ?"), (max_size, "basket_size <= ?")):
        if size is not None:
            sizes.append(condition)
            parameters.append(size)
    if sizes:
        sql += " HAVING " + " AND ".join(sizes)
    return sql, parameters


class BasketRepository:
    def __init__(self, database: DatabaseManager):
        self.database = database

    def has_data(self) -> bool:
        with self.database.connect() as connection:
            return bool(connection.execute(HAS_DATA).fetchone()[0])

    def import_cleaned(self, cleaned: pd.DataFrame, *, replace: bool = False):
        if cleaned.empty:
            raise ValueError("The CSV contains no valid purchases.")

        counts = Counter(cleaned[list(REQUIRED_COLUMNS)].itertuples(index=False, name=None))
        members = dict.fromkeys(member for member, _, _ in counts)
        descriptions = dict.fromkeys(item for _, _, item in counts)
        baskets = dict.fromkeys((member, day) for member, day, _ in counts)
        with self.database.connect(write=True) as connection:
            if replace:
                connection.execute("DELETE FROM transactions")
                connection.execute("DELETE FROM items")
                connection.execute("DELETE FROM members")
            elif connection.execute(HAS_DATA).fetchone()[0]:
                raise ValueError("The database already has data. Choose replacement to reimport.")

            connection.executemany("INSERT INTO members VALUES (?)", [(member,) for member in members])
            connection.executemany(
                "INSERT INTO items (description) VALUES (?)", [(item,) for item in descriptions],
            )
            connection.executemany(
                "INSERT INTO transactions (member_number, purchase_date) VALUES (?, ?)", baskets,
            )
            item_ids = {
                row["description"]: row["item_id"]
                for row in connection.execute("SELECT description, item_id FROM items")
            }
            transaction_ids = {
                (row["member_number"], row["purchase_date"]): row["transaction_id"]
                for row in connection.execute("SELECT member_number, purchase_date, transaction_id FROM transactions")
            }
            connection.executemany(
                "INSERT INTO basket_items (transaction_id, item_id, quantity) VALUES (?, ?, ?)",
                [
                    (transaction_ids[member, day], item_ids[item], quantity)
                    for (member, day, item), quantity in counts.items()
                ],
            )

    def add_member(self, member_number: int):
        if type(member_number) is not int:
            raise ValueError("Member number must be an integer.")
        self._change("INSERT INTO members VALUES (?)", (member_number,))

    def list_members(self):
        return self._read("SELECT member_number FROM members ORDER BY member_number")

    def update_member(self, member_number: int, new_number: int):
        if type(new_number) is not int:
            raise ValueError("Member number must be an integer.")
        self._change(
            "UPDATE members SET member_number = ? WHERE member_number = ?", (new_number, member_number),
        )

    def delete_member(self, member_number: int):
        self._change("DELETE FROM members WHERE member_number = ?", (member_number,))

    def add_item(self, description: str) -> int:
        return self._change(
            "INSERT INTO items (description) VALUES (?)", (normalise_item_name(description),),
        )

    def list_items(self):
        return self._read("SELECT item_id, description FROM items ORDER BY description")

    def update_item(self, item_id: int, description: str):
        self._change(
            "UPDATE items SET description = ? WHERE item_id = ?",
            (normalise_item_name(description), item_id),
        )

    def delete_item(self, item_id: int):
        self._change("DELETE FROM items WHERE item_id = ?", (item_id,))

    def add_basket(self, member_number: int, purchase_date: str) -> str:
        return self._change("""
            INSERT INTO transactions (member_number, purchase_date) VALUES (?, ?)
            RETURNING basket_id
        """, (member_number, validate_iso_date(purchase_date)))

    def get_basket(self, basket_id: str):
        rows = self._read(
            BASKET_FIELDS + "WHERE t.basket_id = ? GROUP BY t.transaction_id", (basket_id,),
        )
        return rows[0] if rows else None

    def find_baskets(self, **filters):
        sql, parameters = select_baskets_sql(**filters)
        return self._read(sql + " ORDER BY t.purchase_date, t.member_number", parameters)

    def find_basket_items(self, **filters):
        selection, parameters = select_baskets_sql(**filters)
        return self._read(f"""
            WITH selected AS ({selection})
            SELECT s.basket_id, s.member_number, s.purchase_date, i.description, bi.quantity
            FROM selected AS s
            JOIN basket_items AS bi ON bi.transaction_id = s.transaction_id
            JOIN items AS i ON i.item_id = bi.item_id
            ORDER BY s.purchase_date, s.member_number, i.description
        """, parameters)

    def update_basket(self, basket_id: str, member_number: int, purchase_date: str) -> str:
        return self._change("""
            UPDATE transactions SET member_number = ?, purchase_date = ? WHERE basket_id = ?
            RETURNING basket_id
        """, (member_number, validate_iso_date(purchase_date), basket_id))

    def delete_basket(self, basket_id: str):
        self._change("DELETE FROM transactions WHERE basket_id = ?", (basket_id,))

    def add_basket_item(self, basket_id: str, item_id: int, quantity: int = 1):
        self._change("""
            INSERT INTO basket_items (transaction_id, item_id, quantity)
            SELECT transaction_id, ?, ? FROM transactions WHERE basket_id = ?
        """, (item_id, quantity, basket_id), check_total=True)

    def list_basket_items(self, basket_id: str):
        return self._read("""
            SELECT i.item_id, i.description, bi.quantity
            FROM basket_items AS bi
            JOIN items AS i ON i.item_id = bi.item_id
            JOIN transactions AS t ON t.transaction_id = bi.transaction_id
            WHERE t.basket_id = ?
            ORDER BY i.description
        """, (basket_id,))

    def update_basket_item(self, basket_id: str, item_id: int, quantity: int):
        self._change("""
            UPDATE basket_items SET quantity = ?
            WHERE item_id = ?
              AND transaction_id = (SELECT transaction_id FROM transactions WHERE basket_id = ?)
        """, (quantity, item_id, basket_id), check_total=True)

    def delete_basket_item(self, basket_id: str, item_id: int):
        self._change("""
            DELETE FROM basket_items
            WHERE item_id = ?
              AND transaction_id = (SELECT transaction_id FROM transactions WHERE basket_id = ?)
        """, (item_id, basket_id))

    def _change(self, sql, parameters, *, check_total=False):
        with self.database.connect(write=True) as connection:
            cursor = connection.execute(sql, parameters)
            returned = cursor.fetchall()
            if cursor.rowcount == 0:
                raise KeyError("The record does not exist.")
            if check_total:
                # Check for sum overflow before commit. / 提交前检查数量汇总是否溢出。
                connection.execute("SELECT SUM(quantity) FROM basket_items").fetchone()
            return returned[0][0] if returned else cursor.lastrowid

    def _read(self, sql, parameters=()):
        with self.database.connect() as connection:
            return [dict(row) for row in connection.execute(sql, parameters)]
