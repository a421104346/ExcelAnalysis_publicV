# 📊 Work Records & Payroll Tool

This project is a local-first Streamlit application for employee management, work-record registration, reporting, and payroll calculation.

No external API is required. All business data is processed locally and stored in SQLite.

## Project Background

I originally built this as a small utility for a friend.
The first version was written in Chinese and relied on a specific Excel template format.
This repository version is an English showcase/demo only.

## Features

### 👥 Employee Management
- Maintain employee profile fields such as name, bank account, salary parameters, and sign label.
- Employee records are reused by Work Records and Salary Calculator pages.

### 📝 Work Records
- Import batch records from Excel (`Sheet1`) using an English-only template.
- Support draft / confirmed / invalid status, list filtering, editing, and quick reuse of last entry.

### 📊 Statistics
- Generate mortgage and contract distribution charts from confirmed records.
- Report by selected year and attribution month.

### 💰 Salary Calculator
- Auto-fill counts from confirmed records by selected period.
- Keep salary parameters editable and support custom formula items.

### 🛠️ Core Utilities
- **Local database**: data stored in `data/employees.db`.
- **Legacy viewer**: optional legacy Excel/CSV upload remains available in sidebar.
- **Undo/Redo**: supported for legacy temporary table operations.
- **Environment config**: `.env` can override limits and log settings.

## Quick Start

### 1) Requirements
- Python 3.8+

### 2) Install dependencies

```bash
pip install -r requirements.txt
```

### 3) Run app

```bash
# Windows (PowerShell)
python -m streamlit run app.py

# Or run script
.\run.bat
```

Default URL: `http://localhost:8501`

## Recommended Workflow

1. Manage employee profiles on `👥 Employee Management`.
2. Import records on `📝 Work Records`.
3. Review charts on `📊 Statistics`.
4. Finalize payroll on `💰 Salary Calculator`.

## Project Structure

```text
Excel/
├── app.py
├── config.py
├── pages/
│   ├── 1_📊_Statistics.py
│   ├── 2_👥_Employee_Management.py
│   ├── 3_💰_Salary_Calculator.py
│   └── 4_📝_Work_Records.py
├── utils/
├── data/            # auto-generated SQLite files (gitignored)
├── logs/            # auto-generated logs
└── requirements.txt
```

## Configuration Example

Create `.env` in repo root:

```ini
MAX_FILE_SIZE_MB=200
LOG_LEVEL=INFO
ENABLE_UNDO_REDO=true
```

## Notes

- This public version is English-only.
- Excel import expects English headers (for example: `sign`, `customer_name`, `record_date`).
- For release history, see [updatelog/CHANGELOG.md](updatelog/CHANGELOG.md).
