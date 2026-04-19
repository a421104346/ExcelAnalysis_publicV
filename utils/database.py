"""
SQLite database module for employee management.
"""
import os
import sqlite3
from calendar import monthrange
from datetime import date, datetime
from typing import Optional, List, Dict, Any, Tuple
import config
from utils.logger import get_logger

logger = get_logger()

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), config.DB_DIR)
DB_PATH = os.path.join(DB_DIR, "employees.db")
WORK_RECORD_TYPES = ("mortgage", "other")
WORK_RECORD_STATUSES = ("draft", "confirmed", "invalid")
OPTION_CATEGORIES = ("bank", "developer")
_INITIALIZED_DB_PATH = ""


def _get_connection() -> sqlite3.Connection:
    """Get a SQLite connection, creating the database directory if needed."""
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _normalize_date(value: Any) -> str:
    """Convert supported date values to ISO text for SQLite storage."""
    if value in (None, ""):
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _normalize_bool(value: Any) -> int:
    """Convert common truthy values to SQLite integer flags."""
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, str):
        return int(value.strip().lower() in {"1", "true", "yes", "y"})
    return int(bool(value))


def _normalize_month(value: Any) -> Optional[int]:
    """Convert a month-like value into an integer month."""
    if value in (None, "", 0, "0"):
        return None
    try:
        month = int(value)
    except (TypeError, ValueError):
        return None
    if 1 <= month <= 12:
        return month
    return None


