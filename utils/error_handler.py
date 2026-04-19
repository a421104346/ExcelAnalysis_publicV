"""
Error handling utilities with user-friendly messages.
"""
import streamlit as st
import logging
from typing import Optional


class FileError(Exception):
    """File processing related error."""
    def __init__(self, message: str, details: Optional[str] = None):
        self.message = message
        self.details = details
        super().__init__(self.message)


class DataProcessingError(Exception):
    """Data processing related error."""
    def __init__(self, message: str, details: Optional[str] = None):
        self.message = message
        self.details = details
        super().__init__(self.message)


class ErrorHandler:
    """Centralized error handler."""
    
    @staticmethod
    def handle_exception(error: Exception, context: str = "") -> None:
        """
        Handle an exception and display a user-friendly message.
        
        Args:
            error: Exception instance
            context: Context where the exception happened
        """
        logger = logging.getLogger(__name__)
        error_msg = str(error)
        
        logger.error(f"Error in {context}: {error_msg}", exc_info=True)
        
        if ErrorHandler._is_file_error(error):
            ErrorHandler._handle_file_error(error_msg)
        elif ErrorHandler._is_data_error(error):
            ErrorHandler._handle_data_error(error_msg)
        else:
            ErrorHandler._handle_generic_error(error_msg, context)
    
    @staticmethod
    def _is_file_error(error: Exception) -> bool:
        return isinstance(error, (FileNotFoundError, PermissionError, IOError, FileError))
    
    @staticmethod
    def _is_data_error(error: Exception) -> bool:
        return isinstance(error, (ValueError, KeyError, IndexError, DataProcessingError))
    
    @staticmethod
    def _handle_file_error(error_msg: str):
        st.error(f"❌ File processing error: {error_msg}")
        st.info("💡 **What to try**:")
        st.markdown("""
        1. Confirm file type is supported (`.xlsx`, `.xls`, `.csv`)
        2. Check if the file is corrupted
        3. Verify file size is within limit
        4. Try uploading again
        """)
    
    @staticmethod
    def _handle_data_error(error_msg: str):
        st.error(f"❌ Data processing error: {error_msg}")
        st.info("💡 **What to try**:")
        st.markdown("""
        1. Check column names (case-sensitive)
        2. Verify data types are valid
        3. Inspect data preview and structure
        """)
    
    @staticmethod
    def _handle_generic_error(error_msg: str, context: str):
        st.error(f"❌ Operation failed: {error_msg}")
        if context:
            st.caption(f"Context: {context}")
        st.info("💡 **Suggestions**:")
        st.markdown("""
        1. Review operation parameters
        2. Validate data format requirements
        3. Check logs for details
        4. Re-upload the file if needed
        """)

