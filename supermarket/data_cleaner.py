from datetime import datetime
import re

import pandas as pd

from supermarket.data_loader import REQUIRED_COLUMNS


MAX_MEMBER_NUMBER = 2**63 - 1
CLEAN_COLUMNS = (*REQUIRED_COLUMNS, "Basket_id")
REJECTED_COLUMNS = ("Record_number", *REQUIRED_COLUMNS, "Reason")


def normalise_item_name(value: str) -> str:
    return " ".join(value.lower().split())


class DataCleaner:
    def clean(self, data: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
        source = data[list(REQUIRED_COLUMNS)]
        clean_rows = []
        rejected_rows = []
        missing_values = dict.fromkeys(REQUIRED_COLUMNS, 0)
        invalid_members = 0
        invalid_dates = 0
        item_names_changed = 0
        item_name_variants = {}

        for record_number, raw_fields in enumerate(source.itertuples(index=False, name=None), start=1):
            fields = ["" if pd.isna(value) else str(value).strip() for value in raw_fields]
            member_text, date_text, item_text = fields
            reasons = []
            for name, value in zip(REQUIRED_COLUMNS, fields):
                if not value:
                    missing_values[name] += 1
                    reasons.append(f"Missing {name}")

            member = self._parse_member(member_text)
            if member_text and member is None:
                invalid_members += 1
                reasons.append("Invalid member number")
            purchase_date = self._parse_date(date_text)
            if date_text and purchase_date is None:
                invalid_dates += 1
                reasons.append("Invalid date (expected DD-MM-YYYY)")

            if reasons:
                rejected_rows.append((record_number, *raw_fields, ", ".join(reasons)))
                continue

            item = normalise_item_name(item_text)
            item_name_variants.setdefault(item, set()).add(raw_fields[2])
            if item != raw_fields[2]:
                item_names_changed += 1

            # Keep repeats because they may be separate purchases. / 重复行可能是多件购买，清洗时保留。
            basket_id = f"{member}_{purchase_date}"
            clean_rows.append((member, purchase_date, item, basket_id))

        cleaned = pd.DataFrame(clean_rows, columns=list(CLEAN_COLUMNS))
        cleaned = cleaned.astype(
            {"Member_number": "int64", "Date": "string", "itemDescription": "string", "Basket_id": "string"}
        )
        rejected = pd.DataFrame(rejected_rows, columns=list(REJECTED_COLUMNS))
        raw_counts = source.value_counts(dropna=False, sort=False)
        purchase_counts = cleaned[list(REQUIRED_COLUMNS)].value_counts(sort=False)
        summary = {
            "input_rows": len(source),
            "clean_rows": len(cleaned),
            "rejected_rows": len(rejected),
            "missing_values": missing_values,
            "invalid_member_rows": invalid_members,
            "invalid_date_rows": invalid_dates,
            "exact_duplicate_groups": int((raw_counts > 1).sum()),
            "additional_exact_duplicate_rows": len(source) - len(raw_counts),
            "repeated_purchase_groups": int((purchase_counts > 1).sum()),
            "additional_repeated_purchase_rows": len(cleaned) - len(purchase_counts),
            "item_names_changed": item_names_changed,
            "item_name_groups_merged": sum(len(labels) > 1 for labels in item_name_variants.values()),
            "unique_members": int(cleaned["Member_number"].nunique()),
            "unique_items": int(cleaned["itemDescription"].nunique()),
            "unique_baskets": int(cleaned["Basket_id"].nunique()),
        }
        return cleaned, rejected, summary

    def _parse_member(self, value: str) -> int | None:
        if not value.isascii() or not value.isdecimal():
            return None
        digits = value.lstrip("0")
        if not digits or len(digits) > 19:
            return None
        member = int(digits)
        if member > MAX_MEMBER_NUMBER:
            return None
        return member

    def _parse_date(self, value: str) -> str | None:
        if not re.fullmatch(r"[0-9]{2}-[0-9]{2}-[0-9]{4}", value):
            return None
        try:
            return datetime.strptime(value, "%d-%m-%Y").date().isoformat()
        except ValueError:
            return None
