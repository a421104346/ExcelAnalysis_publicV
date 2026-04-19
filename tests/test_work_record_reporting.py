import os
import tempfile
import unittest

from streamlit.testing.v1 import AppTest

from utils import database as database_module


class WorkRecordReportingTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_dir = database_module.DB_DIR
        self.original_db_path = database_module.DB_PATH
        self.original_initialized_path = database_module._INITIALIZED_DB_PATH

        database_module.DB_DIR = self.temp_dir.name
        database_module.DB_PATH = os.path.join(self.temp_dir.name, "employees.db")
        database_module._INITIALIZED_DB_PATH = ""
        database_module.init_db()
        self.employee_id = database_module.add_employee({"name": "Test Employee"})
        self.work_record_page = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "pages",
            next(name for name in os.listdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pages")) if name.startswith("4_")),
        )

    def tearDown(self):
        database_module.DB_DIR = self.original_db_dir
        database_module.DB_PATH = self.original_db_path
        database_module._INITIALIZED_DB_PATH = self.original_initialized_path
        self.temp_dir.cleanup()

    def test_summary_uses_mortgage_month_as_reporting_basis(self):
        database_module.add_work_record(
            {
                "employee_id": self.employee_id,
                "record_date": "2026-03-05",
                "record_type": "mortgage",
                "mortgage_month": 2,
                "base_no": "1",
                "quarter_no": "1",
                "has_contract_fee": True,
                "status": "confirmed",
            }
        )
        database_module.add_work_record(
            {
                "employee_id": self.employee_id,
                "record_date": "2026-02-10",
                "record_type": "mortgage",
                "mortgage_month": 2,
                "base_no": "2",
                "quarter_no": "2",
                "status": "confirmed",
            }
        )

        feb_summary = database_module.get_work_record_summary(
            employee_id=self.employee_id,
            status="confirmed",
            period_type="month",
            period_year=2026,
            period_value=2,
        )
        mar_summary = database_module.get_work_record_summary(
            employee_id=self.employee_id,
            status="confirmed",
            period_type="month",
            period_year=2026,
            period_value=3,
        )

        self.assertEqual(feb_summary["total_records"], 2)
        self.assertEqual(feb_summary["mortgage_count"], 2)
        self.assertEqual(feb_summary["contract_count"], 1)
        self.assertEqual(mar_summary["total_records"], 0)

    def test_get_work_records_uses_same_reporting_basis(self):
        record_id = database_module.add_work_record(
            {
                "employee_id": self.employee_id,
                "record_date": "2026-03-12",
                "record_type": "mortgage",
                "mortgage_month": 2,
                "base_no": "3",
                "quarter_no": "3",
                "status": "confirmed",
            }
        )
        database_module.add_work_record(
            {
                "employee_id": self.employee_id,
                "record_date": "2026-03-20",
                "record_type": "other",
                "status": "confirmed",
            }
        )

        feb_records = database_module.get_work_records(
            {
                "employee_id": self.employee_id,
                "status": "confirmed",
                "report_period_type": "month",
                "report_year": 2026,
                "report_period_value": 2,
            }
        )
        mar_records = database_module.get_work_records(
            {
                "employee_id": self.employee_id,
                "status": "confirmed",
                "report_period_type": "month",
                "report_year": 2026,
                "report_period_value": 3,
            }
        )

        self.assertEqual([record["id"] for record in feb_records], [record_id])
        self.assertEqual(len(mar_records), 1)
        self.assertEqual(mar_records[0]["record_type"], "other")

    def test_other_records_can_use_selected_mortgage_month_as_reporting_basis(self):
        other_record_id = database_module.add_work_record(
            {
                "employee_id": self.employee_id,
                "record_date": "2026-03-20",
                "record_type": "other",
                "mortgage_month": 2,
                "status": "confirmed",
            }
        )

        feb_records = database_module.get_work_records(
            {
                "employee_id": self.employee_id,
                "status": "confirmed",
                "report_period_type": "month",
                "report_year": 2026,
                "report_period_value": 2,
            }
        )
        mar_records = database_module.get_work_records(
            {
                "employee_id": self.employee_id,
                "status": "confirmed",
                "report_period_type": "month",
                "report_year": 2026,
                "report_period_value": 3,
            }
        )

        self.assertEqual([record["id"] for record in feb_records], [other_record_id])
        self.assertEqual(mar_records, [])

    def test_option_values_persist_after_reinitialization(self):
        self.assertTrue(database_module.add_option_value("bank", "Sample Bank"))
        database_module._INITIALIZED_DB_PATH = ""
        database_module.init_db()
        self.assertIn("Sample Bank", database_module.get_option_values("bank"))

    def test_option_values_can_be_hidden_and_reactivated(self):
        self.assertTrue(database_module.add_option_value("bank", "Sample Bank"))
        self.assertIn("Sample Bank", database_module.get_option_values("bank"))
        self.assertTrue(database_module.delete_option_value("bank", "Sample Bank"))
        self.assertNotIn("Sample Bank", database_module.get_option_values("bank"))
        self.assertIn("Sample Bank", database_module.get_option_values("bank", active_only=False))
        self.assertTrue(database_module.add_option_value("bank", "Sample Bank"))
        self.assertIn("Sample Bank", database_module.get_option_values("bank"))

    def test_work_record_page_add_bank_flow_persists_and_can_be_reselected(self):
        self._assert_add_option_flow(
            select_label="Bank",
            add_option_value="__add_bank_option__",
            dialog_input_label="Bank name",
            created_value="Sample Bank",
            field_name="bank_name",
        )

    def test_work_record_page_add_developer_flow_persists_and_can_be_reselected(self):
        self._assert_add_option_flow(
            select_label="Developer",
            add_option_value="__add_developer_option__",
            dialog_input_label="Developer name",
            created_value="Sample Developer",
            field_name="developer_name",
        )

    def test_work_record_page_cancel_add_option_restores_previous_value(self):
        app = AppTest.from_file(self.work_record_page, default_timeout=30)
        app.run()

        bank_select = self._get_selectbox(app, "Bank")
        bank_select.set_value("Bank of China")
        app.run()
        self.assertEqual(self._get_selectbox(app, "Bank").value, "Bank of China")

        self._get_selectbox(app, "Bank").set_value("__add_bank_option__")
        app.run()
        self._get_button(app, "❌ Close").click()
        app.run()

        restored_select = self._get_selectbox(app, "Bank")
        self.assertEqual(restored_select.value, "Bank of China")

    def test_work_record_page_dialog_can_delete_existing_bank_option(self):
        app = AppTest.from_file(self.work_record_page, default_timeout=30)
        app.run()

        self.assertIn("Bank of China", self._get_selectbox(app, "Bank").options)
        self._get_selectbox(app, "Bank").set_value("__add_bank_option__")
        app.run()

        self._get_button(app, "Delete Bank of China").click()
        app.run()
        self._get_button(app, "❌ Close").click()
        app.run()

        self.assertNotIn("Bank of China", self._get_selectbox(app, "Bank").options)

    def test_work_record_page_edit_form_uses_saved_bank_and_developer_values(self):
        record_id = database_module.add_work_record(
            {
                "employee_id": self.employee_id,
                "record_date": "2026-03-20",
                "record_type": "mortgage",
                "base_no": "9",
                "mortgage_month": 3,
                "quarter_no": "2",
                "developer_name": "Sample Developer",
                "bank_name": "Bank of China",
                "status": "confirmed",
            }
        )

        app = AppTest.from_file(self.work_record_page, default_timeout=30)
        app.run()

        self._get_selectbox(app, "Select record").set_value(record_id)
        app.run()
        self._get_button(app, "✏️ Edit record").click()
        app.run()

        self.assertEqual(self._get_selectboxes(app, "Developer")[-1].value, "Sample Developer")
        self.assertEqual(self._get_selectboxes(app, "Bank")[-1].value, "Bank of China")

    def test_work_record_page_other_record_keeps_selected_attribution_month(self):
        app = AppTest.from_file(self.work_record_page, default_timeout=30)
        app.run()

        self._get_selectbox(app, "Record type").set_value("other")
        app.run()
        self.assertFalse(any(widget.label == "Mortgage base number" for widget in app.text_input))
        self.assertFalse(any(widget.label == "Mortgage month sequence" for widget in app.text_input))
        self._get_selectbox(app, "Attribution month").set_value(2)
        app.run()

        self._get_button(app, "✅ Save record").click()
        app.run()

        saved_records = database_module.get_work_records({"employee_id": self.employee_id})
        self.assertEqual(len(saved_records), 1)
        self.assertEqual(saved_records[0]["record_type"], "other")
        self.assertEqual(saved_records[0]["base_no"], "")
        self.assertEqual(saved_records[0]["mortgage_month"], 2)
        self.assertEqual(saved_records[0]["quarter_no"], "")

    def test_work_record_page_edit_other_record_updates_attribution_month(self):
        record_id = database_module.add_work_record(
            {
                "employee_id": self.employee_id,
                "record_date": "2026-03-20",
                "record_type": "other",
                "base_no": "88",
                "mortgage_month": 3,
                "quarter_no": "5",
                "status": "confirmed",
            }
        )

        app = AppTest.from_file(self.work_record_page, default_timeout=30)
        app.run()

        self._get_selectbox(app, "Select record").set_value(record_id)
        app.run()
        self._get_button(app, "✏️ Edit record").click()
        app.run()

        self.assertEqual(sum(widget.label == "Mortgage base number" for widget in app.text_input), 1)
        self.assertEqual(sum(widget.label == "Mortgage month sequence" for widget in app.text_input), 1)
        self._get_selectboxes(app, "Attribution month")[-1].set_value(2)
        app.run()
        self._get_button(app, "✅ Save changes").click()
        app.run()

        updated_record = database_module.get_work_record(record_id)
        self.assertEqual(updated_record["record_type"], "other")
        self.assertEqual(updated_record["base_no"], "")
        self.assertEqual(updated_record["mortgage_month"], 2)
        self.assertEqual(updated_record["quarter_no"], "")

    def test_editing_other_record_attribution_month_updates_reporting_period_results(self):
        record_id = database_module.add_work_record(
            {
                "employee_id": self.employee_id,
                "record_date": "2026-03-20",
                "record_type": "other",
                "mortgage_month": 3,
                "status": "confirmed",
            }
        )

        database_module.update_work_record(
            record_id,
            {
                "employee_id": self.employee_id,
                "record_date": "2026-03-20",
                "record_type": "other",
                "mortgage_month": 2,
                "status": "confirmed",
            },
        )

        feb_records = database_module.get_work_records(
            {
                "employee_id": self.employee_id,
                "status": "confirmed",
                "report_period_type": "month",
                "report_year": 2026,
                "report_period_value": 2,
            }
        )
        mar_records = database_module.get_work_records(
            {
                "employee_id": self.employee_id,
                "status": "confirmed",
                "report_period_type": "month",
                "report_year": 2026,
                "report_period_value": 3,
            }
        )

        self.assertEqual([record["id"] for record in feb_records], [record_id])
        self.assertEqual(mar_records, [])

    def _assert_add_option_flow(
        self,
        select_label: str,
        add_option_value: str,
        dialog_input_label: str,
        created_value: str,
        field_name: str,
    ):
        add_option_app = AppTest.from_file(self.work_record_page, default_timeout=30)
        add_option_app.run()

        self._get_selectbox(add_option_app, select_label).set_value(add_option_value)
        add_option_app.run()

        self._get_text_input(add_option_app, dialog_input_label).set_value(created_value)
        self._get_button(add_option_app, "✅ Add").click()
        add_option_app.run()

        selected_option = self._get_selectbox(add_option_app, select_label)
        self.assertEqual(selected_option.value, created_value)
        self.assertIn(created_value, selected_option.options)

        save_record_app = AppTest.from_file(self.work_record_page, default_timeout=30)
        save_record_app.run()
        self._get_selectbox(save_record_app, select_label).set_value(created_value)
        save_record_app.run()
        self._get_button(save_record_app, "✅ Save record").click()
        save_record_app.run()

        saved_records = database_module.get_work_records({"employee_id": self.employee_id})
        self.assertEqual(len(saved_records), 1)
        self.assertEqual(saved_records[0][field_name], created_value)

        database_module._INITIALIZED_DB_PATH = ""
        restarted_app = AppTest.from_file(self.work_record_page, default_timeout=30)
        restarted_app.run()

        restarted_select = self._get_selectbox(restarted_app, select_label)
        self.assertIn(created_value, restarted_select.options)
        restarted_select.set_value(created_value)
        restarted_app.run()
        self.assertEqual(self._get_selectbox(restarted_app, select_label).value, created_value)

    def _get_selectbox(self, app: AppTest, label: str):
        return next(widget for widget in app.selectbox if widget.label == label)

    def _get_selectboxes(self, app: AppTest, label: str):
        return [widget for widget in app.selectbox if widget.label == label]

    def _get_text_input(self, app: AppTest, label: str):
        return next(widget for widget in app.text_input if widget.label == label)

    def _get_button(self, app: AppTest, label: str):
        return next(widget for widget in app.button if widget.label == label)


if __name__ == "__main__":
    unittest.main()