def _normalize_work_record_data(data: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize work record payload before insert or update."""
    record_type = str(data.get("record_type", "mortgage")).strip() or "mortgage"
    if record_type == "contract":
        record_type = "mortgage"
    if record_type not in WORK_RECORD_TYPES:
        record_type = "other"

    status = str(data.get("status", "confirmed")).strip() or "confirmed"
    if status not in WORK_RECORD_STATUSES:
        status = "draft"

    return {
        "employee_id": int(data["employee_id"]),
        "record_date": _normalize_date(data.get("record_date")),
        "record_type": record_type,
        "base_no": str(data.get("base_no", "")).strip(),
        "mortgage_month": _normalize_month(data.get("mortgage_month")),
        "quarter_no": str(data.get("quarter_no", "")).strip(),
        "customer_name": str(data.get("customer_name", "")).strip(),
        "developer_name": str(data.get("developer_name", "")).strip(),
        "bank_name": str(data.get("bank_name", "")).strip(),
        "room_no": str(data.get("room_no", "")).strip(),
        "sign_start_date": _normalize_date(data.get("sign_start_date")),
        "sign_end_date": _normalize_date(data.get("sign_end_date")),
        "marital_status": str(data.get("marital_status", "")).strip(),
        "has_contract_fee": _normalize_bool(data.get("has_contract_fee", 0)),
        "gross_income": float(data.get("gross_income") or 0),
        "lawyer_fee": float(data.get("lawyer_fee") or 0),
        "notary_fee": float(data.get("notary_fee") or 0),
        "subsidy_fee": float(data.get("subsidy_fee") or 0),
        "permit_fee": float(data.get("permit_fee") or 0),
        "payment_date": _normalize_date(data.get("payment_date")),
        "remarks": str(data.get("remarks", "")).strip(),
        "status": status,
    }


def _ensure_table_columns(
    conn: sqlite3.Connection,
    table_name: str,
    column_definitions: Dict[str, str],
):
    """Add newly introduced columns to an existing SQLite table."""
    existing_columns = {
        row["name"]
        for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    }
    for column_name, sql_type in column_definitions.items():
        if column_name not in existing_columns:
            conn.execute(
                f"ALTER TABLE {table_name} ADD COLUMN {column_name} {sql_type}"
            )


def get_period_range(period_type: str, year: int, period_value: int) -> Tuple[str, str, str]:
    """Return label, start date, and end date for a month or quarter."""
    if period_type == "month":
        month = max(1, min(12, int(period_value)))
        start = date(int(year), month, 1)
        end = date(int(year), month, monthrange(int(year), month)[1])
        label = f"{year}-{month:02d}"
        return label, start.isoformat(), end.isoformat()

    quarter = max(1, min(4, int(period_value)))
    start_month = (quarter - 1) * 3 + 1
    start = date(int(year), start_month, 1)
    end_month = start_month + 2
    end = date(int(year), end_month, monthrange(int(year), end_month)[1])
    label = f"{year}-Q{quarter}"
    return label, start.isoformat(), end.isoformat()


def _get_period_months(period_type: str, period_value: int) -> List[int]:
    """Return the covered month numbers for a month or quarter."""
    if period_type == "month":
        return [max(1, min(12, int(period_value)))]

    quarter = max(1, min(4, int(period_value)))
    start_month = (quarter - 1) * 3 + 1
    return [start_month, start_month + 1, start_month + 2]


def _build_reporting_period_filter(period_type: str, year: int, period_value: int) -> Tuple[str, List[Any]]:
    """Build a reporting-period filter using the explicit attribution month when present."""
    months = _get_period_months(period_type, int(period_value))
    month_placeholders = ", ".join(["?"] * len(months))
    condition = (
        "SUBSTR(wr.record_date, 1, 4) = ? "
        f"AND COALESCE(wr.mortgage_month, CAST(strftime('%m', wr.record_date) AS INTEGER)) IN ({month_placeholders})"
    )
    params: List[Any] = [str(int(year)), *months]
    return condition, params


def _build_work_record_filters(filters: Optional[Dict[str, Any]] = None) -> Tuple[str, List[Any]]:
    """Build SQL WHERE filters for work record queries."""
    filters = filters or {}
    conditions = []
    params: List[Any] = []

    if filters.get("employee_id") is not None:
        conditions.append("wr.employee_id = ?")
        params.append(int(filters["employee_id"]))

    if filters.get("record_type"):
        conditions.append("wr.record_type = ?")
        params.append(str(filters["record_type"]))

    if filters.get("mortgage_month") is not None:
        conditions.append("wr.mortgage_month = ?")
        params.append(int(filters["mortgage_month"]))

    if filters.get("status"):
        conditions.append("wr.status = ?")
        params.append(str(filters["status"]))

    if filters.get("exclude_status"):
        conditions.append("wr.status != ?")
        params.append(str(filters["exclude_status"]))

    if filters.get("has_contract_fee") is not None:
        conditions.append("wr.has_contract_fee = ?")
        params.append(_normalize_bool(filters["has_contract_fee"]))

    if filters.get("start_date"):
        conditions.append("wr.record_date >= ?")
        params.append(_normalize_date(filters["start_date"]))

    if filters.get("end_date"):
        conditions.append("wr.record_date <= ?")
        params.append(_normalize_date(filters["end_date"]))

    if (
        filters.get("report_period_type")
        and filters.get("report_year") is not None
        and filters.get("report_period_value") is not None
    ):
        report_condition, report_params = _build_reporting_period_filter(
            str(filters["report_period_type"]),
            int(filters["report_year"]),
            int(filters["report_period_value"]),
        )
        conditions.append(report_condition)
        params.extend(report_params)

    if filters.get("search"):
        search_value = f"%{str(filters['search']).strip()}%"
        conditions.append(
            "("
            "wr.base_no LIKE ? OR wr.quarter_no LIKE ? OR wr.customer_name LIKE ? OR "
            "wr.developer_name LIKE ? OR wr.bank_name LIKE ? OR wr.room_no LIKE ? OR "
            "wr.remarks LIKE ? OR e.name LIKE ?"
            ")"
        )
        params.extend([search_value] * 8)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    return where_clause, params


def init_db():
    """Initialize required tables if they don't exist."""
    global _INITIALIZED_DB_PATH
    if _INITIALIZED_DB_PATH == DB_PATH and os.path.exists(DB_PATH):
        return

    conn = _get_connection()
    try:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS employees (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                bank_account TEXT DEFAULT '',
                base_salary REAL DEFAULT 0,
                mortgage_unit_price REAL DEFAULT 0,
                contract_unit_price REAL DEFAULT 0,
                social_insurance REAL DEFAULT 0,
                housing_fund REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS option_values (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                category TEXT NOT NULL,
                value TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(category, value)
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS work_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_id INTEGER NOT NULL,
                record_date TEXT NOT NULL,
                record_type TEXT NOT NULL DEFAULT 'mortgage',
                base_no TEXT DEFAULT '',
                mortgage_month INTEGER,
                quarter_no TEXT DEFAULT '',
                customer_name TEXT DEFAULT '',
                developer_name TEXT DEFAULT '',
                bank_name TEXT DEFAULT '',
                room_no TEXT DEFAULT '',
                sign_start_date TEXT DEFAULT '',
                sign_end_date TEXT DEFAULT '',
                marital_status TEXT DEFAULT '',
                has_contract_fee INTEGER DEFAULT 0,
                gross_income REAL DEFAULT 0,
                lawyer_fee REAL DEFAULT 0,
                notary_fee REAL DEFAULT 0,
                subsidy_fee REAL DEFAULT 0,
                permit_fee REAL DEFAULT 0,
                payment_date TEXT DEFAULT '',
                remarks TEXT DEFAULT '',
                status TEXT NOT NULL DEFAULT 'confirmed',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(employee_id) REFERENCES employees(id)
            )
        """)
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_work_records_employee_date "
            "ON work_records(employee_id, record_date)"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_work_records_status_date "
            "ON work_records(status, record_date)"
        )
        _ensure_table_columns(
            conn,
            "employees",
            {
                "sign_label": "TEXT DEFAULT ''",
            },
        )
        _ensure_table_columns(
            conn,
            "option_values",
            {
                "is_active": "INTEGER NOT NULL DEFAULT 1",
            },
        )
        conn.execute(
            "UPDATE option_values SET is_active = 1 WHERE is_active IS NULL"
        )
        _ensure_table_columns(
            conn,
            "work_records",
            {
                "mortgage_month": "INTEGER",
                "permit_fee": "REAL DEFAULT 0",
            },
        )
        conn.execute(
            "UPDATE work_records SET record_type = 'mortgage', has_contract_fee = 1 "
            "WHERE record_type = 'contract'"
        )
        conn.execute(
            "UPDATE work_records "
            "SET mortgage_month = CAST(strftime('%m', record_date) AS INTEGER) "
            "WHERE record_type = 'mortgage' "
            "AND COALESCE(mortgage_month, 0) = 0 "
            "AND TRIM(record_date) != ''"
        )
        conn.commit()
        _INITIALIZED_DB_PATH = DB_PATH
        logger.info("Database initialized successfully")
    finally:
        conn.close()


def get_all_employees() -> List[Dict[str, Any]]:
    """Retrieve all employees ordered by id."""
    conn = _get_connection()
    try:
        rows = conn.execute(
            "SELECT * FROM employees ORDER BY id"
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def get_employee(employee_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve a single employee by id."""
    conn = _get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM employees WHERE id = ?", (employee_id,)
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def match_employee_id_by_sign_text(sign_text: str) -> Optional[int]:
    """
    Resolve Excel `sign` column value to employee ID.
    Prefer exact sign_label match, then exact name match.
    """
    token = str(sign_text or "").strip()
    if not token:
        return None
    init_db()
    employees = get_all_employees()
    for emp in employees:
        if str(emp.get("sign_label") or "").strip() == token:
            return int(emp["id"])
    for emp in employees:
        if str(emp.get("name") or "").strip() == token:
            return int(emp["id"])
    return None


def add_employee(data: Dict[str, Any]) -> int:
    """Insert a new employee and return the new id."""
    conn = _get_connection()
    try:
        cursor = conn.execute(
            """INSERT INTO employees
               (name, sign_label, bank_account, base_salary, mortgage_unit_price,
                contract_unit_price, social_insurance, housing_fund)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                data["name"],
                str(data.get("sign_label", "")).strip(),
                data.get("bank_account", ""),
                data.get("base_salary", 0),
                data.get("mortgage_unit_price", 0),
                data.get("contract_unit_price", 0),
                data.get("social_insurance", 0),
                data.get("housing_fund", 0),
            ),
        )
        conn.commit()
        new_id = cursor.lastrowid
        logger.info(f"Employee added: id={new_id}, name={data['name']}")
        return new_id
    finally:
        conn.close()


def update_employee(employee_id: int, data: Dict[str, Any]) -> bool:
    """Update an existing employee. Returns True if a row was affected."""
    conn = _get_connection()
    try:
        cursor = conn.execute(
            """UPDATE employees SET
               name = ?, sign_label = ?, bank_account = ?, base_salary = ?,
               mortgage_unit_price = ?, contract_unit_price = ?,
               social_insurance = ?, housing_fund = ?,
               updated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (
                data["name"],
                str(data.get("sign_label", "")).strip(),
                data.get("bank_account", ""),
                data.get("base_salary", 0),
                data.get("mortgage_unit_price", 0),
                data.get("contract_unit_price", 0),
                data.get("social_insurance", 0),
                data.get("housing_fund", 0),
                employee_id,
            ),
        )
        conn.commit()
        updated = cursor.rowcount > 0
        if updated:
            logger.info(f"Employee updated: id={employee_id}")
        return updated
    finally:
        conn.close()


def delete_employee(employee_id: int) -> bool:
    """Delete an employee by id. Returns True if a row was deleted."""
    conn = _get_connection()
    try:
        cursor = conn.execute(
            "DELETE FROM employees WHERE id = ?", (employee_id,)
        )
        conn.commit()
        deleted = cursor.rowcount > 0
        if deleted:
            logger.info(f"Employee deleted: id={employee_id}")
        return deleted
    finally:
        conn.close()


def get_option_values(category: str, active_only: bool = True) -> List[str]:
    """Return persisted option values for a category."""
    if category not in OPTION_CATEGORIES:
        return []

    init_db()
    conn = _get_connection()
    try:
        query = [
            "SELECT value",
            "FROM option_values",
            "WHERE category = ?",
        ]
        params: List[Any] = [category]
        if active_only:
            query.append("AND is_active = 1")
        query.append("ORDER BY value COLLATE NOCASE ASC")
        rows = conn.execute(" ".join(query), params).fetchall()
        return [str(row["value"]).strip() for row in rows if str(row["value"]).strip()]
    finally:
        conn.close()


def add_option_value(category: str, value: str) -> bool:
    """Persist a selectable option value for later reuse."""
    normalized_value = str(value or "").strip()
    if category not in OPTION_CATEGORIES or not normalized_value:
        return False

    init_db()
    conn = _get_connection()
    try:
        conn.execute(
            """UPDATE option_values
               SET is_active = 1
               WHERE category = ? AND value = ?""",
            (category, normalized_value),
        )
        cursor = conn.execute(
            """INSERT OR IGNORE INTO option_values (category, value, is_active)
               VALUES (?, ?, 1)""",
            (category, normalized_value),
        )
        conn.commit()
        return cursor.rowcount > 0 or conn.total_changes > 0
    finally:
        conn.close()


def delete_option_value(category: str, value: str) -> bool:
    """Hide a selectable option value from later reuse."""
    normalized_value = str(value or "").strip()
    if category not in OPTION_CATEGORIES or not normalized_value:
        return False

    init_db()
    conn = _get_connection()
    try:
        cursor = conn.execute(
            """UPDATE option_values
               SET is_active = 0
               WHERE category = ? AND value = ?""",
            (category, normalized_value),
        )
        if cursor.rowcount == 0:
            conn.execute(
                """INSERT OR IGNORE INTO option_values (category, value, is_active)
                   VALUES (?, ?, 0)""",
                (category, normalized_value),
            )
        conn.commit()
        return True
    finally:
        conn.close()


def add_work_record(data: Dict[str, Any]) -> int:
    """Insert a work record and return the new id."""
    payload = _normalize_work_record_data(data)
    conn = _get_connection()
    try:
        cursor = conn.execute(
            """INSERT INTO work_records (
               employee_id, record_date, record_type, base_no, mortgage_month, quarter_no,
               customer_name, developer_name, bank_name, room_no,
               sign_start_date, sign_end_date, marital_status, has_contract_fee,
               gross_income, lawyer_fee, notary_fee, subsidy_fee, permit_fee,
               payment_date, remarks, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                payload["employee_id"],
                payload["record_date"],
                payload["record_type"],
                payload["base_no"],
                payload["mortgage_month"],
                payload["quarter_no"],
                payload["customer_name"],
                payload["developer_name"],
                payload["bank_name"],
                payload["room_no"],
                payload["sign_start_date"],
                payload["sign_end_date"],
                payload["marital_status"],
                payload["has_contract_fee"],
                payload["gross_income"],
                payload["lawyer_fee"],
                payload["notary_fee"],
                payload["subsidy_fee"],
                payload["permit_fee"],
                payload["payment_date"],
                payload["remarks"],
                payload["status"],
            ),
        )
        conn.commit()
        new_id = cursor.lastrowid
        logger.info(f"Work record added: id={new_id}, employee_id={payload['employee_id']}")
        return new_id
    finally:
        conn.close()


def get_next_mortgage_base_no() -> str:
    """Return the next sequential mortgage base number as text."""
    init_db()
    conn = _get_connection()
    try:
        row = conn.execute(
            """SELECT COALESCE(MAX(CAST(base_no AS INTEGER)), 0) AS max_base_no
               FROM work_records
               WHERE record_type = 'mortgage'
                 AND TRIM(base_no) != ''
                 AND base_no GLOB '[0-9]*'"""
        ).fetchone()
        next_value = int(row["max_base_no"] or 0) + 1
        return str(next_value)
    finally:
        conn.close()


def get_next_mortgage_month_no(record_year: int, mortgage_month: int) -> str:
    """Return the next sequential mortgage number within a month of a year."""
    normalized_month = _normalize_month(mortgage_month)
    if normalized_month is None:
        return ""

    init_db()
    conn = _get_connection()
    try:
        row = conn.execute(
            """SELECT COALESCE(MAX(CAST(quarter_no AS INTEGER)), 0) AS max_month_no
               FROM work_records
               WHERE record_type = 'mortgage'
                 AND mortgage_month = ?
                 AND SUBSTR(record_date, 1, 4) = ?
                 AND TRIM(quarter_no) != ''
                 AND quarter_no GLOB '[0-9]*'""",
            (normalized_month, str(int(record_year))),
        ).fetchone()
        next_value = int(row["max_month_no"] or 0) + 1
        return str(next_value)
    finally:
        conn.close()


def update_work_record(record_id: int, data: Dict[str, Any]) -> bool:
    """Update an existing work record."""
    payload = _normalize_work_record_data(data)
    conn = _get_connection()
    try:
        cursor = conn.execute(
            """UPDATE work_records SET
               employee_id = ?, record_date = ?, record_type = ?, base_no = ?, mortgage_month = ?, quarter_no = ?,
               customer_name = ?, developer_name = ?, bank_name = ?, room_no = ?,
               sign_start_date = ?, sign_end_date = ?, marital_status = ?, has_contract_fee = ?,
               gross_income = ?, lawyer_fee = ?, notary_fee = ?, subsidy_fee = ?, permit_fee = ?,
               payment_date = ?, remarks = ?, status = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (
                payload["employee_id"],
                payload["record_date"],
                payload["record_type"],
                payload["base_no"],
                payload["mortgage_month"],
                payload["quarter_no"],
                payload["customer_name"],
                payload["developer_name"],
                payload["bank_name"],
                payload["room_no"],
                payload["sign_start_date"],
                payload["sign_end_date"],
                payload["marital_status"],
                payload["has_contract_fee"],
                payload["gross_income"],
                payload["lawyer_fee"],
                payload["notary_fee"],
                payload["subsidy_fee"],
                payload["permit_fee"],
                payload["payment_date"],
                payload["remarks"],
                payload["status"],
                record_id,
            ),
        )
        conn.commit()
        updated = cursor.rowcount > 0
        if updated:
            logger.info(f"Work record updated: id={record_id}")
        return updated
    finally:
        conn.close()


def get_work_record(record_id: int) -> Optional[Dict[str, Any]]:
    """Retrieve a single work record by id."""
    conn = _get_connection()
    try:
        row = conn.execute(
            """SELECT wr.*, e.name AS employee_name
               FROM work_records wr
               LEFT JOIN employees e ON e.id = wr.employee_id
               WHERE wr.id = ?""",
            (record_id,),
        ).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def get_work_records(filters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    """Retrieve work records with optional filters."""
    conn = _get_connection()
    try:
        where_clause, params = _build_work_record_filters(filters)
        rows = conn.execute(
            f"""SELECT wr.*, e.name AS employee_name
                FROM work_records wr
                LEFT JOIN employees e ON e.id = wr.employee_id
                {where_clause}
                ORDER BY wr.record_date DESC, wr.id DESC""",
            params,
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()


def set_work_record_status(record_id: int, status: str) -> bool:
    """Update the status of a work record."""
    status = status if status in WORK_RECORD_STATUSES else "draft"
    conn = _get_connection()
    try:
        cursor = conn.execute(
            """UPDATE work_records
               SET status = ?, updated_at = CURRENT_TIMESTAMP
               WHERE id = ?""",
            (status, record_id),
        )
        conn.commit()
        updated = cursor.rowcount > 0
        if updated:
            logger.info(f"Work record status updated: id={record_id}, status={status}")
        return updated
    finally:
        conn.close()


def get_work_record_summary(
    employee_id: Optional[int] = None,
    start_date: Optional[Any] = None,
    end_date: Optional[Any] = None,
    status: str = "confirmed",
    period_type: Optional[str] = None,
    period_year: Optional[int] = None,
    period_value: Optional[int] = None,
) -> Dict[str, Any]:
    """Return aggregated salary-oriented metrics for work records."""
    filters: Dict[str, Any] = {"status": status}
    if employee_id is not None:
        filters["employee_id"] = employee_id
    if period_type and period_year is not None and period_value is not None:
        filters["report_period_type"] = period_type
        filters["report_year"] = int(period_year)
        filters["report_period_value"] = int(period_value)
    else:
        if start_date:
            filters["start_date"] = start_date
        if end_date:
            filters["end_date"] = end_date

    conn = _get_connection()
    try:
        where_clause, params = _build_work_record_filters(filters)
        row = conn.execute(
            f"""SELECT
                    COUNT(*) AS total_records,
                    SUM(CASE WHEN wr.record_type = 'mortgage' THEN 1 ELSE 0 END) AS mortgage_count,
                    SUM(CASE WHEN wr.has_contract_fee = 1 THEN 1 ELSE 0 END) AS contract_count,
                    COALESCE(SUM(wr.gross_income), 0) AS gross_income_total,
                    COALESCE(SUM(wr.lawyer_fee), 0) AS lawyer_fee_total,
                    COALESCE(SUM(wr.notary_fee), 0) AS notary_fee_total,
                    COALESCE(SUM(wr.subsidy_fee), 0) AS subsidy_fee_total,
                    COALESCE(SUM(wr.permit_fee), 0) AS permit_fee_total
                FROM work_records wr
                LEFT JOIN employees e ON e.id = wr.employee_id
                {where_clause}""",
            params,
        ).fetchone()
        return dict(row) if row else {
            "total_records": 0,
            "mortgage_count": 0,
            "contract_count": 0,
            "gross_income_total": 0,
            "lawyer_fee_total": 0,
            "notary_fee_total": 0,
            "subsidy_fee_total": 0,
            "permit_fee_total": 0,
        }
    finally:
        conn.close()


def find_similar_work_records(
    employee_id: int,
    base_no: str = "",
    mortgage_month: Optional[int] = None,
    quarter_no: str = "",
    record_year: Optional[int] = None,
    exclude_id: Optional[int] = None,
) -> List[Dict[str, Any]]:
    """Return possible duplicate work records by employee and numbering."""
    conditions = ["wr.employee_id = ?"]
    params: List[Any] = [employee_id]
    duplicate_conditions: List[str] = []
    duplicate_params: List[Any] = []

    if base_no.strip():
        duplicate_conditions.append("wr.base_no = ?")
        duplicate_params.append(base_no.strip())

    normalized_month = _normalize_month(mortgage_month)

    if quarter_no.strip():
        month_number_conditions = ["wr.quarter_no = ?"]
        month_number_params: List[Any] = [quarter_no.strip()]
        if normalized_month is not None:
            month_number_conditions.append("wr.mortgage_month = ?")
            month_number_params.append(normalized_month)
        if record_year is not None:
            month_number_conditions.append("SUBSTR(wr.record_date, 1, 4) = ?")
            month_number_params.append(str(int(record_year)))
        duplicate_conditions.append(f"({' AND '.join(month_number_conditions)})")
        duplicate_params.extend(month_number_params)

    if exclude_id is not None:
        conditions.append("wr.id != ?")
        params.append(int(exclude_id))

    if not duplicate_conditions:
        return []

    conditions.append(f"({' OR '.join(duplicate_conditions)})")
    params.extend(duplicate_params)

    conn = _get_connection()
    try:
        rows = conn.execute(
            f"""SELECT wr.*, e.name AS employee_name
                FROM work_records wr
                LEFT JOIN employees e ON e.id = wr.employee_id
                WHERE {' AND '.join(conditions)}
                ORDER BY wr.record_date DESC, wr.id DESC""",
            params,
        ).fetchall()
        return [dict(row) for row in rows]
    finally:
        conn.close()
