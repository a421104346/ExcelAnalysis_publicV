"""
Work record management page for direct business registration.
"""
import importlib
import inspect
from datetime import date

import pandas as pd
import streamlit as st

from utils import database as database_module
from utils import work_record_excel_import as work_record_excel_import_module
from utils.error_handler import ErrorHandler
from utils.ui_utils import render_footer, setup_page
from utils.work_record_payload import extract_year, finalize_record_payload

get_option_values_signature = inspect.signature(database_module.get_option_values) if hasattr(database_module, "get_option_values") else None
should_reload_database_module = (
    not hasattr(database_module, "get_option_values")
    or not hasattr(database_module, "add_option_value")
    or not hasattr(database_module, "delete_option_value")
    or not hasattr(database_module, "match_employee_id_by_sign_text")
    or get_option_values_signature is None
    or "active_only" not in get_option_values_signature.parameters
)
if should_reload_database_module:
    database_module = importlib.reload(database_module)

if not hasattr(work_record_excel_import_module, "analyze_work_records_from_dataframe"):
    work_record_excel_import_module = importlib.reload(work_record_excel_import_module)

analyze_work_records_from_dataframe = work_record_excel_import_module.analyze_work_records_from_dataframe
import_work_records_from_bytes = work_record_excel_import_module.import_work_records_from_bytes
missing_required_columns = work_record_excel_import_module.missing_required_columns
normalize_dataframe_columns = work_record_excel_import_module.normalize_dataframe_columns
read_sheet1 = work_record_excel_import_module.read_sheet1

setup_page()
database_module.init_db()

WORK_RECORD_STATUSES = database_module.WORK_RECORD_STATUSES
WORK_RECORD_TYPES = database_module.WORK_RECORD_TYPES

TYPE_LABELS = {
    "mortgage": "Mortgage",
    "other": "Other",
}
STATUS_LABELS = {
    "draft": "Draft",
    "confirmed": "Confirmed",
    "invalid": "Invalid",
}
MONTH_LABELS = {month: f"Month {month}" for month in range(1, 13)}
BANK_OPTIONS = [
    "Bank of China",
    "ICBC",
    "ABC",
    "CCB",
    "Bank of Communications",
    "CMB",
    "Postal Savings Bank",
    "CITIC Bank",
    "CMBC",
    "Industrial Bank",
    "SPD Bank",
    "Ping An Bank",
    "CGB",
    "CEB",
    "Hua Xia Bank",
    "Bank of Beijing",
]
ADD_BANK_OPTION = "__add_bank_option__"
ADD_DEVELOPER_OPTION = "__add_developer_option__"
OPTION_DIALOG_REQUEST_KEY = "wr_option_dialog_request"
OPTION_SENTINELS = {ADD_BANK_OPTION, ADD_DEVELOPER_OPTION}


def _pending_option_key(target_key: str) -> str:
    """Return the helper session key used to apply a dialog selection on rerun."""
    return f"{target_key}__pending"


def _force_picker_sync_key(target_key: str) -> str:
    """Return the flag key used to force a picker refresh on rerun."""
    return f"{target_key}__force_picker_sync"


def _consume_select_value(target_key: str, fallback_value: str = "") -> str:
    """Resolve the current select value, applying any dialog result before widget creation."""
    pending_key = _pending_option_key(target_key)
    if pending_key in st.session_state:
        resolved_value = str(st.session_state.pop(pending_key) or "").strip()
        st.session_state[_force_picker_sync_key(target_key)] = True
        st.session_state[target_key] = resolved_value
        return resolved_value

    current_value = st.session_state.get(target_key, fallback_value)
    return str(current_value or "").strip()


def _option_picker_key(target_key: str) -> str:
    """Return the widget key used by the visible option picker."""
    return f"{target_key}__picker"


def _sync_option_picker_state(
    target_key: str,
    options: list[str],
    fallback_value: str = "",
) -> tuple[str, str]:
    """Sync the stored value and the visible picker value."""
    resolved_value = _consume_select_value(target_key, fallback_value)
    if resolved_value not in options:
        resolved_value = fallback_value if fallback_value in options else ""
    st.session_state[target_key] = resolved_value

    picker_key = _option_picker_key(target_key)
    picker_value = str(st.session_state.get(picker_key, resolved_value) or "").strip()
    should_force_sync = bool(st.session_state.pop(_force_picker_sync_key(target_key), False))
    if should_force_sync or picker_value not in options or picker_value in OPTION_SENTINELS:
        picker_value = resolved_value
    st.session_state[picker_key] = picker_value
    return resolved_value, picker_key


