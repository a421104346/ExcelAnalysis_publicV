"""
Employee management page - CRUD operations for employee records.
"""
import streamlit as st
import pandas as pd
from utils.ui_utils import setup_page, render_footer
from utils.database import init_db, get_all_employees, add_employee, update_employee, delete_employee
from utils.error_handler import ErrorHandler

# Page setup
setup_page()
init_db()

st.title("👥 Employee Management")

if "emp_flash_message" in st.session_state:
    st.info(str(st.session_state.pop("emp_flash_message")))

# ---------------------------------------------------------------------------
# Session state helpers
# ---------------------------------------------------------------------------
if "emp_edit_id" not in st.session_state:
    st.session_state.emp_edit_id = None
if "emp_show_add" not in st.session_state:
    st.session_state.emp_show_add = False


def _is_placeholder_employee(employee: dict) -> bool:
    """Return True when the employee was auto-created during Excel import."""
    return str(employee.get("name") or "").startswith("placeholder-")


def _employee_form(prefix: str, defaults: dict | None = None):
    """Render input fields for an employee and return the collected values."""
    d = defaults or {}
    col1, col2 = st.columns(2)
    with col1:
        name = st.text_input("Name *", value=d.get("name") or "", key=f"{prefix}_name")
        sign_label = st.text_input(
            "Sign label (Excel 'sign' column)",
            value=str(d.get("sign_label") or ""),
            key=f"{prefix}_sign_label",
            help="Must match the 'sign' column value in work-record Excel imports.",
        )
        bank_account = st.text_input("Bank account", value=d.get("bank_account") or "", key=f"{prefix}_bank")
        base_salary = st.number_input(
            "Base salary", min_value=0.0, value=float(d.get("base_salary") or 0), step=100.0,
            format="%.2f", key=f"{prefix}_salary",
        )
        social_insurance = st.number_input(
            "Social insurance", min_value=0.0, value=float(d.get("social_insurance") or 0), step=50.0,
            format="%.2f", key=f"{prefix}_social",
        )
    with col2:
        mortgage_unit_price = st.number_input(
            "Mortgage unit price", min_value=0.0, value=float(d.get("mortgage_unit_price") or 0), step=1.0,
            format="%.2f", key=f"{prefix}_mortgage",
        )
        contract_unit_price = st.number_input(
            "Contract unit price", min_value=0.0, value=float(d.get("contract_unit_price") or 0), step=1.0,
            format="%.2f", key=f"{prefix}_contract",
        )
        housing_fund = st.number_input(
            "Housing fund", min_value=0.0, value=float(d.get("housing_fund") or 0), step=50.0,
            format="%.2f", key=f"{prefix}_fund",
        )
    return {
        "name": name.strip(),
        "sign_label": sign_label.strip(),
        "bank_account": bank_account.strip(),
        "base_salary": base_salary,
        "mortgage_unit_price": mortgage_unit_price,
        "contract_unit_price": contract_unit_price,
        "social_insurance": social_insurance,
        "housing_fund": housing_fund,
    }


# ---------------------------------------------------------------------------
# Add employee section
# ---------------------------------------------------------------------------
if st.button("➕ Add employee", type="primary", width="stretch"):
    st.session_state.emp_show_add = not st.session_state.emp_show_add
    st.session_state.emp_edit_id = None

if st.session_state.emp_show_add:
    with st.container(border=True):
        st.subheader("New employee")
        form_data = _employee_form("add")
        btn_col1, btn_col2, _ = st.columns([1, 1, 4])
        with btn_col1:
            if st.button("✅ Save", key="save_add"):
                if not form_data["name"]:
                    st.error("Name cannot be empty")
                else:
                    try:
                        add_employee(form_data)
                        st.success(f"Employee added: {form_data['name']}")
                        st.session_state.emp_show_add = False
                        st.rerun()
                    except Exception as e:
                        ErrorHandler.handle_exception(e, "Add employee")
        with btn_col2:
            if st.button("❌ Cancel", key="cancel_add"):
                st.session_state.emp_show_add = False
                st.rerun()

st.markdown("---")

# ---------------------------------------------------------------------------
# Employee list
# ---------------------------------------------------------------------------
try:
    employees = get_all_employees()
except Exception as e:
    ErrorHandler.handle_exception(e, "Read employee list")
    employees = []

if not employees:
    st.info("No employee data yet. Click the button above to add one.")
