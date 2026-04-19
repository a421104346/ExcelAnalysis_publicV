import streamlit as st
import config
from utils.session_manager import SessionManager
from utils.data_utils import load_data
from utils.error_handler import ErrorHandler
from utils.logger import LoggerContextManager

def render_common_sidebar():
    """Render the legacy file sidebar used for temporary spreadsheet review."""
    with st.sidebar:
        st.header("Legacy Spreadsheet Tools")
        
        # 1. Optional legacy upload
        st.markdown("### 📁 Legacy Spreadsheet Upload (Optional)")
        st.caption("Use Work Records page for primary imports. This area is only for temporary legacy file review.")
        
        # Check whether a legacy file is already loaded
        current_file = SessionManager.get_file_name()
        if current_file:
            st.info(f"Current file:\n**{current_file}**")
            if st.button("❌ Clear / Re-upload file"):
                SessionManager.reset_all()
                st.rerun()
        else:
            uploaded_file = st.file_uploader(
                "Upload data file",
                type=['xlsx', 'xls', 'csv'],
                help="Supported formats: .xlsx, .xls, .csv",
                key="global_uploader"
            )
            
            # Handle file upload logic
            if uploaded_file is not None:
                # Load only when this file differs from current state
                if current_file != uploaded_file.name:
                    try:
                        with LoggerContextManager("Load data file"):
                            # Read uploaded file
                            df = load_data(uploaded_file)
                            # Update session
                            SessionManager.set_df(df)
                            SessionManager.set_file_name(uploaded_file.name)
                            st.success("✅ File loaded successfully")
                            st.rerun()
                    except Exception as e:
                        ErrorHandler.handle_exception(e, "File upload")
        
        st.markdown("---")
        
        # 2. Quick actions (Undo/Redo)
        if config.ENABLE_UNDO_REDO and SessionManager.get_modified_df() is not None:
            st.markdown("### 🚀 Quick Actions")
            col_undo, col_redo = st.columns(2)
            
            with col_undo:
                if st.button("↩️ Undo", disabled=not SessionManager.can_undo(), width="stretch"):
                    if SessionManager.undo():
                        st.success("Undone")
                        st.rerun()
            
            with col_redo:
                if st.button("↪️ Redo", disabled=not SessionManager.can_redo(), width="stretch"):
                    if SessionManager.redo():
                        st.success("Redone")
                        st.rerun()
        
        # 3. Help
        with st.expander("📖 Usage Notes"):
            st.markdown("""
            1. **Use Work Records first**: Daily registration should happen via Sheet1 import on the Work Records page.
            2. **Upload here only for legacy review**: Use this section when you need to inspect old Excel/CSV files.
            3. **Navigation**: Use the left sidebar to switch pages.
            4. **Shared state**: Temporary legacy data is shared across related pages.
            """)