def _queue_option_dialog(title: str, category: str, target_key: str, current_value: str = ""):
    """Queue a single option dialog to be opened after the page finishes rendering."""
    request = st.session_state.get(OPTION_DIALOG_REQUEST_KEY)
    if request and request.get("target_key") != target_key:
        return

    st.session_state[OPTION_DIALOG_REQUEST_KEY] = {
        "title": title,
        "category": category,
        "target_key": target_key,
        "current_value": current_value,
    }


def _clear_option_dialog_request():
    """Clear the queued option dialog request."""
    st.session_state.pop(OPTION_DIALOG_REQUEST_KEY, None)


def _handle_option_picker_change(title: str, category: str, target_key: str):
    """Handle visible picker changes without letting the add sentinel persist."""
    picker_key = _option_picker_key(target_key)
    selected_value = str(st.session_state.get(picker_key) or "").strip()
    current_value = str(st.session_state.get(target_key) or "").strip()

    if selected_value in OPTION_SENTINELS:
        _queue_option_dialog(title, category, target_key, current_value)
        st.session_state[picker_key] = current_value
        return

    st.session_state[target_key] = selected_value


def _build_option_list(
    persisted_values: list[str],
    current_value: str = "",
    static_values: list[str] | None = None,
    hidden_values: list[str] | None = None,
) -> list[str]:
    """Build select options while preserving the current value."""
    options = [""]
    static_values = static_values or []
    hidden_value_set = {str(value or "").strip() for value in (hidden_values or []) if str(value or "").strip()}
    for value in static_values + persisted_values + [current_value]:
        normalized_value = str(value or "").strip()
        if (
            normalized_value
            and normalized_value not in OPTION_SENTINELS
            and normalized_value not in hidden_value_set
            and normalized_value not in options
        ):
            options.append(normalized_value)
    return options


def _get_developer_options(current_value: str = "") -> list[str]:
    """Build developer options from saved options and existing records."""
    existing_records = database_module.get_work_records()
    existing_values = [
        str(record.get("developer_name") or "").strip()
        for record in existing_records
        if str(record.get("developer_name") or "").strip()
    ]
    persisted_values = database_module.get_option_values("developer")
    hidden_values = database_module.get_option_values("developer", active_only=False)
    hidden_values = [value for value in hidden_values if value not in persisted_values]
    return _build_option_list(
        existing_values + persisted_values,
        current_value=current_value,
        hidden_values=hidden_values,
    )


def _get_bank_options(current_value: str = "") -> list[str]:
    """Build bank options from defaults, saved additions, and historical records."""
    existing_records = database_module.get_work_records()
    existing_values = [
        str(record.get("bank_name") or "").strip()
        for record in existing_records
        if str(record.get("bank_name") or "").strip()
    ]
    persisted_values = database_module.get_option_values("bank")
    hidden_values = database_module.get_option_values("bank", active_only=False)
    hidden_values = [value for value in hidden_values if value not in persisted_values]
    return _build_option_list(
        existing_values + persisted_values,
        current_value=current_value,
        static_values=BANK_OPTIONS,
        hidden_values=hidden_values,
    )


def _get_option_catalog(category: str, current_value: str = "") -> list[str]:
    """Return the currently visible option list for dialog management."""
    if category == "bank":
        return [value for value in _get_bank_options(current_value) if value]
    if category == "developer":
        return [value for value in _get_developer_options(current_value) if value]
    return []


@st.dialog("Add Option")
def _add_option_dialog(title: str, category: str, target_key: str, current_value: str = ""):
    """Modal dialog for managing selectable dropdown options."""
    st.caption("Add new options or hide old options. Deleting here only hides options in dropdowns and does not modify historical records.")

    option_value = st.text_input(
        title,
        value=current_value,
        placeholder=f"Enter {title}",
    )

    current_options = _get_option_catalog(category, current_value)
    st.markdown("### Current Options")
    if current_options:
        for option in current_options:
            label_col, action_col = st.columns([5, 1])
            with label_col:
                st.write(option)
            with action_col:
                if st.button(f"Delete {option}", key=f"delete_option::{category}::{option}", width="stretch"):
                    database_module.delete_option_value(category, option)
                    next_value = current_value if current_value != option else ""
                    st.session_state[target_key] = next_value
                    st.session_state[_pending_option_key(target_key)] = next_value
                    st.rerun()
    else:
        st.info("No options available yet.")

    col1, col2 = st.columns(2)
    with col1:
        if st.button("✅ Add", type="primary", width="stretch"):
            new_name = option_value.strip()
            if not new_name:
                st.error(f"Please enter {title}")
            else:
                database_module.add_option_value(category, new_name)
                _clear_option_dialog_request()
                st.session_state[target_key] = new_name
                st.session_state[_pending_option_key(target_key)] = new_name
                st.rerun()
    with col2:
        if st.button("❌ Close", width="stretch"):
            _clear_option_dialog_request()
            st.session_state[target_key] = current_value
            st.session_state[_pending_option_key(target_key)] = current_value
            st.rerun()


