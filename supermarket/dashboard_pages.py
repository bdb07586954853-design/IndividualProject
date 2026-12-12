from hashlib import sha256

import streamlit as st

from supermarket.dashboard_common import (
    APP_ERRORS, audit, error_message, result_count, show_metrics, show_rows, submit_change,
)
from supermarket.data_cleaner import DataCleaner
from supermarket.data_loader import DataLoader
from supermarket.input_validation import parse_integer, validate_product_name
from supermarket.item_graph import build_item_graph


def dashboard_page(analytics, visuals, activity):
    summary = analytics.summary()
    show_metrics(summary, analytics.detail_count())
    audit(activity, "analysis", "dashboard")
    if summary["baskets"] == 0:
        st.info("Import a CSV or add a basket to see activity here.")
        return
    st.subheader("Purchase activity")
    left, right = st.columns(2)
    with left:
        st.pyplot(visuals.top_items(analytics.item_frequencies()), clear_figure=True)
    with right:
        st.pyplot(visuals.activity(analytics.activity_over_time()), clear_figure=True)


def import_page(repository, activity, config):
    source = st.radio("Data source", ("Coursework CSV", "Upload CSV"), horizontal=True)
    content = None
    if source == "Upload CSV":
        file = st.file_uploader("Choose a UTF-8 CSV file", type="csv")
        if file is None:
            return
        content = file.getvalue()
        source_key = (source, sha256(content).hexdigest())
    else:
        source_key = (source, config.dataset_path)
        st.caption(config.dataset_path.name)

    if st.button("Preview and clean", type="primary"):
        st.session_state.pop("import_preview", None)
        try:
            loader = DataLoader()
            raw = loader.load(config.dataset_path) if content is None else loader.load_bytes(content)
            cleaned, rejected, summary = DataCleaner().clean(raw)
        except APP_ERRORS as error:
            audit(activity, "import", "csv_preview", "failed")
            st.error(error_message(error))
            return
        audit(activity, "import", "csv_preview")
        revision = st.session_state.get("preview_revision", 0) + 1
        st.session_state["preview_revision"] = revision
        st.session_state["import_preview"] = (source_key, raw, cleaned, rejected, summary)

    preview = st.session_state.get("import_preview")
    if preview is None or preview[0] != source_key:
        return
    _, raw, cleaned, rejected, summary = preview
    labels = [
        ("Source rows", "input_rows"), ("Cleaned rows", "clean_rows"), ("Rejected rows", "rejected_rows"),
    ]
    for column, (label, key) in zip(st.columns(3), labels):
        column.metric(label, f"{summary[key]:,}", border=True)
    st.caption(f"Cleaned data contains {summary['unique_members']:,} members, {summary['unique_items']:,} products "
               f"and {summary['unique_baskets']:,} baskets.")
    st.dataframe([
        {"Check": "Missing member numbers", "Rows": summary["missing_values"]["Member_number"]},
        {"Check": "Missing dates", "Rows": summary["missing_values"]["Date"]},
        {"Check": "Missing products", "Rows": summary["missing_values"]["itemDescription"]},
        {"Check": "Invalid member numbers", "Rows": summary["invalid_member_rows"]},
        {"Check": "Invalid dates", "Rows": summary["invalid_date_rows"]},
        {"Check": "Source duplicate groups", "Rows": summary["exact_duplicate_groups"]},
        {"Check": "Additional source duplicate rows", "Rows": summary["additional_exact_duplicate_rows"]},
        {"Check": "Additional repeat purchases kept", "Rows": summary["additional_repeated_purchase_rows"]},
        {"Check": "Standardised product names", "Rows": summary["item_names_changed"]},
    ], hide_index=True, width="stretch")
    st.caption("Repeated member, date and product records contribute to purchased units. "
               "The database stores their total quantity in one basket item row.")
    raw_tab, cleaned_tab, rejected_tab = st.tabs(("Source preview", "Cleaned preview", "Rejected rows"))
    with raw_tab:
        show_rows(raw, config.preview_rows)
    with cleaned_tab:
        show_rows(cleaned, config.preview_rows)
    with rejected_tab:
        show_rows(rejected, config.preview_rows, "No rows were rejected.")

    if cleaned.empty:
        st.warning("This file contains no valid purchases to import.")
        return
    replacing = repository.has_data()
    if replacing:
        st.warning("This database already contains records. Importing will replace all current records, "
                   "including manual changes.")
    else:
        st.caption("The database is empty and ready for import.")
    with st.form(f"import_to_sqlite_{st.session_state['preview_revision']}", clear_on_submit=True):
        confirmed = st.checkbox("I confirm replacement of all database records.") if replacing else False
        submitted = st.form_submit_button("Import into SQLite", type="primary")
    if submitted:
        if replacing and not confirmed:
            st.warning("Confirm replacement before importing into this database.")
            return
        def import_cleaned():
            repository.import_cleaned(cleaned, replace=replacing and confirmed)
            # A new form starts with a fresh confirmation. / 新表单须重新确认后才能覆盖。
            st.session_state["preview_revision"] += 1

        submit_change(activity, "import", "replace_database" if replacing else "sqlite", import_cleaned,
                      "Cleaned purchases imported.")


