import os
import tempfile
import unittest

import pandas as pd

from utils import database as database_module
from utils.work_record_excel_import import (
    analyze_work_records_from_dataframe,
    has_contract_from_excel_cell,
    import_work_records_from_dataframe,
    missing_required_columns,
    normalize_dataframe_columns,
)


class WorkRecordExcelImportTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_dir = database_module.DB_DIR
        self.original_db_path = database_module.DB_PATH
        self.original_initialized_path = database_module._INITIALIZED_DB_PATH

        database_module.DB_DIR = self.temp_dir.name
        database_module.DB_PATH = os.path.join(self.temp_dir.name, "employees.db")
        database_module._INITIALIZED_DB_PATH = ""
        database_module.init_db()
        self.employee_id = database_module.add_employee(
            {"name": "Test Employee", "sign_label": "TS"}
        )

    def tearDown(self):
        database_module.DB_DIR = self.original_db_dir
        database_module.DB_PATH = self.original_db_path
        database_module._INITIALIZED_DB_PATH = self.original_initialized_path
        self.temp_dir.cleanup()

    def test_has_contract_from_excel_cell(self):
        self.assertEqual(has_contract_from_excel_cell("Yes"), 1)
        self.assertEqual(has_contract_from_excel_cell("No"), 0)
        self.assertEqual(has_contract_from_excel_cell(None), 0)

    def test_missing_required_columns(self):
        df = pd.DataFrame({"sign": ["TS"], "customer_name": ["Alice"]})
        self.assertEqual(missing_required_columns(df), ["record_date"])

    def test_normalize_column_headers_strip(self):
        df = pd.DataFrame([[1]], columns=[" sign "])
        out = normalize_dataframe_columns(df)
        self.assertIn("sign", out.columns)

    def test_import_one_row_via_sign_label(self):
        df = pd.DataFrame(
            [
                {
                    "sign": "TS",
                    "customer_name": "Customer A",
                    "record_date": pd.Timestamp("2026-02-15"),
                    "has_contract_fee": "Yes",
                    "subsidy_fee": 100.0,
                    "lawyer_fee": 50.0,
                    "notary_fee": 20.0,
                }
            ]
        )
        result = import_work_records_from_dataframe(df)
        self.assertEqual(result["imported_count"], 1)
        self.assertEqual(result["errors"], [])
        rec = database_module.get_work_record(result["imported_ids"][0])
        self.assertEqual(rec["customer_name"], "Customer A")
        self.assertEqual(rec["subsidy_fee"], 100.0)
        self.assertEqual(rec["lawyer_fee"], 50.0)
        self.assertEqual(rec["notary_fee"], 20.0)
        self.assertEqual(rec["mortgage_month"], 2)
        self.assertEqual(rec["has_contract_fee"], 1)

    def test_analyze_reports_unmatched_sign_before_import(self):
        df = pd.DataFrame(
            [{"sign": "NEW_SIGN", "customer_name": "Alice", "record_date": "2026-01-10"}]
        )
        result = analyze_work_records_from_dataframe(df)
        self.assertEqual(result["errors"], [])
        self.assertTrue(
            any("No employee currently matches sign" in item.get("message", "") for item in result["warnings"])
        )

    def test_analyze_refreshes_after_employee_added(self):
        df = pd.DataFrame(
            [{"sign": "NEW_SIGN", "customer_name": "Alice", "record_date": "2026-01-10"}]
        )
        before_result = analyze_work_records_from_dataframe(df)
        self.assertTrue(before_result["warnings"])
        database_module.add_employee({"name": "Formal Employee", "sign_label": "NEW_SIGN"})
        after_result = analyze_work_records_from_dataframe(df)
        self.assertEqual(after_result["warnings"], [])

    def test_skip_empty_rows(self):
        df = pd.DataFrame(
            [
                {"sign": "", "customer_name": "", "record_date": ""},
                {"sign": "TS", "customer_name": "Bob", "record_date": "2026-01-10"},
            ]
        )
        result = import_work_records_from_dataframe(df)
        self.assertEqual(result["skipped_empty_rows"], 1)
        self.assertEqual(result["imported_count"], 1)

    def test_empty_record_date_reports_empty_message(self):
        df = pd.DataFrame([{"sign": "TS", "customer_name": "Bob", "record_date": ""}])
        result = analyze_work_records_from_dataframe(df)
        self.assertEqual(
            result["errors"],
            [{"row": 2, "message": "'record_date' is empty"}],
        )

    def test_invalid_record_date_reports_invalid_format_message(self):
        df = pd.DataFrame([{"sign": "TS", "customer_name": "Bob", "record_date": "not-a-date"}])
        result = analyze_work_records_from_dataframe(df)
        self.assertEqual(
            result["errors"],
            [{"row": 2, "message": "'record_date' has invalid date format"}],
        )

    def test_unmatched_sign_auto_creates_placeholder_employee(self):
        df = pd.DataFrame(
            [{"sign": "NO_MATCH", "customer_name": "Carol", "record_date": "2026-01-11"}]
        )
        result = import_work_records_from_dataframe(df)
        self.assertEqual(result["imported_count"], 1)
        self.assertEqual(result["errors"], [])
        self.assertTrue(
            any("placeholder employee" in w.get("message", "") for w in result["warnings"])
        )
        created_emp = next(
            emp for emp in database_module.get_all_employees()
            if emp["sign_label"] == "NO_MATCH"
        )
        self.assertEqual(created_emp["name"], "placeholder-NO_MATCH")

    def test_match_employee_by_full_name_when_sign_label_empty(self):
        database_module.add_employee({"name": "User Four", "sign_label": ""})
        df = pd.DataFrame(
            [{"sign": "User Four", "customer_name": "Dan", "record_date": "2026-04-01"}]
        )
        result = import_work_records_from_dataframe(df)
        self.assertEqual(result["imported_count"], 1)
        self.assertEqual(result["errors"], [])

