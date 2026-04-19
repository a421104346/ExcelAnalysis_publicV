"""
Statistics page - combined mortgage and contract distribution charts.
"""
import streamlit as st
import pandas as pd
from utils.ui_utils import setup_page, render_footer
from utils.chart_components import render_distribution_chart
from utils.database import get_period_range, get_work_records, init_db

setup_page()
init_db()

st.title("📊 Statistics")
st.caption("This page reads confirmed work records and uses the selected attribution month as the reporting basis.")

all_records = get_work_records({"status": "confirmed"})
record_years = sorted(
    {
        int(record["record_date"][:4])
        for record in all_records
        if record.get("record_date") and len(str(record["record_date"])) >= 4
    },
    reverse=True,
)
current_year = pd.Timestamp.today().year
if current_year not in record_years:
    record_years.insert(0, current_year)

filter_col1, filter_col2 = st.columns(2)
with filter_col1:
    selected_year = st.selectbox(
        "Year",
        options=record_years,
        index=0,
    )
with filter_col2:
    default_month = pd.Timestamp.today().month
    selected_month = st.selectbox(
        "Month",
        options=list(range(1, 13)),
        index=max(0, min(11, default_month - 1)),
        format_func=lambda value: f"{value:02d}",
    )

period_label, _, _ = get_period_range("month", selected_year, selected_month)
month_records = get_work_records(
    {
        "status": "confirmed",
        "report_period_type": "month",
        "report_year": selected_year,
        "report_period_value": selected_month,
    }
)

if not month_records:
    st.info(f"No confirmed work records for {period_label}.")
else:
    df = pd.DataFrame(month_records)
    total_records = len(df)
    mortgage_total = int((df["record_type"] == "mortgage").sum())
    contract_total = int((df["has_contract_fee"] == 1).sum())
    summary_col1, summary_col2, summary_col3 = st.columns(3)
    summary_col1.metric("Confirmed Records", total_records)
    summary_col2.metric("Mortgage Count", mortgage_total)
    summary_col3.metric("Contract Count", contract_total)

    tab_mortgage, tab_contract = st.tabs(["🏠 Mortgage Distribution", "📄 Contract Distribution"])

    with tab_mortgage:
        mortgage_df = df[df["record_type"] == "mortgage"].copy()
        mortgage_sources = [(period_label, mortgage_df)]
        render_distribution_chart(mortgage_sources, "employee_name")

    with tab_contract:
        contract_df = df[df["has_contract_fee"] == 1].copy()
        contract_sources = [(period_label, contract_df)]
        render_distribution_chart(contract_sources, "employee_name")

render_footer()