def _render_pending_option_dialog():
    """Open the queued option dialog once per script run."""
    request = st.session_state.get(OPTION_DIALOG_REQUEST_KEY)
    if not request:
        return

    _add_option_dialog(
        str(request.get("title") or ""),
        str(request.get("category") or ""),
        str(request.get("target_key") or ""),
        str(request.get("current_value") or ""),
    )


def _parse_date(value: str) -> date:
    """Parse ISO date text into a date input value."""
    if value:
        try:
            return date.fromisoformat(str(value))
        except ValueError:
            pass
    return date.today()


def _to_optional_date(value: date, enabled: bool) -> str:
    """Convert enabled date input to storable text."""
    return value.isoformat() if enabled else ""


def _get_prefill_values(source: dict | None) -> dict:
    """Keep only the fields worth reusing for rapid data entry."""
    if not source:
        return {}
    keys = [
        "employee_id",
        "record_type",
        "mortgage_month",
        "developer_name",
        "bank_name",
        "room_no",
        "sign_end_date",
        "has_contract_fee",
        "status",
    ]
    return {key: source.get(key) for key in keys}


def _collect_record_form(
    prefix: str,
    employees: list[dict],
    defaults: dict | None = None,
) -> dict:
    """Render a work record form and return the collected values."""
    defaults = defaults or {}
    employee_ids = [emp["id"] for emp in employees]
    default_employee_id = defaults.get("employee_id", employee_ids[0])
    if default_employee_id not in employee_ids:
        default_employee_id = employee_ids[0]

    default_type = defaults.get("record_type", "mortgage")
    if default_type not in WORK_RECORD_TYPES:
        default_type = "mortgage"

    default_status = defaults.get("status", "confirmed")
    if default_status not in WORK_RECORD_STATUSES:
        default_status = "confirmed"

    sign_end_raw = str(defaults.get("sign_end_date") or "")
    payment_date_raw = str(defaults.get("payment_date") or "")
    default_bank_name = str(defaults.get("bank_name") or "").strip()
    default_developer_name = str(defaults.get("developer_name") or "").strip()
    bank_options = [ADD_BANK_OPTION] + _get_bank_options(default_bank_name)
    developer_options = [ADD_DEVELOPER_OPTION] + _get_developer_options(default_developer_name)
    default_bank_name, bank_picker_key = _sync_option_picker_state(
        f"{prefix}_bank_name",
        bank_options,
        default_bank_name,
    )
    default_developer_name, developer_picker_key = _sync_option_picker_state(
        f"{prefix}_developer_name",
        developer_options,
        default_developer_name,
    )

    with st.container(border=True):
        default_record_date = _parse_date(str(defaults.get("record_date") or ""))
        current_record_date = st.session_state.get(f"{prefix}_record_date", default_record_date)
        current_record_date = current_record_date if isinstance(current_record_date, date) else default_record_date
        default_mortgage_month = int(defaults.get("mortgage_month") or current_record_date.month)
        if default_mortgage_month not in MONTH_LABELS:
            default_mortgage_month = current_record_date.month

        row1 = st.columns([1.3, 1.1, 1, 1, 1, 1.2, 1.2, 1])
        with row1[0]:
            employee_id = st.selectbox(
                "Sign / Employee *",
                options=employee_ids,
                index=employee_ids.index(default_employee_id),
                format_func=lambda emp_id: next(
                    (f"{emp_id} - {emp['name']}" for emp in employees if emp["id"] == emp_id),
                    str(emp_id),
                ),
                key=f"{prefix}_employee_id",
            )
        with row1[1]:
            record_type = st.selectbox(
                "Record type",
                options=list(WORK_RECORD_TYPES),
                index=list(WORK_RECORD_TYPES).index(default_type),
                format_func=lambda value: TYPE_LABELS.get(value, value),
                key=f"{prefix}_record_type",
            )
        with row1[2]:
            base_no = ""
            if record_type == "mortgage":
                auto_base_no = (
                    str(defaults.get("base_no") or "").strip()
                    if defaults.get("id") and default_type == "mortgage" and defaults.get("base_no")
                    else database_module.get_next_mortgage_base_no()
                )
                base_no = st.text_input(
                    "Mortgage base number",
                    value=auto_base_no,
                    placeholder="Auto-generated",
                    key=f"{prefix}_base_no",
                    disabled=True,
                    help="Auto-generated sequentially for new mortgage records.",
                )
            else:
                st.session_state.pop(f"{prefix}_base_no", None)
                st.empty()
        with row1[3]:
            mortgage_month = st.selectbox(
                "Attribution month",
                options=list(MONTH_LABELS),
                index=list(MONTH_LABELS).index(default_mortgage_month),
                format_func=lambda value: MONTH_LABELS.get(value, str(value)),
                key=f"{prefix}_mortgage_month",
                help="All records can set an attribution month. Mortgage records auto-generate month sequence based on it.",
            )
        with row1[4]:
            quarter_no = ""
            if record_type == "mortgage":
                auto_month_no = ""
                record_year = current_record_date.year
                existing_year = extract_year(str(defaults.get("record_date") or "")) if defaults.get("id") else None
                if (
                    defaults.get("id")
                    and str(defaults.get("quarter_no") or "").strip()
                    and int(defaults.get("mortgage_month") or 0) == int(mortgage_month)
                    and existing_year == record_year
                ):
                    auto_month_no = str(defaults.get("quarter_no") or "").strip()
                else:
                    auto_month_no = database_module.get_next_mortgage_month_no(record_year, mortgage_month)
                quarter_no = st.text_input(
                    "Mortgage month sequence",
                    value=auto_month_no,
                    placeholder="Auto-generated",
                    key=f"{prefix}_quarter_no",
                    disabled=True,
                    help="Auto-generated based on selected attribution month.",
                )
            else:
                st.session_state.pop(f"{prefix}_quarter_no", None)
                st.empty()
        with row1[5]:
            customer_name = st.text_input(
                "Customer",
                value=str(defaults.get("customer_name") or ""),
                key=f"{prefix}_customer_name",
            )
        with row1[6]:
            st.selectbox(
                "Developer",
                options=developer_options,
                format_func=lambda value: (
                    "Select developer" if value == "" else "+ Add developer" if value == ADD_DEVELOPER_OPTION else value
                ),
                key=developer_picker_key,
                on_change=_handle_option_picker_change,
                args=("Developer name", "developer", f"{prefix}_developer_name"),
            )
            developer_name = str(st.session_state.get(f"{prefix}_developer_name") or "").strip()
        with row1[7]:
            status = st.selectbox(
                "Record status",
                options=list(WORK_RECORD_STATUSES),
                index=list(WORK_RECORD_STATUSES).index(default_status),
                format_func=lambda value: STATUS_LABELS.get(value, value),
                key=f"{prefix}_status",
            )

        row2 = st.columns([1.2, 1.2, 1.2, 1.2, 1.1, 1.1])
        with row2[0]:
            room_no = st.text_input(
                "Room no.",
                value=str(defaults.get("room_no") or ""),
                key=f"{prefix}_room_no",
            )
        with row2[1]:
            st.selectbox(
                "Bank",
                options=bank_options,
                format_func=lambda value: (
                    "Select bank" if value == "" else "+ Add bank" if value == ADD_BANK_OPTION else value
                ),
                key=bank_picker_key,
                on_change=_handle_option_picker_change,
                args=("Bank name", "bank", f"{prefix}_bank_name"),
            )
            bank_name = str(st.session_state.get(f"{prefix}_bank_name") or "").strip()
        with row2[2]:
            record_date = st.date_input(
                "Record date *",
                value=_parse_date(str(defaults.get("record_date") or "")),
                key=f"{prefix}_record_date",
                help="Payroll reporting uses this date by default unless attribution month is explicitly set.",
            )
        with row2[3]:
            has_sign_end = st.checkbox(
                "Fill sign end date",
                value=bool(sign_end_raw),
                key=f"{prefix}_has_sign_end",
            )
            sign_end_date = st.date_input(
                "Sign end date",
                value=_parse_date(sign_end_raw),
                disabled=not has_sign_end,
                key=f"{prefix}_sign_end_date",
            )
        with row2[4]:
            contract_options = ["No", "Yes"]
            contract_index = 1 if bool(defaults.get("has_contract_fee")) else 0
            contract_value = st.selectbox(
                "Has contract fee",
                options=contract_options,
                index=contract_index,
                key=f"{prefix}_contract_flag",
            )
        with row2[5]:
            has_payment_date = st.checkbox(
                "Fill payment date",
                value=bool(payment_date_raw),
                key=f"{prefix}_has_payment_date",
            )
            payment_date = st.date_input(
                "Payment date",
                value=_parse_date(payment_date_raw),
                disabled=not has_payment_date,
                key=f"{prefix}_payment_date",
            )

        row3 = st.columns(4)
        with row3[0]:
            gross_income = st.number_input(
                "Gross income",
                min_value=0.0,
                value=float(defaults.get("gross_income") or 0),
                step=100.0,
                format="%.2f",
                key=f"{prefix}_gross_income",
            )
        with row3[1]:
            lawyer_fee = st.number_input(
                "Lawyer fee",
                min_value=0.0,
                value=float(defaults.get("lawyer_fee") or 0),
                step=50.0,
                format="%.2f",
                key=f"{prefix}_lawyer_fee",
            )
        with row3[2]:
            notary_fee = st.number_input(
                "Notary fee",
                min_value=0.0,
                value=float(defaults.get("notary_fee") or 0),
                step=50.0,
                format="%.2f",
                key=f"{prefix}_notary_fee",
            )
        with row3[3]:
            permit_fee = st.number_input(
                "Permit fee",
                min_value=0.0,
                value=float(defaults.get("permit_fee") or 0),
                step=50.0,
                format="%.2f",
                key=f"{prefix}_permit_fee",
            )

        remarks = st.text_area(
            "Remarks",
            value=str(defaults.get("remarks") or ""),
            height=90,
            key=f"{prefix}_remarks",
        )

        allow_duplicate = st.checkbox(
            "Allow duplicate numbering",
            value=False,
            key=f"{prefix}_allow_duplicate",
            help="Enable this when auto-generated mortgage numbers duplicate an existing record for the same employee.",
        )
        keep_adding = st.checkbox(
            "Continue adding after save",
            value=True,
            key=f"{prefix}_keep_adding",
        )

    return {
        "employee_id": employee_id,
        "record_date": record_date.isoformat(),
        "record_type": record_type,
        "status": status,
        "base_no": base_no.strip(),
        "mortgage_month": mortgage_month,
        "quarter_no": quarter_no.strip(),
        "customer_name": customer_name.strip(),
        "developer_name": developer_name.strip(),
        "bank_name": bank_name.strip(),
        "room_no": room_no.strip(),
        "sign_start_date": record_date.isoformat(),
        "sign_end_date": _to_optional_date(sign_end_date, has_sign_end),
        "has_contract_fee": contract_value == "Yes",
        "gross_income": gross_income,
        "lawyer_fee": lawyer_fee,
        "notary_fee": notary_fee,
        "permit_fee": permit_fee,
        "payment_date": _to_optional_date(payment_date, has_payment_date),
        "remarks": remarks.strip(),
        "_allow_duplicate": allow_duplicate,
        "_keep_adding": keep_adding,
    }


