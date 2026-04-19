import streamlit as st
import config


def setup_page():
    """Apply shared page configuration."""
    st.set_page_config(
        page_title=config.PAGE_TITLE,
        page_icon=config.PAGE_ICON,
        layout=config.LAYOUT
    )


def render_footer():
    """Render a shared footer."""
    st.markdown("---")
    st.markdown(
        """
        <div style='text-align: center; color: gray;'>
            <p>Work Records & Payroll Tool | Built with Streamlit</p>
        </div>
        """,
        unsafe_allow_html=True
    )

