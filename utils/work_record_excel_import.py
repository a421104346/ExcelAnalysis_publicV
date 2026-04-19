"""
Import work records from Excel (Sheet1) using an English-only template.
"""
import importlib
import io
from datetime import date, datetime
from typing import Any, BinaryIO, Dict, List, Tuple, Union

import pandas as pd

from utils import database as database_module
from utils.work_record_payload import extract_year, finalize_record_payload

REQUIRED_COLUMNS = ("sign", "customer_name", "record_date")

SHEET_NAME = "Sheet1"


if not hasattr(database_module, "match_employee_id_by_sign_text"):
    database_module = importlib.reload(database_module)


def normalize_dataframe_columns(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [str(c).strip() for c in out.columns]
    return out


def missing_required_columns(df: pd.DataFrame) -> List[str]:
    """Return list of missing required columns after normalizing headers."""
    normalized = normalize_dataframe_columns(df)
    return [c for c in REQUIRED_COLUMNS if c not in normalized.columns]


def read_sheet1(source: Union[bytes, BinaryIO]) -> pd.DataFrame:
    """Load Sheet1 from an .xlsx file-like object or raw bytes."""
    database_module.init_db()
    bio = io.BytesIO(source) if isinstance(source, bytes) else source
    bio.seek(0)
    return pd.read_excel(bio, sheet_name=SHEET_NAME, header=0, engine="openpyxl")


def _series_str(series: pd.Series, key: str, default: str = "") -> str:
    if key not in series.index:
        return default
    val = series[key]
    if pd.isna(val):
        return default
    return str(val).strip()


def _cell_to_iso_date(val: Any) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    if isinstance(val, datetime):
        return val.date().isoformat()
    if isinstance(val, date):
        return val.isoformat()
    ts = pd.to_datetime(val, errors="coerce")
    if pd.isna(ts):
        return ""
    return ts.date().isoformat()


def _is_blank_cell(val: Any) -> bool:
    if val is None:
        return True
    if isinstance(val, float) and pd.isna(val):
        return True
    if isinstance(val, str) and not val.strip():
        return True
    return False


def _float_cell(val: Any) -> float:
    if val is None or (isinstance(val, float) and pd.isna(val)) or val == "":
        return 0.0
    try:
        return float(val)
    except (TypeError, ValueError):
        return 0.0


def has_contract_from_excel_cell(val: Any) -> int:
    return 1 if str(val).strip().lower() in {"yes", "y", "true", "1"} else 0


def _ensure_employee_for_sign(sign_text: str) -> Tuple[int, bool]:
    """
    Resolve a sign text to employee_id.
    Auto-create a placeholder employee when no match exists.
    """
    employee_id = database_module.match_employee_id_by_sign_text(sign_text)
    if employee_id is not None:
        return employee_id, False

    employee_id = database_module.add_employee(
        {
            "name": f"placeholder-{sign_text}",
            "sign_label": str(sign_text).strip(),
        }
    )
    return employee_id, True


def analyze_work_records_from_dataframe(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Analyze a Sheet1-shaped DataFrame without writing to the database.
    Returns keys: skipped_empty_rows, errors, warnings.
    """
    database_module.init_db()
    df = normalize_dataframe_columns(df)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        return {
            "skipped_empty_rows": 0,
            "errors": [{"row": None, "message": f"Missing required columns: {', '.join(missing)}"}],
            "warnings": [],
        }

    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    skipped_empty = 0
    warned_signs: set[str] = set()

    for i, (_, row) in enumerate(df.iterrows()):
        excel_row = i + 2
        sign = _series_str(row, "sign")
        customer = _series_str(row, "customer_name")
        if not sign and not customer:
            skipped_empty += 1
            continue
        if not sign:
            errors.append({"row": excel_row, "message": "'sign' is empty"})
            continue
        if not customer:
            errors.append({"row": excel_row, "message": "'customer_name' is empty"})
            continue
        if not database_module.match_employee_id_by_sign_text(sign) and sign not in warned_signs:
            warned_signs.add(sign)
            warnings.append(
                {
                    "row": excel_row,
                    "message": (
                        f"No employee currently matches sign '{sign}'. "
                        "Add it in Employee Management first, or continue import to auto-create a placeholder employee."
                    ),
                }
            )
        raw_record_date = row.get("record_date")
        record_date = _cell_to_iso_date(raw_record_date)
        if not record_date:
            message = "'record_date' is empty" if _is_blank_cell(raw_record_date) else "'record_date' has invalid date format"
            errors.append({"row": excel_row, "message": message})

    return {
        "skipped_empty_rows": skipped_empty,
        "errors": errors,
        "warnings": warnings,
    }


def import_work_records_from_dataframe(df: pd.DataFrame) -> Dict[str, Any]:
    """
    Insert rows from a Sheet1-shaped DataFrame.
    Returns keys: imported_count, skipped_empty_rows, errors, warnings, imported_ids.
    """
    database_module.init_db()
    df = normalize_dataframe_columns(df)
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        return {
            "imported_count": 0,
            "skipped_empty_rows": 0,
            "errors": [{"row": None, "message": f"Missing required columns: {', '.join(missing)}"}],
            "warnings": [],
            "imported_ids": [],
        }

    errors: List[Dict[str, Any]] = []
    warnings: List[Dict[str, Any]] = []
    imported_ids: List[int] = []
    skipped_empty = 0
    auto_created_signs: set[str] = set()

    for i, (_, row) in enumerate(df.iterrows()):
        excel_row = i + 2
        sign = _series_str(row, "sign")
        customer = _series_str(row, "customer_name")
        if not sign and not customer:
            skipped_empty += 1
            continue
        if not sign:
            errors.append({"row": excel_row, "message": "'sign' is empty"})
            continue
        if not customer:
            errors.append({"row": excel_row, "message": "'customer_name' is empty"})
            continue

        employee_id, was_created = _ensure_employee_for_sign(sign)
        if was_created and sign not in auto_created_signs:
            auto_created_signs.add(sign)
            warnings.append(
                {
                    "row": excel_row,
                    "message": (
                        f"No employee matched sign '{sign}'. A placeholder employee 'placeholder-{sign}' was created automatically. "
                        "Please complete employee profile and pay rates in Employee Management."
                    ),
                }
            )

        raw_record_date = row.get("record_date")
        record_date = _cell_to_iso_date(raw_record_date)
        if not record_date:
            message = "'record_date' is empty" if _is_blank_cell(raw_record_date) else "'record_date' has invalid date format"
            errors.append({"row": excel_row, "message": message})
            continue

        try:
            mortgage_month = date.fromisoformat(record_date).month
        except ValueError:
            errors.append({"row": excel_row, "message": "'record_date' has invalid date format"})
            continue

        form_like: Dict[str, Any] = {
            "employee_id": employee_id,
            "record_date": record_date,
            "record_type": "mortgage",
            "status": "confirmed",
            "base_no": "",
            "mortgage_month": mortgage_month,
            "quarter_no": "",
            "customer_name": customer,
            "developer_name": _series_str(row, "developer_name"),
            "bank_name": _series_str(row, "bank_name"),
            "room_no": _series_str(row, "room_no"),
            "sign_start_date": record_date,
            "sign_end_date": _cell_to_iso_date(row.get("sign_end_date")),
            "marital_status": "",
            "has_contract_fee": has_contract_from_excel_cell(row.get("has_contract_fee")),
            "gross_income": _float_cell(row.get("gross_income")),
            "lawyer_fee": _float_cell(row.get("lawyer_fee")),
            "notary_fee": _float_cell(row.get("notary_fee")),
            "subsidy_fee": _float_cell(row.get("subsidy_fee")),
            "permit_fee": _float_cell(row.get("permit_fee")),
            "payment_date": _cell_to_iso_date(row.get("payment_date")),
            "remarks": _series_str(row, "remarks"),
        }

        payload = finalize_record_payload(form_like, None)
        duplicates = database_module.find_similar_work_records(
            employee_id=int(payload["employee_id"]),
            base_no=payload["base_no"],
            mortgage_month=payload.get("mortgage_month"),
            quarter_no=payload["quarter_no"],
            record_year=extract_year(payload["record_date"]),
        )
        if duplicates:
            errors.append(
                {"row": excel_row, "message": "Duplicate numbering found for the same employee; row skipped"}
            )
            continue

        new_id = database_module.add_work_record(payload)
        imported_ids.append(new_id)
        if form_like["developer_name"]:
            database_module.add_option_value("developer", form_like["developer_name"])
        if form_like["bank_name"]:
            database_module.add_option_value("bank", form_like["bank_name"])

    return {
        "imported_count": len(imported_ids),
        "skipped_empty_rows": skipped_empty,
        "errors": errors,
        "warnings": warnings,
        "imported_ids": imported_ids,
    }


def import_work_records_from_bytes(file_bytes: bytes) -> Dict[str, Any]:
    """Read Sheet1 from xlsx bytes and import."""
    try:
        df = read_sheet1(file_bytes)
    except Exception as exc:
        return {
            "imported_count": 0,
            "skipped_empty_rows": 0,
            "errors": [{"row": None, "message": f"Unable to read worksheet '{SHEET_NAME}': {exc}"}],
            "warnings": [],
            "imported_ids": [],
        }
    return import_work_records_from_dataframe(df)
