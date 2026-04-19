"""
PyInstaller entry point - launches Streamlit app programmatically
"""
import sys
import os
from pathlib import Path


def get_base_dir():
    """Get app root directory, compatible with both dev and PyInstaller frozen env"""
    if getattr(sys, 'frozen', False):
        return Path(sys._MEIPASS)
    return Path(__file__).parent


def main():
    base_dir = get_base_dir()
    os.chdir(base_dir)

    # Ensure logs directory exists
    logs_dir = base_dir / "logs"
    logs_dir.mkdir(exist_ok=True)

    # Disable file watcher (not needed in packaged app)
    os.environ["STREAMLIT_SERVER_FILE_WATCHER_TYPE"] = "none"
    # Set browser server address
    os.environ["STREAMLIT_BROWSER_SERVER_ADDRESS"] = "localhost"

    app_script = str(base_dir / "app.py")

    from streamlit.web import cli as stcli
    sys.argv = [
        "streamlit", "run", app_script,
        "--server.headless=true",
        "--browser.gatherUsageStats=false",
        "--global.developmentMode=false",
    ]
    stcli.main()


if __name__ == "__main__":
    main()
