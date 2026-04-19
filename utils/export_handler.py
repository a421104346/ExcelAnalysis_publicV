"""
Export utilities for Excel/CSV/JSON downloads.
"""
import io
from datetime import datetime
from typing import Optional, Tuple

import pandas as pd
import streamlit as st


class ExportHandler:
    """Handle dataset exports in multiple formats."""

    @staticmethod
    def export_to_excel(
        df: pd.DataFrame,
        filename_prefix: str = "processed_data"
    ) -> Tuple[bytes, str]:
        """Export a DataFrame to Excel with a summary sheet."""
        output = io.BytesIO()

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="data")
            stats = ExportHandler._generate_statistics(df)
            stats.to_excel(writer, index=False, sheet_name="summary")

        output.seek(0)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{filename_prefix}_{timestamp}.xlsx"

        return output.getvalue(), filename

    @staticmethod
    def export_to_csv(
        df: pd.DataFrame,
        filename_prefix: str = "processed_data"
    ) -> Tuple[str, str]:
        """Export a DataFrame to CSV."""
        csv_data = df.to_csv(index=False, encoding="utf-8-sig")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{filename_prefix}_{timestamp}.csv"
        return csv_data, filename

    @staticmethod
    def export_to_json(
        df: pd.DataFrame,
        filename_prefix: str = "processed_data",
        orient: str = "records"
    ) -> Tuple[str, str]:
        """Export a DataFrame to JSON."""
        json_data = df.to_json(orient=orient, force_ascii=False, indent=2)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{filename_prefix}_{timestamp}.json"
        return json_data, filename

    @staticmethod
    def export_quarters_to_excel(
        quarters: list,
        filename_prefix: str = "monthly_data"
    ) -> Tuple[bytes, str]:
        """Export month-split DataFrames to a single multi-sheet Excel file."""
        output = io.BytesIO()

        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            for i, q_df in enumerate(quarters):
                q_df.to_excel(writer, index=False, sheet_name=f"month_{i+1}")

        output.seek(0)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{filename_prefix}_{timestamp}.xlsx"

        return output.getvalue(), filename

    @staticmethod
    def _generate_statistics(df: pd.DataFrame) -> pd.DataFrame:
        """Generate compact table-level statistics."""
        stats_dict = {
            "total_rows": [len(df)],
            "total_columns": [len(df.columns)],
            "missing_cells": [int(df.isnull().sum().sum())],
            "duplicate_rows": [int(df.duplicated().sum())],
        }
        return pd.DataFrame(stats_dict)

    @staticmethod
    def render_download_section(df: pd.DataFrame, file_name: Optional[str] = None):
        """Render shared download UI."""
        _ = file_name
        st.markdown("---")
        st.header("📥 Download Data")

        col_excel, col_csv, col_json = st.columns([1, 1, 1])

        with col_excel:
            excel_data, excel_filename = ExportHandler.export_to_excel(df)
            st.download_button(
                label="📊 Download Excel",
                data=excel_data,
                file_name=excel_filename,
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch",
            )

        with col_csv:
            csv_data, csv_filename = ExportHandler.export_to_csv(df)
            st.download_button(
                label="📄 Download CSV",
                data=csv_data.encode("utf-8-sig"),
                file_name=csv_filename,
                mime="text/csv",
                width="stretch",
            )

        with col_json:
            json_data, json_filename = ExportHandler.export_to_json(df)
            st.download_button(
                label="📋 Download JSON",
                data=json_data.encode("utf-8"),
                file_name=json_filename,
                mime="application/json",
                width="stretch",
            )