def _search_inputs():
    with st.form("basket_search"):
        left, right = st.columns(2)
        member = left.text_input("Member number")
        item = right.text_input("Product name")
        start_date = left.text_input("Start date (YYYY-MM-DD)")
        end_date = right.text_input("End date (YYYY-MM-DD)")
        min_size = left.text_input("Minimum basket size")
        max_size = right.text_input("Maximum basket size")
        submitted = st.form_submit_button("Search baskets", type="primary")
    return submitted, member, item, start_date, end_date, min_size, max_size


def search_page(repository, exporter, activity, config):
    st.caption("A product filter matches full baskets. Results include every product in each matching basket.")
    submitted, member, item, start_date, end_date, min_size, max_size = _search_inputs()
    filters = st.session_state.get("search_filters")
    if not submitted and filters is None:
        return
    try:
        if submitted:
            filters = {
                "member_number": parse_integer(member, "Member number") if member.strip() else None,
                "item_description": validate_product_name(item) if item.strip() else None,
                "start_date": start_date.strip() or None,
                "end_date": end_date.strip() or None,
                "min_size": parse_integer(min_size, "Minimum basket size", minimum=0) if min_size.strip() else None,
                "max_size": parse_integer(max_size, "Maximum basket size", minimum=0) if max_size.strip() else None,
            }
        baskets = repository.find_baskets(**filters)
        items = repository.find_basket_items(**filters)
    except APP_ERRORS as error:
        audit(activity, "query", "basket_search", "failed")
        st.error(error_message(error))
        return
    if submitted:
        st.session_state["search_filters"] = filters
        audit(activity, "query", "basket_search")

    st.subheader(result_count(len(baskets), len(items)))
    basket_tab, item_tab = st.tabs(("Baskets", "Basket items"))
    for tab, rows, details, name in (
        (basket_tab, baskets, False, "filtered_baskets.csv"),
        (item_tab, items, True, "filtered_basket_items.csv"),
    ):
        with tab:
            show_rows(rows, config.preview_rows)
            if rows:
                st.download_button(
                    "Download basket items CSV" if details else "Download baskets CSV",
                    exporter.filtered_csv(rows, details=details), name, "text/csv",
                    on_click=audit, args=(activity, "export", "filtered_csv"),
                )


def analytics_page(analytics, visuals, activity, config):
    frequency = st.radio("Activity period", ("Monthly", "Daily"), horizontal=True)
    period = "month" if frequency == "Monthly" else "day"
    report = analytics.report(top_k=10, period=period)
    show_metrics(report["summary"], analytics.detail_count())
    audit(activity, "analysis", "basket_analytics")
    if not report["summary"]["baskets"]:
        st.info("There are no baskets to analyse.")
        return
    products, members, trends, sizes, pairs = st.tabs(
        ("Products", "Members", "Activity", "Basket sizes", "Common pairs"),
    )
    with products:
        st.pyplot(visuals.top_items(report["most_purchased"]), clear_figure=True)
        most, least = st.columns(2)
        with most:
            st.subheader("Most purchased")
            show_rows(report["most_purchased"], 10)
        with least:
            st.subheader("Least purchased")
            show_rows(report["least_purchased"], 10)
    with members:
        st.pyplot(visuals.top_members(report["active_members"]), clear_figure=True)
        show_rows(report["active_members"], 10)
    with trends:
        st.pyplot(visuals.activity(report["basket_activity"], period=period), clear_figure=True)
        show_rows(report["basket_activity"], config.preview_rows)
    with sizes:
        st.pyplot(visuals.basket_sizes(report["basket_sizes"]), clear_figure=True)
        st.caption(f"Smallest basket: {report['summary']['min_basket_size']} units. "
                   f"Largest basket: {report['summary']['max_basket_size']} units.")
        show_rows(report["basket_sizes"], config.preview_rows)
    with pairs:
        st.pyplot(visuals.cooccurrence_graph(report["common_pairs"]), clear_figure=True)
        show_rows(report["common_pairs"], 10, "No products were purchased together.")


