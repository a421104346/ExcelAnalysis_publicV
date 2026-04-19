"""
Logging utilities used across the app.
"""
import logging
import os
from datetime import datetime
from pathlib import Path


def setup_logger(
    name: str = "data_analysis_app",
    log_dir: str = "logs",
    log_level: str = "INFO",
    console_output: bool = True
) -> logging.Logger:
    """
    Configure and return a logger.
    
    Args:
        name: Logger name
        log_dir: Log directory
        log_level: Log level
        console_output: Whether to print to console
    
    Returns:
        Configured logger
    """
    # Ensure log directory exists
    Path(log_dir).mkdir(exist_ok=True)
    
    # Create logger
    logger = logging.getLogger(name)
    logger.setLevel(log_level)
    
    # Avoid duplicate handlers
    if logger.handlers:
        return logger
    
    # Log format
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(filename)s:%(lineno)d - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # File handler - daily file
    today = datetime.now().strftime("%Y%m%d")
    file_handler = logging.FileHandler(
        os.path.join(log_dir, f'app_{today}.log'),
        encoding='utf-8'
    )
    file_handler.setLevel(log_level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Dedicated error log
    error_handler = logging.FileHandler(
        os.path.join(log_dir, f'error_{today}.log'),
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    logger.addHandler(error_handler)
    
    # Console handler
    if console_output:
        console_handler = logging.StreamHandler()
        console_handler.setLevel(log_level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)
    
    return logger


def get_logger(name: str = "data_analysis_app") -> logging.Logger:
    """
    Get a configured logger.
    
    Args:
        name: Logger name
    
    Returns:
        Logger instance
    """
    logger = logging.getLogger(name)
    if not logger.handlers:
        # Configure default logger if needed
        return setup_logger(name)
    return logger


class LoggerContextManager:
    """Log operation start/end with elapsed time."""
    
    def __init__(self, operation_name: str, logger: logging.Logger = None):
        self.operation_name = operation_name
        self.logger = logger or get_logger()
        self.start_time = None
    
    def __enter__(self):
        self.start_time = datetime.now()
        self.logger.info(f"Started: {self.operation_name}")
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        duration = (datetime.now() - self.start_time).total_seconds()
        
        if exc_type is None:
            self.logger.info(f"Finished: {self.operation_name} (elapsed: {duration:.2f}s)")
        else:
            self.logger.error(
                f"Failed: {self.operation_name} (elapsed: {duration:.2f}s) - "
                f"error_type: {exc_type.__name__}, error: {exc_val}"
            )
        
        # Return False so exceptions continue propagating
        return False

