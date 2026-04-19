"""
Deterministic data operations for legacy spreadsheet workflows.
"""
from typing import Optional, Tuple

import pandas as pd
import streamlit as st

from utils.chart_components import render_distribution_chart, render_quarter_comparison_chart, render_quarter_tabs
from utils.export_handler import ExportHandler
from utils.logger import get_logger

logger = get_logger()


class DataOperations:
    """Collection of reusable DataFrame operations."""

    @staticmethod
    def filter_by_not_null(
        df: pd.DataFrame, column_name: str
    ) -> Tuple[Optional[pd.DataFrame], str]:
        """Filter rows where the given column contains a non-empty value."""
        try:
            if column_name not in df.columns:
                return None, f"❌ Error: column not found: '{column_name}'"

            mask = df[column_name].notna() & (df[column_name].astype(str).str.strip() != "")
            result_df = df.loc[mask]
            if result_df.empty:
                return None, f"⚠️ Warning: no valid values in '{column_name}'"

            result_df = result_df.sort_index()
            logger.info("filter_by_not_null completed: %s, rows=%s", column_name, len(result_df))
            return result_df, f"✅ Filtered {len(result_df)} rows with non-empty '{column_name}'"
        except Exception as exc:
            logger.error("filter_by_not_null failed: %s", exc)
            return None, f"❌ Failed: {exc}"

    @staticmethod
    def filter_and_sort_by_column(
        df: pd.DataFrame, column_name: str, sort_ascending: bool = True
    ) -> Tuple[Optional[pd.DataFrame], str]:
        """Filter numeric rows in a column and sort by that column."""
        try:
            if column_name not in df.columns:
                return None, f"❌ Error: column not found: '{column_name}'"
            s = pd.to_numeric(df[column_name], errors="coerce")
            result_df = df[s.notna()].copy()
            if result_df.empty:
                return None, f"⚠️ Warning: no numeric values in '{column_name}'"
            result_df[column_name] = pd.to_numeric(result_df[column_name], errors="coerce")
            result_df = result_df.sort_values(by=column_name, ascending=sort_ascending)
            order = "ascending" if sort_ascending else "descending"
            logger.info("filter_and_sort_by_column completed: %s, rows=%s", column_name, len(result_df))
            return result_df, f"✅ Filtered {len(result_df)} rows and sorted '{column_name}' in {order} order"
        except Exception as exc:
            logger.error("filter_and_sort_by_column failed: %s", exc)
            return None, f"❌ Failed: {exc}"

    @staticmethod
    def remove_duplicates(df: pd.DataFrame, subset: Optional[list] = None) -> Tuple[pd.DataFrame, str]:
        """Drop duplicate rows."""
        try:
            before = len(df)
            result_df = df.drop_duplicates(subset=subset)
            removed = before - len(result_df)
            msg = f"✅ Removed {removed} duplicate rows" if removed else "ℹ️ No duplicates found"
            logger.info("remove_duplicates completed: removed=%s", removed)
            return result_df, msg
        except Exception as exc:
            logger.error("remove_duplicates failed: %s", exc)
            return df, f"❌ Failed: {exc}"

    @staticmethod
    def fill_missing_values(
        df: pd.DataFrame, fill_value: str = "", columns: Optional[list] = None
    ) -> Tuple[pd.DataFrame, str]:
        """Fill missing values in selected columns (or all columns)."""
        try:
            result_df = df.copy()
            target_cols = columns if columns else result_df.columns
            missing_count = int(result_df[target_cols].isna().sum().sum())
            result_df[target_cols] = result_df[target_cols].fillna(fill_value)
            logger.info("fill_missing_values completed: filled=%s", missing_count)
            return result_df, f"✅ Filled {missing_count} missing values with '{fill_value}'"
        except Exception as exc:
            logger.error("fill_missing_values failed: %s", exc)
            return df, f"❌ Failed: {exc}"

    @staticmethod
    def filter_by_condition(
        df: pd.DataFrame, column_name: str, operator: str, value
    ) -> Tuple[Optional[pd.DataFrame], str]:
        """Filter rows by a simple condition operator."""
        try:
            if column_name not in df.columns:
                return None, f"❌ Error: column not found: '{column_name}'"

            if operator == ">":
                result_df = df[df[column_name] > value]
            elif operator == "<":
                result_df = df[df[column_name] < value]
            elif operator == ">=":
                result_df = df[df[column_name] >= value]
            elif operator == "<=":
                result_df = df[df[column_name] <= value]
            elif operator == "==":
                result_df = df[df[column_name] == value]
            elif operator == "!=":
                result_df = df[df[column_name] != value]
            elif operator == "contains":
                result_df = df[df[column_name].astype(str).str.contains(str(value), na=False)]
            else:
                return None, f"❌ Unsupported operator: {operator}"

            logger.info("filter_by_condition completed: rows=%s", len(result_df))
            return result_df, f"✅ Filtered {len(result_df)} rows ({column_name} {operator} {value})"
        except Exception as exc:
            logger.error("filter_by_condition failed: %s", exc)
            return None, f"❌ Failed: {exc}"

    @staticmethod
    def get_statistics(df: pd.DataFrame, column_name: str) -> Tuple[Optional[pd.DataFrame], str]:
        """Generate numeric summary stats for one column."""
        try:
            if column_name not in df.columns:
                return None, f"❌ Error: column not found: '{column_name}'"
            s = pd.to_numeric(df[column_name], errors="coerce").dropna()
            if s.empty:
                return None, f"⚠️ No numeric data in '{column_name}'"
            result = pd.DataFrame(
                {
                    "metric": ["count", "mean", "std", "min", "p25", "median", "p75", "max"],
                    "value": [
                        s.count(),
                        s.mean(),
                        s.std(),
                        s.min(),
                        s.quantile(0.25),
                        s.median(),
                        s.quantile(0.75),
                        s.max(),
                    ],
                }
            )
            logger.info("get_statistics completed: %s", column_name)
            return result, f"✅ Statistics generated for '{column_name}'"
        except Exception as exc:
            logger.error("get_statistics failed: %s", exc)
            return None, f"❌ Failed: {exc}"

    @staticmethod
    def split_data_by_quarter(df: pd.DataFrame, column_name: str = "sequence_no") -> Tuple[list[pd.DataFrame], str]:
        """
        Split records into month-like groups based on rows starting with '1、'.
        Kept for backward compatibility with legacy spreadsheet patterns.
        """
        try:
            if column_name not in df.columns:
                return [], f"❌ Column not found: '{column_name}'"

            quarters = []
            current_rows = []
            for _, row in df.iterrows():
                value = str(row[column_name]).strip()
                if value.startswith("1、"):
                    if current_rows:
                        quarters.append(pd.DataFrame(current_rows))
                        current_rows = []
                    current_rows.append(row.to_dict())
                else:
                    current_rows.append(row.to_dict())
            if current_rows:
                quarters.append(pd.DataFrame(current_rows))
            return quarters, f"✅ Split into {len(quarters)} groups"
        except Exception as exc:
            logger.error("split_data_by_quarter failed: %s", exc)
            return [], f"❌ Failed: {exc}"

    @staticmethod
    def group_and_count(
        df: pd.DataFrame, group_column: str, filter_column: Optional[str] = None, filter_value: Optional[str] = None
    ) -> Tuple[Optional[pd.DataFrame], str]:
        """Group by one column and count rows, with optional filtering."""
        try:
            if group_column not in df.columns:
                return None, f"❌ Error: group column not found: '{group_column}'"

            data = df.copy()
            filter_msg = ""
            if filter_column:
                if filter_column not in data.columns:
                    return None, f"❌ Error: filter column not found: '{filter_column}'"
                data[filter_column] = data[filter_column].astype(str)
                if filter_value:
                    data = data[data[filter_column].str.contains(str(filter_value), na=False)]
                    filter_msg = f" (filtered '{filter_column}' contains '{filter_value}')"
                else:
                    data = data[data[filter_column].str.strip().ne("") & data[filter_column].str.lower().ne("no")]
                    filter_msg = f" (filtered valid values in '{filter_column}')"

            if data.empty:
                return None, f"⚠️ No data after filtering{filter_msg}"

            counts = data[group_column].value_counts()
            result = pd.DataFrame({"name": counts.index.astype(str), "count": counts.values})
            logger.info("group_and_count completed: rows=%s", len(result))
            return result, f"✅ Grouped {len(result)} people{filter_msg}, total {int(counts.sum())} records"
        except Exception as exc:
            logger.error("group_and_count failed: %s", exc)
            return None, f"❌ Failed: {exc}"


