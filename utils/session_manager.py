"""
Centralized Streamlit session-state manager.
"""
from typing import Optional

import pandas as pd
import streamlit as st


class SessionManager:
    """Manage app-level session state keys and history stacks."""

    DF_KEY = "df"
    MODIFIED_DF_KEY = "modified_df"
    FILE_NAME_KEY = "file_name"
    HISTORY_STACK_KEY = "history_stack"
    REDO_STACK_KEY = "redo_stack"

    @staticmethod
    def initialize():
        """Initialize all expected session keys."""
        defaults = {
            SessionManager.DF_KEY: None,
            SessionManager.MODIFIED_DF_KEY: None,
            SessionManager.FILE_NAME_KEY: None,
            SessionManager.HISTORY_STACK_KEY: [],
            SessionManager.REDO_STACK_KEY: [],
        }
        for key, default_value in defaults.items():
            if key not in st.session_state:
                st.session_state[key] = default_value

    @staticmethod
    def get_df() -> Optional[pd.DataFrame]:
        """Get the original DataFrame."""
        return st.session_state.get(SessionManager.DF_KEY)

    @staticmethod
    def get_modified_df() -> Optional[pd.DataFrame]:
        """Get the editable DataFrame."""
        return st.session_state.get(SessionManager.MODIFIED_DF_KEY)

    @staticmethod
    def set_df(df: pd.DataFrame):
        """Set original and modified DataFrame, then reset history."""
        st.session_state[SessionManager.DF_KEY] = df.copy()
        st.session_state[SessionManager.MODIFIED_DF_KEY] = df.copy()
        st.session_state[SessionManager.HISTORY_STACK_KEY] = []
        st.session_state[SessionManager.REDO_STACK_KEY] = []

    @staticmethod
    def update_modified_df(df: pd.DataFrame, save_history: bool = True):
        """Update modified DataFrame and optionally push history."""
        if save_history:
            current_df = st.session_state.get(SessionManager.MODIFIED_DF_KEY)
            if current_df is not None:
                st.session_state[SessionManager.HISTORY_STACK_KEY].append(current_df.copy())
                if len(st.session_state[SessionManager.HISTORY_STACK_KEY]) > 20:
                    st.session_state[SessionManager.HISTORY_STACK_KEY].pop(0)
                st.session_state[SessionManager.REDO_STACK_KEY] = []

        st.session_state[SessionManager.MODIFIED_DF_KEY] = df.copy()

    @staticmethod
    def can_undo() -> bool:
        """Return whether undo is currently available."""
        return len(st.session_state.get(SessionManager.HISTORY_STACK_KEY, [])) > 0

    @staticmethod
    def can_redo() -> bool:
        """Return whether redo is currently available."""
        return len(st.session_state.get(SessionManager.REDO_STACK_KEY, [])) > 0

    @staticmethod
    def undo():
        """Undo one step if possible."""
        if SessionManager.can_undo():
            current_df = st.session_state[SessionManager.MODIFIED_DF_KEY]
            st.session_state[SessionManager.REDO_STACK_KEY].append(current_df.copy())
            previous_df = st.session_state[SessionManager.HISTORY_STACK_KEY].pop()
            st.session_state[SessionManager.MODIFIED_DF_KEY] = previous_df
            return True
        return False

    @staticmethod
    def redo():
        """Redo one step if possible."""
        if SessionManager.can_redo():
            current_df = st.session_state[SessionManager.MODIFIED_DF_KEY]
            st.session_state[SessionManager.HISTORY_STACK_KEY].append(current_df.copy())
            next_df = st.session_state[SessionManager.REDO_STACK_KEY].pop()
            st.session_state[SessionManager.MODIFIED_DF_KEY] = next_df
            return True
        return False

    @staticmethod
    def get_file_name() -> Optional[str]:
        """Get current file name."""
        return st.session_state.get(SessionManager.FILE_NAME_KEY)

    @staticmethod
    def set_file_name(name: str):
        """Set current file name."""
        st.session_state[SessionManager.FILE_NAME_KEY] = name

    @staticmethod
    def reset_all():
        """Reset all managed state values."""
        st.session_state[SessionManager.DF_KEY] = None
        st.session_state[SessionManager.MODIFIED_DF_KEY] = None
        st.session_state[SessionManager.FILE_NAME_KEY] = None
        st.session_state[SessionManager.HISTORY_STACK_KEY] = []
        st.session_state[SessionManager.REDO_STACK_KEY] = []
