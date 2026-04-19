import pandas as pd
import streamlit as st
from utils.logger import get_logger

logger = get_logger()


@st.cache_data(ttl=3600, show_spinner=False)
def load_data(uploaded_file) -> pd.DataFrame:
    """
    Read an uploaded file and return a DataFrame (cached).
    
    Args:
        uploaded_file: Streamlit uploaded file object
    
    Returns:
        pd.DataFrame: Loaded DataFrame
    
    Raises:
        Exception: Raised when file parsing fails
    """
    try:
        logger.info(f"Loading file: {uploaded_file.name}")
        
        if uploaded_file.name.endswith('.csv'):
            try:
                df = pd.read_csv(uploaded_file, encoding='utf-8')
            except UnicodeDecodeError:
                uploaded_file.seek(0)
                df = pd.read_csv(uploaded_file, encoding='gbk')
        else:
            df = pd.read_excel(uploaded_file)
        
        logger.info(f"File loaded successfully, {len(df)} rows and {len(df.columns)} columns")
        return df
    except Exception as e:
        logger.error(f"File loading failed: {e}")
        raise e


def safe_display_df(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convert object columns to string to avoid Arrow serialization errors.
    
    Args:
        df: Source DataFrame
    
    Returns:
        DataFrame copy suitable for st.dataframe
    """
    display_df = df.copy()
    for col in display_df.columns:
        if display_df[col].dtype == 'object':
            display_df[col] = display_df[col].astype(str)
    return display_df

