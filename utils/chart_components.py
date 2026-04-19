"""
Reusable chart and data display components.
"""
import pandas as pd
import streamlit as st
import plotly.express as px
from typing import List, Tuple
from utils.data_utils import safe_display_df
from utils.export_handler import ExportHandler


def render_quarter_tabs(
    quarters: List[pd.DataFrame],
    quarter_col: str,
    export_prefix: str = "monthly_data"
):
    """
    Show month-split data in tabs and provide bulk export.

    Args:
        quarters: Monthly DataFrame list
        quarter_col: Column used for the starting marker
        export_prefix: Prefix for bulk export filename
    """
    tab_titles = [f"Month {i+1}" for i in range(len(quarters))]
    tabs = st.tabs(tab_titles)

    for i, tab in enumerate(tabs):
        with tab:
            quarter_df = quarters[i]
            first_val = str(quarter_df.iloc[0][quarter_col]) if not quarter_df.empty else ""
            st.caption(f"📊 {len(quarter_df)} rows | 📌 Start marker: {first_val}")
            st.dataframe(safe_display_df(quarter_df), width="stretch")

    if len(quarters) > 1:
        excel_data, excel_filename = ExportHandler.export_quarters_to_excel(
            quarters, export_prefix
        )
        st.download_button(
            label=f"📦 Export all {len(quarters)} months to Excel (multi-sheet)",
            data=excel_data,
            file_name=excel_filename,
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch"
        )


def render_quarter_comparison_chart(
    quarters: List[pd.DataFrame],
    stats_column: str
):
    """
    Render grouped bar chart for multi-month comparison.

    Args:
        quarters: Monthly DataFrame list
        stats_column: Column name used for counting
    """
    if len(quarters) < 2:
        return

    rows = []
    for i, q_df in enumerate(quarters):
        if q_df is not None and not q_df.empty and stats_column in q_df.columns:
            counts = q_df[stats_column].value_counts()
            for name, count in counts.items():
                rows.append({
                    'Name': str(name),
                    'Count': count,
                    'Month': f'Month {i+1}'
                })

    if not rows:
        return

    comparison_df = pd.DataFrame(rows)

    st.markdown("---")
    st.subheader("📊 Monthly Comparison")

    fig = px.bar(
        comparison_df,
        x='Name',
        y='Count',
        color='Month',
        barmode='group',
        labels={'Name': 'Name', 'Count': 'Count', 'Month': 'Month'}
    )
    fig.update_layout(xaxis_tickangle=0)
    st.plotly_chart(fig, width="stretch", key="quarter_comparison_chart")


def render_distribution_chart(
    data_sources: List[Tuple[str, pd.DataFrame]],
    stats_column: str
):
    """
    Show value distribution by tabs (table + bar chart).

    Args:
        data_sources: List of `(title, DataFrame)` tuples
        stats_column: Target column for distribution analysis
    """
    tabs = st.tabs([name for name, _ in data_sources])

    for tab, (name, source_df) in zip(tabs, data_sources):
        with tab:
            if source_df is not None and not source_df.empty:
                value_counts = source_df[stats_column].value_counts()

                if len(value_counts) == 0:
                    st.warning(f"Column '{stats_column}' has no data")
                else:
                    st.info(f"{name}: {len(value_counts)} unique values")

                    stats_df = pd.DataFrame({
                        'Name': value_counts.index,
                        'Count': value_counts.values
                    })

                    st.dataframe(safe_display_df(stats_df), width="stretch")

                    st.caption(f"📈 {name} - Distribution Chart")

                    fig = px.bar(
                        x=value_counts.index.astype(str),
                        y=value_counts.values,
                        labels={'x': 'Name', 'y': 'Count'}
                    )
                    fig.update_layout(xaxis_tickangle=0)
                    st.plotly_chart(fig, width="stretch", key=f"distribution_chart_{name}")

                    st.caption(
                        f"Total: {value_counts.sum()} rows | "
                        f"Max: {value_counts.max()} ({value_counts.idxmax()}) | "
                        f"Min: {value_counts.min()}"
                    )
            else:
                st.info("No data available")