else:
    employees = sorted(
        employees,
        key=lambda emp: (0 if _is_placeholder_employee(emp) else 1, int(emp["id"])),
    )
    st.subheader(f"Employee List ({len(employees)})")
    placeholder_employees = [emp for emp in employees if _is_placeholder_employee(emp)]
    if placeholder_employees:
        placeholder_names = ", ".join(
            f"{emp['name']} (sign: {str(emp.get('sign_label') or '').strip() or 'empty'})"
            for emp in placeholder_employees
        )
        st.warning(
            f"There are {len(placeholder_employees)} placeholder employees. "
            f"Please complete name, pay rates, and bank account soon: {placeholder_names}"
        )
        quick_col1, quick_col2 = st.columns([1.4, 2.6])
        with quick_col1:
            if st.button("✏️ Edit first placeholder", key="edit_first_placeholder", width="stretch"):
                st.session_state.emp_edit_id = int(placeholder_employees[0]["id"])
                st.session_state.emp_show_add = False
                st.rerun()
        with quick_col2:
            show_placeholder_only = st.checkbox(
                "Show placeholders only",
                value=True,
                key="emp_show_placeholder_only",
            )
    else:
        show_placeholder_only = False

    visible_employees = placeholder_employees if show_placeholder_only else employees
    if not visible_employees:
        st.info("No employees under current filter.")
        render_footer()
        st.stop()

    display_df = pd.DataFrame(visible_employees)
    display_df["status_label"] = [
        "Placeholder" if _is_placeholder_employee(emp) else "Complete"
        for emp in visible_employees
    ]
    column_map = {
        "id": "ID",
        "name": "Name",
        "status_label": "Status",
        "sign_label": "Sign Label",
        "bank_account": "Bank Account",
        "base_salary": "Base Salary",
        "mortgage_unit_price": "Mortgage Unit Price",
        "contract_unit_price": "Contract Unit Price",
        "social_insurance": "Social Insurance",
        "housing_fund": "Housing Fund",
    }
    show_cols = [c for c in column_map if c in display_df.columns]
    display_df = display_df[show_cols].rename(columns=column_map)

    st.dataframe(display_df, width="stretch", hide_index=True)

    # ------------------------------------------------------------------
    # Edit / Delete
    # ------------------------------------------------------------------
    st.markdown("#### Actions")
    op_col1, op_col2 = st.columns(2)
    with op_col1:
        emp_names = {
            e["id"]: (
                f"{e['id']} - {e['name']}"
                + (" [placeholder]" if _is_placeholder_employee(e) else "")
            )
            for e in visible_employees
        }
        selected_label = st.selectbox("Select employee", options=list(emp_names.values()), key="emp_select")
        selected_id = int(selected_label.split(" - ")[0]) if selected_label else None

    with op_col2:
        st.write("")
        st.write("")
        action_col1, action_col2 = st.columns(2)
        with action_col1:
            edit_clicked = st.button("✏️ Edit", key="edit_btn", width="stretch")
        with action_col2:
            delete_clicked = st.button("🗑️ Delete", key="delete_btn", type="secondary", width="stretch")

    if edit_clicked and selected_id is not None:
        st.session_state.emp_edit_id = selected_id
        st.session_state.emp_show_add = False

    if delete_clicked and selected_id is not None:
        try:
            emp = next((e for e in employees if e["id"] == selected_id), None)
            delete_employee(selected_id)
            st.success(f"Employee deleted: {emp['name'] if emp else selected_id}")
            st.rerun()
        except Exception as e:
            ErrorHandler.handle_exception(e, "Delete employee")

    # ------------------------------------------------------------------
    # Edit form
    # ------------------------------------------------------------------
    if st.session_state.emp_edit_id is not None:
        emp_data = next(
            (e for e in employees if e["id"] == st.session_state.emp_edit_id), None
        )
        if emp_data:
            with st.container(border=True):
                st.subheader(f"Edit employee - {emp_data['name']}")
                if _is_placeholder_employee(emp_data):
                    st.info("This placeholder employee was auto-created from import. Please complete key fields first.")
                form_data = _employee_form("edit", defaults=emp_data)
                btn_col1, btn_col2, _ = st.columns([1, 1, 4])
                with btn_col1:
                    if st.button("✅ Save changes", key="save_edit"):
                        if not form_data["name"]:
                            st.error("Name cannot be empty")
                        else:
                            try:
                                current_emp_id = int(st.session_state.emp_edit_id)
                                current_is_placeholder = _is_placeholder_employee(emp_data)
                                updated_employee_preview = {
                                    **emp_data,
                                    **form_data,
                                }
                                updated_still_placeholder = _is_placeholder_employee(updated_employee_preview)
                                next_placeholder = next(
                                    (
                                        emp for emp in placeholder_employees
                                        if int(emp["id"]) != current_emp_id
                                    ),
                                    None,
                                )
                                update_employee(st.session_state.emp_edit_id, form_data)
                                st.success(f"Employee updated: {form_data['name']}")
                                if current_is_placeholder and next_placeholder is not None:
                                    st.session_state.emp_edit_id = int(next_placeholder["id"])
                                    st.session_state["emp_flash_message"] = (
                                        f"Switched to next placeholder employee: {next_placeholder['name']}"
                                    )
                                elif current_is_placeholder and updated_still_placeholder:
                                    st.session_state.emp_edit_id = current_emp_id
                                    st.session_state["emp_flash_message"] = (
                                        "This record still has placeholder name. Please set a formal name."
                                    )
                                elif current_is_placeholder:
                                    st.session_state.emp_edit_id = None
                                    st.session_state["emp_flash_message"] = "All placeholders completed."
                                else:
                                    st.session_state.emp_edit_id = None
                                st.rerun()
                            except Exception as e:
                                ErrorHandler.handle_exception(e, "Update employee")
                with btn_col2:
                    if st.button("❌ Cancel", key="cancel_edit"):
                        st.session_state.emp_edit_id = None
                        st.rerun()

# Footer
render_footer()
