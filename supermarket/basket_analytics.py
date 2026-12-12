from supermarket.basket_repository import BasketRepository, select_baskets_sql
from supermarket.database import DatabaseManager
from supermarket.item_graph import build_item_graph, validate_top_k


class BasketAnalytics:
    def __init__(self, database: DatabaseManager):
        self.database = database

    def summary(self, **filters):
        rows = self._query("""
            SELECT COUNT(*) AS baskets, COUNT(DISTINCT member_number) AS unique_members,
                   COALESCE(SUM(basket_size), 0) AS total_records,
                   COALESCE(AVG(basket_size), 0) AS average_basket_size,
                   COALESCE(MIN(basket_size), 0) AS min_basket_size,
                   COALESCE(MAX(basket_size), 0) AS max_basket_size,
                   (
                       SELECT COUNT(DISTINCT bi.item_id)
                       FROM selected AS b
                       JOIN basket_items AS bi ON bi.transaction_id = b.transaction_id
                   ) AS unique_items
            FROM selected
        """, filters)
        return rows[0]

    def detail_count(self, **filters) -> int:
        rows = self._query("""
            SELECT COUNT(*) AS detail_rows
            FROM selected AS s
            JOIN basket_items AS bi ON bi.transaction_id = s.transaction_id
        """, filters)
        return rows[0]["detail_rows"]

    def item_frequencies(self, *, least_first=False, **filters):
        direction = "ASC" if least_first else "DESC"
        return self._query(f"""
            SELECT i.description, SUM(bi.quantity) AS purchases, COUNT(*) AS basket_count
            FROM selected AS s
            JOIN basket_items AS bi ON bi.transaction_id = s.transaction_id
            JOIN items AS i ON i.item_id = bi.item_id
            GROUP BY i.item_id
            ORDER BY purchases {direction}, i.description ASC
        """, filters)

    def member_activity(self, **filters):
        return self._query("""
            SELECT member_number, COUNT(*) AS basket_count, SUM(basket_size) AS purchases
            FROM selected
            GROUP BY member_number
            ORDER BY purchases DESC, member_number ASC
        """, filters)

    def activity_over_time(self, period="month", **filters):
        if period not in ("day", "month"):
            raise ValueError("Choose day or month for the activity period.")
        period_sql = "purchase_date" if period == "day" else "substr(purchase_date, 1, 7)"
        return self._query(f"""
            SELECT {period_sql} AS period, COUNT(*) AS basket_count, SUM(basket_size) AS purchases
            FROM selected
            GROUP BY period
            ORDER BY period
        """, filters)

    def basket_size_distribution(self, **filters):
        return self._query("""
            SELECT basket_size, COUNT(*) AS basket_count
            FROM selected
            GROUP BY basket_size
            ORDER BY basket_size
        """, filters)

    def report(self, *, top_k=10, period="month", recommend=None, **filters):
        validate_top_k(top_k)
        graph = build_item_graph(BasketRepository(self.database), **filters)
        report = {
            "summary": self.summary(**filters),
            "most_purchased": self.item_frequencies(**filters)[:top_k],
            "least_purchased": self.item_frequencies(least_first=True, **filters)[:top_k],
            "active_members": self.member_activity(**filters)[:top_k],
            "basket_activity": self.activity_over_time(period, **filters),
            "basket_sizes": self.basket_size_distribution(**filters),
            "common_pairs": graph.common_pairs(top_k),
        }
        if recommend is not None:
            report["recommendations"] = graph.recommend(recommend, top_k)
        return report

    def _query(self, statement, filters):
        selection, parameters = select_baskets_sql(**filters)
        with self.database.connect() as connection:
            query = f"WITH selected AS ({selection}) {statement}"
            return [dict(row) for row in connection.execute(query, parameters)]