def render_data_operations_panel(df: pd.DataFrame):
    """Render legacy data operation panel."""
    st.subheader("🔧 Non-empty 'sequence_no_1' rows")
    target_column = "sequence_no_1"
    if target_column not in df.columns:
        st.error(f"❌ Column not found: '{target_column}'")
        st.caption("Available columns: " + ", ".join(df.columns.tolist()))
        return df

    result_df, message = DataOperations.filter_by_not_null(df, target_column)
    if result_df is None:
        st.warning(message)
        return df
    st.success(message)
    st.dataframe(result_df, width="stretch")

    st.subheader("📅 Month-style Splits")
    split_col = "sequence_no_2"
    if split_col in result_df.columns:
        quarters, split_msg = DataOperations.split_data_by_quarter(result_df, split_col)
        if quarters:
            st.success(split_msg)
            render_quarter_tabs(quarters, split_col, "mortgage_monthly_data")
            render_quarter_comparison_chart(quarters, "sign")
        else:
            st.info(f"No start marker ('1、') detected in '{split_col}'")
    else:
        st.warning(f"Missing '{split_col}', cannot split")

    st.subheader("📊 Sign Distribution")
    stats_column = "sign"
    if stats_column in result_df.columns:
        data_sources = [("Overall", result_df)]
        if split_col in result_df.columns:
            quarters, _ = DataOperations.split_data_by_quarter(result_df, split_col)
            for i, q_df in enumerate(quarters):
                data_sources.append((f"Month {i+1}", q_df))
        render_distribution_chart(data_sources, stats_column)
    else:
        st.info("No data")

    ExportHandler.render_download_section(result_df, "mortgage_data")
    return result_df
