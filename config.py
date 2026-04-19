import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# UI configuration
PAGE_TITLE = "Work Records & Payroll Tool"
PAGE_ICON = "📊"
LAYOUT = "wide"

# Data processing configuration
MAX_FILE_SIZE_MB = int(os.getenv("MAX_FILE_SIZE_MB", "100"))  # Max upload size (MB)

# Feature toggles
ENABLE_HISTORY_SAVE = os.getenv("ENABLE_HISTORY_SAVE", "true").lower() == "true"
ENABLE_UNDO_REDO = os.getenv("ENABLE_UNDO_REDO", "true").lower() == "true"

# Cache configuration
CACHE_TTL = int(os.getenv("CACHE_TTL", "3600"))  # Cache TTL (seconds)
ENABLE_CACHE = os.getenv("ENABLE_CACHE", "true").lower() == "true"

# Database configuration
DB_DIR = os.getenv("DB_DIR", "data")

# Logging configuration
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_DIR = os.getenv("LOG_DIR", "logs")