def _build_date_filters(year_value: int | None, month_value: int | None):
    """Return record-date filters and period label for the current selection."""
    if year_value is None:
        if month_value is not None:
            return None, None, f"Attribution month {month_value} across all years"
        return None, None, "All periods"
    if month_value is not None:
        label, start_date, end_date = database_module.get_period_range("month", year_value, month_value)
        return start_date, end_date, label
    start_date = date(year_value, 1, 1).isoformat()
    end_date = date(year_value, 12, 31).isoformat()
    return start_date, end_date, f"{year_value}"


st.title("📝 Work Records")

if "wr_edit_id" not in st.session_state:
    st.session_state.wr_edit_id = None
if "wr_add_defaults" not in st.session_state:
    st.session_state.wr_add_defaults = {}
if "wr_last_record" not in st.session_state:
    st.session_state.wr_last_record = {}

employees = database_module.get_all_employees()

if not employees:
    st.info("No employee data found. Add employees in **👥 Employee Management** before creating work records.")
    render_footer()
    st.stop()

st.caption(
    "Primary workflow: upload an English Sheet1 Excel template and import into database for statistics and payroll."
    " Make sure each employee has a matching sign label for the Excel 'sign' column."
)

if "wr_import_feedback" in st.session_state:
    _fb = st.session_state["wr_import_feedback"]
    if _fb.get("imported_count", 0) > 0:
        st.success(f"Imported {_fb['imported_count']} work records.")
    if _fb.get("skipped_empty_rows", 0) > 0:
        st.info(f"Skipped {_fb['skipped_empty_rows']} empty rows.")
    for item in _fb.get("warnings") or []:
        row_part = f"Row {item['row']}" if item.get("row") else "Import"
        st.warning(f"{row_part}: {item.get('message', '')}")
    for err in _fb.get("errors") or []:
        row_part = f"Row {err['row']}" if err.get("row") else "Import"
        st.warning(f"{row_part}: {err.get('message', '')}")

