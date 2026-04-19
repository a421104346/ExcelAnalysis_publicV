@echo off
chcp 65001 >nul
echo ========================================
echo   Work Records Tool - Build Script
echo ========================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found. Install Python 3.8+
    pause
    exit /b 1
)

:: Install dependencies
echo [1/3] Installing project dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Dependency installation failed
    pause
    exit /b 1
)

:: Install PyInstaller
echo.
echo [2/3] Installing PyInstaller...
pip install pyinstaller
if errorlevel 1 (
    echo [ERROR] PyInstaller installation failed
    pause
    exit /b 1
)

:: Clean previous build
echo.
echo [3/3] Building package...
if exist "dist" rmdir /s /q dist
if exist "build" rmdir /s /q build

:: Run PyInstaller
python -m PyInstaller excel_tool.spec --clean
if errorlevel 1 (
    echo.
    echo [ERROR] Build failed. Check logs above.
    pause
    exit /b 1
)

echo.
echo ========================================
echo   Build Complete!
echo ========================================
echo.
echo Output directory: dist\WorkRecordsTool\
echo Run: double-click dist\WorkRecordsTool\WorkRecordsTool.exe
echo.
echo Note: First startup may take a few seconds and opens browser automatically.
echo       Do not close the command window while the app is running.
echo.
pause
