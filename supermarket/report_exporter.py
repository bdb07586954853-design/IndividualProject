import csv
from io import StringIO
from pathlib import Path


BASKET_COLUMNS = ("basket_id", "member_number", "purchase_date", "basket_size")
DETAIL_COLUMNS = ("basket_id", "member_number", "purchase_date", "description", "quantity")


def _csv_bytes(columns, rows) -> bytes:
    text = StringIO(newline="")
    writer = csv.writer(text)
    writer.writerow(columns)
    for row in rows:
        # Keep uploaded labels literal in spreadsheets. / 在电子表格中按文本保留上传的名称。
        writer.writerow([
            "'" + value if isinstance(value, str) and (
                value.lstrip().startswith(("=", "+", "-", "@")) or value.startswith(("\t", "\r", "\n"))
            ) else value
            for value in row
        ])
    return text.getvalue().encode("utf-8-sig")


class ReportExporter:
    def __init__(self, output_dir: str | Path):
        self.output_dir = Path(output_dir)

    def filtered_csv(self, rows, *, details: bool = True) -> bytes:
        columns = DETAIL_COLUMNS if details else BASKET_COLUMNS
        return _csv_bytes(columns, ([row[field] for field in columns] for row in rows))

    def analysis_csv(self, report, detail_rows: int) -> bytes:
        summary_units = {
            "total_records": "purchased units",
            "unique_members": "members",
            "unique_items": "products",
            "baskets": "baskets",
            "average_basket_size": "units per basket",
            "min_basket_size": "units per basket",
            "max_basket_size": "units per basket",
        }
        rows = [
            ("summary", "", metric, value, summary_units[metric], "")
            for metric, value in report["summary"].items()
        ]
        rows.append(("summary", "", "detail_rows", detail_rows, "database rows", ""))
        for section, label_field in (
            ("most_purchased", "description"),
            ("least_purchased", "description"),
            ("active_members", "member_number"),
            ("basket_activity", "period"),
        ):
            for row in report[section]:
                label = row[label_field]
                rows.append((section, label, "purchases", row["purchases"], "purchased units", ""))
                rows.append((section, label, "basket_count", row["basket_count"], "baskets", ""))
        for row in report["basket_sizes"]:
            rows.append(("basket_sizes", row["basket_size"], "basket_count", row["basket_count"], "baskets", ""))
        for row in report["common_pairs"]:
            rows.append(("common_pairs", row["item_a"], "shared_baskets", row["shared_baskets"],
                         "shared baskets", row["item_b"]))
        return _csv_bytes(("section", "label", "metric", "value", "unit", "related_item"), rows)

    def save(self, filename: str, content: bytes) -> Path:
        if Path(filename).name != filename or filename in ("", ".", ".."):
            raise ValueError("Use a filename within the configured output folder.")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / filename
        path.write_bytes(content)
        return path