st.markdown("## Excel Import")
st.markdown(
    "Use the English **Sheet1** template headers (e.g., sign, customer_name, record_date)."
    " Payroll sheets are ignored."
)
uploaded_xlsx = st.file_uploader("Select .xlsx file", type=["xlsx"], key="wr_excel_upload")
if uploaded_xlsx is not None:
    st.session_state["wr_import_file_bytes"] = uploaded_xlsx.getvalue()
    st.session_state["wr_import_file_name"] = uploaded_xlsx.name

stored_file_bytes = st.session_state.get("wr_import_file_bytes")
stored_file_name = st.session_state.get("wr_import_file_name", "")

if stored_file_bytes:
    file_bar_col1, file_bar_col2 = st.columns([4, 1])
    with file_bar_col1:
        st.caption(f"Current staged file: {stored_file_name or 'unnamed.xlsx'}")
    with file_bar_col2:
        if st.button("Clear file", key="wr_clear_import_file", width="stretch"):
            st.session_state.pop("wr_import_file_bytes", None)
            st.session_state.pop("wr_import_file_name", None)
            st.session_state.pop("wr_import_feedback", None)
            st.rerun()

df_preview = None
read_err = None
if stored_file_bytes:
    try:
        df_preview = read_sheet1(stored_file_bytes)
    except Exception as exc:
        read_err = str(exc)

