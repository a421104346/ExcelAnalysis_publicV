"""
Shared work record payload helpers for the Streamlit page and Excel import.
"""
from datetime import date
from typing import Any, Dict, Optional

from utils import database as database_module


def extract_year(value: str) -> int:
    """Extract the year from an ISO date string."""
    try:
        return date.fromisoformat(str(value)).year
    except ValueError:
        return date.today().year


def finalize_record_payload(
    form_data: Dict[str, Any],
    existing_record: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Apply derived base_no / quarter_no before saving a record."""
    payload = dict(form_data)
    if payload["record_type"] == "mortgage":
        displayed_base_no = str(payload.get("base_no") or "").strip()
        displayed_month_no = str(payload.get("quarter_no") or "").strip()
        record_year = extract_year(payload["record_date"])
        existing_year = (
            extract_year(str(existing_record.get("record_date") or "")) if existing_record else None
        )
        if existing_record and str(existing_record.get("base_no") or "").strip():
            payload["base_no"] = str(existing_record["base_no"]).strip()
        elif displayed_base_no:
            payload["base_no"] = displayed_base_no
        else:
            payload["base_no"] = database_module.get_next_mortgage_base_no()
        if (
            existing_record
            and str(existing_record.get("quarter_no") or "").strip()
            and int(existing_record.get("mortgage_month") or 0) == int(payload["mortgage_month"])
            and existing_year == record_year
        ):
            payload["quarter_no"] = str(existing_record["quarter_no"]).strip()
        elif displayed_month_no:
            payload["quarter_no"] = displayed_month_no
        else:
            payload["quarter_no"] = database_module.get_next_mortgage_month_no(
                record_year,
                int(payload["mortgage_month"]),
            )
    else:
        payload["base_no"] = ""
        payload["quarter_no"] = ""
    return payload
