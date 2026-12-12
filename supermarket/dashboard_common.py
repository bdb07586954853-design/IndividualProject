import sqlite3

import pandas as pd
import streamlit as st


APP_ERRORS = (ValueError, KeyError, OSError, sqlite3.Error, OverflowError)

LABELS = {
    "member_number": "Member number",
    "Member_number": "Member number",
    "description": "Product",
    "itemDescription": "Product",
    "Date": "Purchase date",
    "purchase_date": "Purchase date",
    "basket_id": "Basket ID",
    "Basket_id": "Basket ID",
    "basket_size": "Basket size (units)",
    "transaction_id": "Transaction ID",
    "quantity": "Purchased units",
    "purchases": "Purchased units",
    "item_id": "Product ID",
    "period": "Period",
    "basket_count": "Baskets",
    "item_a": "Product A",
    "item_b": "Product B",
    "shared_baskets": "Shared baskets",
    "Record_number": "Source record",
    "rank": "Rank",
}


def error_message(error):
    if isinstance(error, sqlite3.IntegrityError):
        if "UNIQUE" in str(error):
            return "A record with these values already exists."
        if "FOREIGN KEY" in str(error):
            return "The record is still in use, or a required related record is missing."
        return "The database rejected these values. Check the input and try again."
    if isinstance(error, sqlite3.Error):
        if "locked" in str(error).lower():
            return "The database is busy. Wait for the other operation to finish and retry."
        if "overflow" in str(error).lower():
            return "The total exceeds SQLite's integer range. Use smaller quantities."
        return "The database could not be accessed. Check the configured SQLite file."
    if isinstance(error, FileNotFoundError):
        return "A required file was not found. Check the dataset, database and output paths in config.toml."
    if isinstance(error, OSError):
        return "A file could not be read or saved. Check the configured paths and permissions."
    if isinstance(error, KeyError):
        return "The selected record no longer exists. Refresh the page and choose another record."
    if isinstance(error, OverflowError):
        return "This number is outside the SQLite integer range."
    return str(error)


def audit(activity, action, subject, outcome="success"):
    try:
        activity.record(action, subject, outcome)
    except OSError:
        st.warning("The activity log could not be written. Check the configured output folder.")


def submit_change(activity, action, subject, operation, success_message):
    try:
        operation()
    except APP_ERRORS as error:
        audit(activity, action, subject, "failed")
        st.error(error_message(error))
        return
    audit(activity, action, subject)
    st.session_state["notice"] = success_message
    st.rerun()


def show_rows(rows, limit, empty_message="No matching records."):
    frame = pd.DataFrame(rows)
    if frame.empty:
        st.info(empty_message)
        return
    if len(frame) > limit:
        st.caption(f"Showing the first {limit:,} of {len(frame):,} rows.")
    view = frame.head(limit).rename(columns=LABELS)
    if "Member number" in view:
        view["Member number"] = view["Member number"].astype(str)
    st.dataframe(view, hide_index=True, width="stretch")


def result_count(baskets, details):
    basket_label = "basket" if baskets == 1 else "baskets"
    detail_label = "row" if details == 1 else "rows"
    return f"{baskets:,} {basket_label} · {details:,} basket item {detail_label}"


def show_metrics(summary, detail_rows):
    groups = [
        [("Purchased units", summary["total_records"]), ("Basket item rows", detail_rows),
         ("Baskets", summary["baskets"])],
        [("Unique members", summary["unique_members"]), ("Unique products", summary["unique_items"]),
         ("Average basket size", f"{summary['average_basket_size']:.2f} units")],
    ]
    for group in groups:
        for column, (label, value) in zip(st.columns(3), group):
            column.metric(label, f"{value:,}" if isinstance(value, int) else value, border=True)