if read_err:
    st.error(f"Unable to read Excel: {read_err}")
elif df_preview is not None:
    miss = missing_required_columns(df_preview)
    if miss:
        st.error(f"Missing required columns: {', '.join(miss)}")
    analysis_result = analyze_work_records_from_dataframe(df_preview)
    if analysis_result.get("skipped_empty_rows", 0) > 0:
        st.info(f"Pre-check: {analysis_result['skipped_empty_rows']} empty rows will be skipped.")
    for item in analysis_result.get("warnings") or []:
        row_part = f"Row {item['row']}" if item.get("row") else "Pre-check"
        st.warning(f"{row_part}: {item.get('message', '')}")
    for err in analysis_result.get("errors") or []:
        row_part = f"Row {err['row']}" if err.get("row") else "Pre-check"
        st.error(f"{row_part}: {err.get('message', '')}")
    show_preview = normalize_dataframe_columns(df_preview)
    st.caption(f"Preview first 20 rows ({len(show_preview)} total)")
    st.dataframe(show_preview.head(20), width="stretch", hide_index=True)
    do_import = st.button(
        "Confirm import",
        type="primary",
        width="stretch",
        disabled=bool(miss) or bool(analysis_result.get("errors")),
        key="wr_confirm_import",
    )
    if do_import:
        try:
            result = import_work_records_from_bytes(stored_file_bytes)
            st.session_state.wr_import_feedback = result
            st.rerun()
        except Exception as exc:
            ErrorHandler.handle_exception(exc, "Import work records from Excel")

with st.expander("Single Entry (Optional)", expanded=False):
    toolbar_col1, toolbar_col2, toolbar_col3 = st.columns([1, 1, 4])
    with toolbar_col1:
        if st.button("🆕 Clear form", width="stretch", key="wr_clear_form"):
            st.session_state.wr_edit_id = None
            st.session_state.wr_add_defaults = {}
            st.rerun()
    with toolbar_col2:
        if st.button("📋 Reuse previous", width="stretch", key="wr_reuse_last"):
            if st.session_state.wr_last_record:
                st.session_state.wr_edit_id = None
                st.session_state.wr_add_defaults = dict(st.session_state.wr_last_record)
                st.rerun()
            else:
                st.info("No previous record available.")

    st.markdown("##### Add Record")
    add_form = _collect_record_form("wr_add", employees, st.session_state.wr_add_defaults)

    add_col1, add_col2, _ = st.columns([1, 1, 4])
    with add_col1:
        if st.button("✅ Save record", type="primary", width="stretch", key="wr_save_record"):
            try:
                payload = finalize_record_payload(add_form)
                duplicates = database_module.find_similar_work_records(
                    employee_id=int(payload["employee_id"]),
                    base_no=payload["base_no"],
                    mortgage_month=payload.get("mortgage_month"),
                    quarter_no=payload["quarter_no"],
                    record_year=extract_year(payload["record_date"]),
                )
                if duplicates and not add_form["_allow_duplicate"]:
                    st.error("Duplicate numbering found for this employee. Enable 'Allow duplicate numbering' to continue.")
                else:
                    database_module.add_work_record(payload)
                    st.session_state.wr_last_record = _get_prefill_values(payload)
                    if add_form["_keep_adding"]:
                        st.session_state.wr_add_defaults = _get_prefill_values(payload)
                    else:
                        st.session_state.wr_add_defaults = {}
                    st.success("Work record saved.")
                    st.rerun()
            except Exception as exc:
                ErrorHandler.handle_exception(exc, "Add work record")
    with add_col2:
        if st.button("💾 Save as draft", width="stretch", key="wr_save_draft"):
            try:
                draft_payload = dict(add_form)
                draft_payload["status"] = "draft"
                draft_payload = finalize_record_payload(draft_payload)
                database_module.add_work_record(draft_payload)
                st.session_state.wr_last_record = _get_prefill_values(draft_payload)
                st.session_state.wr_add_defaults = _get_prefill_values(draft_payload)
                st.success("Draft saved.")
                st.rerun()
            except Exception as exc:
                ErrorHandler.handle_exception(exc, "Save work record draft")

st.markdown("---")
st.markdown("## Record List")

