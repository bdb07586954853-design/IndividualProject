import streamlit as st

from supermarket.activity_logger import ActivityLogger
from supermarket.basket_analytics import BasketAnalytics
from supermarket.basket_repository import BasketRepository
from supermarket.config import PROJECT_ROOT, load_config
from supermarket.dashboard_common import APP_ERRORS, audit, error_message
from supermarket.dashboard_management import management_page
from supermarket.dashboard_pages import (
    analytics_page, dashboard_page, import_page, recommendation_page, reports_page, search_page,
)
from supermarket.database import DatabaseManager
from supermarket.report_exporter import ReportExporter
from supermarket.visualisation import VisualisationService


def main():
    st.set_page_config(page_title="Basket Analytics", layout="wide", initial_sidebar_state="expanded")
    st.html(PROJECT_ROOT / ".streamlit" / "theme.css")
    activity = None
    try:
        config = load_config()
        activity = ActivityLogger(config.output_dir / "activity.log")
        database = DatabaseManager(config.database_path)
        if not database.path.exists():
            database.path.parent.mkdir(parents=True, exist_ok=True)
            database.initialise()
        if "activity_started" not in st.session_state:
            audit(activity, "startup", "dashboard")
            st.session_state["activity_started"] = True

        repository = BasketRepository(database)
        analytics = BasketAnalytics(database)
        visuals = VisualisationService()
        exporter = ReportExporter(config.output_dir)
        pages = {
            "Dashboard": lambda: dashboard_page(analytics, visuals, activity),
            "Data Import and Cleaning": lambda: import_page(repository, activity, config),
            "Data Management": lambda: management_page(repository, activity, config),
            "Search and Filter": lambda: search_page(repository, exporter, activity, config),
            "Basket Analytics": lambda: analytics_page(analytics, visuals, activity, config),
            "Item Recommendation": lambda: recommendation_page(repository, visuals, activity, config),
            "Reports and Logs": lambda: reports_page(repository, analytics, visuals, exporter, activity),
        }
        st.sidebar.markdown("### Basket Analytics")
        page = st.sidebar.radio("Navigation", list(pages), label_visibility="collapsed")
        st.title(page)
        notice = st.session_state.pop("notice", None)
        if notice:
            st.success(notice)
        pages[page]()
    except APP_ERRORS as error:
        if activity is not None:
            audit(activity, "runtime", "dashboard", "failed")
        st.error(error_message(error))


if __name__ == "__main__":
    main()
