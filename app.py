"""
Work Records Tool - Main entrypoint
"""
import streamlit as st
import config
from utils.session_manager import SessionManager
from utils.ui_utils import setup_page, render_footer
from utils.sidebar import render_common_sidebar
from utils.logger import setup_logger

# Initialize logging
logger = setup_logger(log_level=config.LOG_LEVEL, log_dir=config.LOG_DIR)

# Page setup
setup_page()
SessionManager.initialize()

# Render sidebar
render_common_sidebar()

# Main UI
st.markdown(
    """
    # Welcome to the Work Records & Payroll Tool

    Recommended workflow: maintain employee signatures in **👥 Employee Management**,
    import records from Excel Sheet1 in **📝 Work Records**, then review analytics
    and run payroll calculations.

    ### Suggested Order

    1. Use **👥 Employee Management** to maintain employee profile, pay rates, and signature label.
    2. Use **📝 Work Records** to import Excel in batch mode (or add single records manually).
    3. Use **📊 Statistics** to review mortgage and contract distributions.
    4. Use **💰 Salary Calculator** to auto-fill counts and finalize payroll.

    ### Legacy Compatibility

    The sidebar still provides legacy Excel/CSV upload for temporary review only.
    It is no longer the primary workflow.
    
    ---
    """
)

# Session overview
df = SessionManager.get_modified_df()
if df is not None:
    st.success(f"Legacy file loaded: **{SessionManager.get_file_name()}**")
    st.info(f"Legacy file size: {len(df)} rows, {len(df.columns)} columns")
    st.markdown("For formal records and payroll workflows, use the business pages in the sidebar.")
else:
    st.info("Use the left navigation to open Employee Management, Work Records, Statistics, and Salary Calculator.")

# Footer
render_footer()

logger.info("Home page rendered")