all_records = database_module.get_work_records()
record_years = sorted(
    {
        int(record["record_date"][:4])
        for record in all_records
        if record.get("record_date") and len(str(record["record_date"])) >= 4
    },
    reverse=True,
)
current_year = date.today().year
if current_year not in record_years:
    record_years.insert(0, current_year)

filter_col1, filter_col2, filter_col3, filter_col4 = st.columns(4)
with filter_col1:
    employee_options = [0] + [emp["id"] for emp in employees]
    selected_employee = st.selectbox(
        "Filter by sign",
        options=employee_options,
        format_func=lambda emp_id: "All signs" if emp_id == 0 else next(
            (emp["name"] for emp in employees if emp["id"] == emp_id),
            str(emp_id),
        ),
        key="wr_filter_employee",
    )
with filter_col2:
    status_options = ["all"] + list(WORK_RECORD_STATUSES)
    selected_status = st.selectbox(
        "Filter by status",
        options=status_options,
        format_func=lambda value: "All statuses" if value == "all" else STATUS_LABELS.get(value, value),
        key="wr_filter_status",
    )
with filter_col3:
    type_options = ["all"] + list(WORK_RECORD_TYPES)
    selected_type = st.selectbox(
        "Filter by type",
        options=type_options,
        format_func=lambda value: "All types" if value == "all" else TYPE_LABELS.get(value, value),
        key="wr_filter_type",
    )
with filter_col4:
    selected_year = st.selectbox(
        "Filter by year",
        options=[None] + record_years,
        format_func=lambda value: "All years" if value is None else f"{value}",
        key="wr_filter_year",
    )

period_col1, period_col2 = st.columns([1, 3])
with period_col1:
    selected_month = st.selectbox(
        "Attribution month",
        options=[None] + list(range(1, 13)),
        format_func=lambda value: "All months" if value is None else f"{value:02d}",
        key="wr_filter_month",
    )
with period_col2:
    search_keyword = st.text_input(
        "Search",
        placeholder="number, customer, developer, remarks",
        key="wr_filter_search",
    )

start_date, end_date, active_period_label = _build_date_filters(
    selected_year,
    selected_month,
)

query_filters = {}
if selected_employee:
    query_filters["employee_id"] = selected_employee
if selected_status != "all":
    query_filters["status"] = selected_status
if selected_type != "all":
    query_filters["record_type"] = selected_type
if search_keyword.strip():
    query_filters["search"] = search_keyword.strip()
if selected_year is not None and selected_month is not None:
    query_filters["report_period_type"] = "month"
    query_filters["report_year"] = selected_year
    query_filters["report_period_value"] = selected_month
elif selected_month is not None:
    query_filters["mortgage_month"] = selected_month
if start_date and "report_period_type" not in query_filters:
    query_filters["start_date"] = start_date
if end_date and "report_period_type" not in query_filters:
    query_filters["end_date"] = end_date

records = database_module.get_work_records(query_filters)
records_df = pd.DataFrame(records)

if not records_df.empty:
    record_dates = pd.to_datetime(records_df["record_date"], errors="coerce")
    attributed_months = pd.to_numeric(records_df["mortgage_month"], errors="coerce")
    fallback_months = record_dates.dt.month.fillna(0)
    records_df["__sort_year"] = record_dates.dt.year.fillna(0).astype(int)
    records_df["__sort_month"] = attributed_months.fillna(fallback_months).fillna(0).astype(int)
    records_df["__sort_date"] = record_dates
    records_df = records_df.sort_values(
        by=["__sort_year", "__sort_month", "__sort_date", "id"],
        ascending=[True, True, True, True],
        kind="stable",
    ).reset_index(drop=True)

st.caption(f"Active period: {active_period_label}")

if records_df.empty:
    st.info("No work records under current filters.")