def recommendation_page(repository, visuals, activity, config):
    st.caption("This rule-based ranking uses observed basket counts only. "
               "A product pair contributes one count per basket in which both products appear.")
    products = [row["description"] for row in repository.list_items()]
    if not products:
        st.info("Import or add products to get recommendations.")
        return
    left, right = st.columns(2)
    default_product = products.index("whole milk") if "whole milk" in products else 0
    item = left.selectbox("Product", products, index=default_product)
    maximum = max(1, len(products) - 1)
    top_k = right.number_input("Top-K results", min_value=1, max_value=maximum,
                               value=min(config.top_k, maximum), step=1)
    rows = build_item_graph(repository).recommend(item, top_k)
    audit(activity, "analysis", "item_recommendation")
    if not rows:
        st.info("No products were purchased in the same basket as this product.")
        return
    show_rows([{"rank": rank, **row} for rank, row in enumerate(rows, start=1)], len(rows))
    if len(rows) > 10:
        st.caption("The graph shows the first 10 related products.")
    st.pyplot(visuals.cooccurrence_graph(rows[:10], focus=item), clear_figure=True)


def reports_page(repository, analytics, visuals, exporter, activity):
    exports, logs = st.tabs(("Exports", "Activity log"))
    with exports:
        last_search = st.session_state.get("search_filters")
        scopes = ["All baskets"] if last_search is None else ["All baskets", "Last search"]
        scope = st.radio("Report scope", scopes, horizontal=True)
        filters = last_search if scope == "Last search" else {}
        report = analytics.report(**filters)
        detail_count = analytics.detail_count(**filters)
        st.caption(result_count(report["summary"]["baskets"], detail_count))
        left, right = st.columns(2)
        left.download_button("Download basket items CSV", exporter.filtered_csv(repository.find_basket_items(**filters)),
                             "basket_items.csv", "text/csv", on_click=audit,
                             args=(activity, "export", "filtered_csv"))
        right.download_button("Download analysis CSV", exporter.analysis_csv(report, detail_count),
                              "basket_analysis.csv", "text/csv", on_click=audit,
                              args=(activity, "export", "analysis_csv"))
        charts = {
            "Top 10 Most Frequently Purchased Items": ("top_items", visuals.top_items, "most_purchased"),
            "Top 10 Most Active Members": ("top_members", visuals.top_members, "active_members"),
            "Monthly Basket Activity": ("monthly_activity", visuals.activity, "basket_activity"),
            "Basket Size Distribution": ("basket_sizes", visuals.basket_sizes, "basket_sizes"),
            "Item Co-occurrence Graph": ("item_cooccurrence", visuals.cooccurrence_graph, "common_pairs"),
        }
        chart = st.selectbox("Chart", list(charts))
        filename, draw, section = charts[chart]
        figure = draw(report[section])
        png = visuals.png_bytes(figure)
        st.image(png)
        left, right = st.columns(2)
        left.download_button("Download chart PNG", png, filename + ".png", "image/png",
                             on_click=audit, args=(activity, "export", "chart_png"))
        if right.button("Save PNG to output folder"):
            submit_change(activity, "export", "chart_png", lambda: exporter.save(filename + ".png", png),
                          f"Saved {filename}.png to the configured output folder.")
    with logs:
        lines = activity.recent()
        if lines:
            st.code("\n".join(lines), language="text")
        else:
            st.info("No operations have been recorded yet.")