else:
    display_df = records_df.copy()
    display_df["record_type"] = display_df["record_type"].map(TYPE_LABELS).fillna(display_df["record_type"])
    display_df["status"] = display_df["status"].map(STATUS_LABELS).fillna(display_df["status"])
    display_df["has_contract_fee"] = display_df["has_contract_fee"].map({1: "Yes", 0: "No"})
    display_df["mortgage_month"] = display_df["mortgage_month"].map(
        lambda value: MONTH_LABELS.get(int(value), "—") if pd.notna(value) and str(value).strip() else "—"
    )
    display_df = display_df.rename(
        columns={
            "id": "ID",
            "base_no": "Mortgage Base No",
            "mortgage_month": "Attribution Month",
            "quarter_no": "Mortgage Month No",
            "customer_name": "Customer",
            "developer_name": "Developer",
            "room_no": "Room No",
            "bank_name": "Bank",
            "record_date": "Record Date",
            "sign_end_date": "Sign End Date",
            "employee_name": "Sign",
            "has_contract_fee": "Has Contract Fee",
            "remarks": "Remarks",
            "gross_income": "Gross Income",
            "lawyer_fee": "Lawyer Fee",
            "notary_fee": "Notary Fee",
            "permit_fee": "Permit Fee",
            "record_type": "Record Type",
            "payment_date": "Payment Date",
            "status": "Status",
        }
    )
    show_cols = [
        "Mortgage Base No",
        "Attribution Month",
        "Mortgage Month No",
        "Customer",
        "Developer",
        "Room No",
        "Bank",
        "Record Date",
        "Sign End Date",
        "Sign",
        "Has Contract Fee",
        "Remarks",
        "Gross Income",
        "Lawyer Fee",
        "Notary Fee",
        "Permit Fee",
        "Payment Date",
        "Status",
    ]
    st.dataframe(display_df[show_cols], width="stretch", hide_index=True)

    valid_df = records_df[records_df["status"] == "confirmed"].copy()
    mortgage_count = int((valid_df["record_type"] == "mortgage").sum()) if not valid_df.empty else 0
    contract_count = int((valid_df["has_contract_fee"] == 1).sum()) if not valid_df.empty else 0
    gross_income_total = float(valid_df["gross_income"].fillna(0).sum()) if not valid_df.empty else 0
    preview_col1, preview_col2, preview_col3, preview_col4 = st.columns(4)
    preview_col1.metric("Confirmed records", len(valid_df))
    preview_col2.metric("Mortgage count", mortgage_count)
    preview_col3.metric("Contract count", contract_count)
    preview_col4.metric("Gross income", f"¥ {gross_income_total:,.2f}")

    st.markdown("### Record Actions")
    record_options = records_df["id"].tolist()
    selected_record_id = st.selectbox(
        "Select record",
        options=record_options,
        format_func=lambda record_id: (
            f"{record_id} - "
            f"{records_df.loc[records_df['id'] == record_id, 'record_date'].iloc[0]} - "
            f"{records_df.loc[records_df['id'] == record_id, 'employee_name'].iloc[0]} - "
            f"{records_df.loc[records_df['id'] == record_id, 'customer_name'].iloc[0] or 'Unnamed customer'}"
        ),
        key="wr_selected_id",
    )
    action_col1, action_col2, action_col3 = st.columns(3)
    with action_col1:
        if st.button("✏️ Edit record", width="stretch"):
            st.session_state.wr_edit_id = int(selected_record_id)
            st.rerun()
    with action_col2:
        if st.button("🗑️ Mark invalid", width="stretch"):
            try:
                database_module.set_work_record_status(int(selected_record_id), "invalid")
                st.success("Record marked invalid.")
                if st.session_state.wr_edit_id == int(selected_record_id):
                    st.session_state.wr_edit_id = None
                st.rerun()
            except Exception as exc:
                ErrorHandler.handle_exception(exc, "Mark work record invalid")
    with action_col3:
        if st.button("♻️ Restore confirmed", width="stretch"):
            try:
                database_module.set_work_record_status(int(selected_record_id), "confirmed")
                st.success("Record restored to confirmed.")
                st.rerun()
            except Exception as exc:
                ErrorHandler.handle_exception(exc, "Restore work record")

if st.session_state.wr_edit_id is not None:
    edit_record = database_module.get_work_record(int(st.session_state.wr_edit_id))
    if edit_record:
        st.markdown("---")
        st.markdown(f"## Edit Record #{edit_record['id']}")
        edit_form = _collect_record_form("wr_edit", employees, edit_record)
        edit_col1, edit_col2 = st.columns(2)
        with edit_col1:
            if st.button("✅ Save changes", type="primary", width="stretch"):
                try:
                    payload = finalize_record_payload(edit_form, edit_record)
                    duplicates = database_module.find_similar_work_records(
                        employee_id=int(edit_form["employee_id"]),
                        base_no=payload["base_no"],
                        mortgage_month=payload.get("mortgage_month"),
                        quarter_no=payload["quarter_no"],
                        record_year=extract_year(payload["record_date"]),
                        exclude_id=int(edit_record["id"]),
                    )
                    if duplicates and not edit_form["_allow_duplicate"]:
                        st.error("Duplicate numbering found for this employee. Enable 'Allow duplicate numbering' to continue.")
                    else:
                        database_module.update_work_record(int(edit_record["id"]), payload)
                        st.success("Record updated.")
                        st.session_state.wr_edit_id = None
                        st.rerun()
                except Exception as exc:
                    ErrorHandler.handle_exception(exc, "Update work record")
        with edit_col2:
            if st.button("❌ Cancel edit", width="stretch"):
                st.session_state.wr_edit_id = None
                st.rerun()

_render_pending_option_dialog()

render_footer()
