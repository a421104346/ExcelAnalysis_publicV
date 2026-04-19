"""
Salary calculation page with formula-style layout.
Employee data auto-fills from the database but remains editable.
Custom formula items can be added via a dialog.
"""
import html
from datetime import date

import streamlit as st
from utils.ui_utils import setup_page, render_footer
from utils.database import get_all_employees, get_period_range, get_work_record_summary, init_db

setup_page()
init_db()

st.title("💰 Salary Calculator")

_OP_STYLE = (
    "display:flex;align-items:center;justify-content:center;"
    "height:100%;min-height:70px;font-size:28px;font-weight:bold;color:#555;"
)


@st.dialog("Add Formula Item")
def _add_item_dialog():
    """Modal dialog for adding a custom formula item."""
    _OP_LABELS = {"Add (+)": "+", "Subtract (-)": "-", "Multiply (×)": "×", "Divide (÷)": "÷"}
    name = st.text_input("Item name", placeholder="e.g. bonus, deduction, factor")
    op_label = st.radio("Operator", list(_OP_LABELS.keys()), horizontal=True)
    value = st.number_input("Value", value=0.0, step=1.0, format="%.2f")

    saved_op = _OP_LABELS[op_label]

    c1, c2 = st.columns(2)
    with c1:
        if st.button("✅ Add", type="primary", width="stretch"):
            if not name or not name.strip():
                st.error("Please enter an item name")
            else:
                st.session_state.custom_id_seq += 1
                new_id = st.session_state.custom_id_seq
                st.session_state.custom_items.append(
                    {"id": new_id, "name": name.strip(), "operator": saved_op}
                )
                st.session_state[f"c_extra_{new_id}"] = value
                st.rerun()
    with c2:
        if st.button("❌ Cancel", width="stretch"):
            st.rerun()


employees = get_all_employees()

if not employees:
    st.info("No employee data found. Please add employees in **👥 Employee Management** first.")
else:
    emp_names = [e["name"] for e in employees]

    def _current_employee():
        """Return the selected employee record."""
        return next(
            (e for e in employees if e["name"] == st.session_state.get("salary_emp", emp_names[0])),
            None,
        )

    def _load_period_counts():
        """Load mortgage and contract counts from confirmed work records."""
        emp = _current_employee()
        if emp is None:
            return

        period_type = "month"
        period_year = int(st.session_state.get("salary_year", date.today().year))
        period_value = int(st.session_state.get("salary_period_value", date.today().month))
        label, _, _ = get_period_range(period_type, period_year, period_value)
        summary = get_work_record_summary(
            employee_id=emp["id"],
            status="confirmed",
            period_type=period_type,
            period_year=period_year,
            period_value=period_value,
        )
        st.session_state.salary_period_label = label
        st.session_state.salary_summary = summary
        st.session_state.c_m_count = int(summary.get("mortgage_count") or 0)
        st.session_state.c_count = int(summary.get("contract_count") or 0)

    def _load_employee():
        """Callback: sync DB values into calculation fields."""
        emp = _current_employee()
        if emp is None:
            return
        st.session_state.c_mortgage = float(emp["mortgage_unit_price"] or 0)
        st.session_state.c_base = float(emp["base_salary"] or 0)
        st.session_state.c_contract = float(emp["contract_unit_price"] or 0)
        st.session_state.c_social = float(emp["social_insurance"] or 0)
        _load_period_counts()
        for ci in st.session_state.get("custom_items", []):
            st.session_state.pop(f"c_extra_{ci['id']}", None)
        st.session_state.custom_items = []

    if "c_mortgage" not in st.session_state:
        first = employees[0]
        st.session_state.c_mortgage = float(first["mortgage_unit_price"] or 0)
        st.session_state.c_base = float(first["base_salary"] or 0)
        st.session_state.c_contract = float(first["contract_unit_price"] or 0)
        st.session_state.c_social = float(first["social_insurance"] or 0)
    if "c_m_count" not in st.session_state:
        st.session_state.c_m_count = 0
    if "c_count" not in st.session_state:
        st.session_state.c_count = 0
    if st.session_state.get("salary_period_type") != "month":
        previous_period_type = st.session_state.get("salary_period_type")
        previous_period_value = st.session_state.get("salary_period_value")
        st.session_state.salary_period_type = "month"
        if previous_period_type == "quarter" and previous_period_value is not None:
            quarter_value = max(1, min(4, int(previous_period_value)))
            st.session_state.salary_period_value = (quarter_value - 1) * 3 + 1
    if "salary_year" not in st.session_state:
        st.session_state.salary_year = date.today().year
    normalized_period_value = st.session_state.get("salary_period_value")
    try:
        normalized_period_value = int(normalized_period_value)
    except (TypeError, ValueError):
        normalized_period_value = date.today().month
    if normalized_period_value not in range(1, 13):
        normalized_period_value = date.today().month
    st.session_state.salary_period_value = normalized_period_value
    if "salary_summary" not in st.session_state:
        st.session_state.salary_summary = {}
    if "salary_period_label" not in st.session_state:
        st.session_state.salary_period_label = ""
    if "custom_items" not in st.session_state:
        st.session_state.custom_items = []
    if "custom_id_seq" not in st.session_state:
        st.session_state.custom_id_seq = 0

    selected = st.selectbox(
        "Employee",
        options=emp_names,
        key="salary_emp",
        on_change=_load_employee,
    )

    emp = next((e for e in employees if e["name"] == selected), None)
    if emp:
        st.caption(f"🏦 Bank account: {emp['bank_account'] or '—'}")

    period_col1, period_col2, period_col3 = st.columns([1, 1.2, 1])
    with period_col1:
        year_options = [date.today().year - 1, date.today().year, date.today().year + 1]
        current_year = st.session_state.get("salary_year", date.today().year)
        if current_year not in year_options:
            current_year = date.today().year
        st.selectbox(
            "Year",
            options=year_options,
            index=year_options.index(current_year),
            key="salary_year",
            on_change=_load_period_counts,
        )
    with period_col2:
        period_value_options = list(range(1, 13))
        current_value = int(st.session_state.get("salary_period_value", period_value_options[0]))
        if current_value not in period_value_options:
            st.session_state.salary_period_value = period_value_options[0]
        st.selectbox(
            "Reporting month",
            options=period_value_options,
            format_func=lambda value: f"{value:02d}",
            key="salary_period_value",
            on_change=_load_period_counts,
        )
    with period_col3:
        st.write("")
        st.write("")
        if st.button("🔄 Refresh counts", width="stretch"):
            _load_period_counts()
            st.rerun()

    if not st.session_state.salary_summary:
        _load_period_counts()

    summary = st.session_state.salary_summary
    st.caption(
        "Auto-filled from confirmed work records in "
        f"{st.session_state.salary_period_label or 'the selected period'}. "
        "The reporting basis matches attribution month settings in Work Records and can still be edited manually."
    )
    summary_col1, summary_col2, summary_col3 = st.columns(3)
    summary_col1.metric("Confirmed records", int(summary.get("total_records") or 0))
    summary_col2.metric("Auto mortgage count", int(summary.get("mortgage_count") or 0))
    summary_col3.metric("Auto contract count", int(summary.get("contract_count") or 0))

    st.markdown("---")

    with st.container(border=True):
        formula_text = "Salary = mortgage_unit_price × mortgage_count + contract_unit_price × contract_count + base_salary + social_insurance"
        display_op = {"+": "+", "-": "−", "×": "×", "÷": "÷"}
        for item in st.session_state.custom_items:
            safe_name = html.escape(item["name"])
            formula_text += f" {display_op.get(item['operator'], item['operator'])} {safe_name}"

        st.markdown(
            f"<p style='text-align:center;color:#888;margin-bottom:4px'>{formula_text}</p>",
            unsafe_allow_html=True,
        )

        r1 = st.columns([3, 0.5, 3, 0.8, 3, 0.5, 3])
        with r1[0]:
            v_mortgage = st.number_input(
                "Mortgage unit price", min_value=0.0, step=1.0, format="%.2f", key="c_mortgage",
            )
        with r1[1]:
            st.markdown(f"<div style='{_OP_STYLE}'>×</div>", unsafe_allow_html=True)
        with r1[2]:
            v_m_count = st.number_input(
                "Mortgage count", min_value=0, step=1, key="c_m_count",
            )
        with r1[3]:
            st.markdown(f"<div style='{_OP_STYLE}'>+</div>", unsafe_allow_html=True)
        with r1[4]:
            v_contract = st.number_input(
                "Contract unit price", min_value=0.0, step=1.0, format="%.2f", key="c_contract",
            )
        with r1[5]:
            st.markdown(f"<div style='{_OP_STYLE}'>×</div>", unsafe_allow_html=True)
        with r1[6]:
            v_count = st.number_input(
                "Contract count", min_value=0, step=1, key="c_count",
            )

        r2 = st.columns([0.5, 3, 0.5, 3, 6])
        with r2[0]:
            st.markdown(f"<div style='{_OP_STYLE}'>+</div>", unsafe_allow_html=True)
        with r2[1]:
            v_base = st.number_input(
                "Base salary", min_value=0.0, step=100.0, format="%.2f", key="c_base",
            )
        with r2[2]:
            st.markdown(f"<div style='{_OP_STYLE}'>+</div>", unsafe_allow_html=True)
        with r2[3]:
            v_social = st.number_input(
                "Social insurance", min_value=0.0, step=50.0, format="%.2f", key="c_social",
            )

        extra_values = []
        for item in st.session_state.custom_items:
            iid = item["id"]
            op_char = display_op.get(item["operator"], item["operator"])
            rc = st.columns([0.5, 3, 0.5, 6])
            with rc[0]:
                st.markdown(
                    f"<div style='{_OP_STYLE}'>{op_char}</div>",
                    unsafe_allow_html=True,
                )
            with rc[1]:
                val = st.number_input(
                    item["name"], step=1.0, format="%.2f", key=f"c_extra_{iid}",
                )
                extra_values.append((item["operator"], val))
            with rc[2]:
                st.markdown(
                    "<div style='display:flex;align-items:center;justify-content:center;"
                    "height:100%;min-height:70px'>",
                    unsafe_allow_html=True,
                )
                if st.button("🗑️", key=f"del_{iid}"):
                    st.session_state.custom_items = [
                        i for i in st.session_state.custom_items if i["id"] != iid
                    ]
                    st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)

        if st.button("➕ Add formula item", width="stretch"):
            _add_item_dialog()

    term_mortgage = v_mortgage * v_m_count
    term_contract = v_contract * v_count
    total = term_mortgage + term_contract + v_base + v_social

    for op, val in extra_values:
        if op == "+":
            total += val
        elif op == "-":
            total -= val
        elif op == "×":
            total *= val
        elif op == "÷" and val != 0:
            total /= val

    st.markdown("---")

    calc_text = (
        f"{v_mortgage:,.2f} × {v_m_count} + "
        f"{v_contract:,.2f} × {v_count} + "
        f"{v_base:,.2f} + {v_social:,.2f}"
    )
    for op, val in extra_values:
        if op == "÷" and val == 0:
            continue
        d_op = display_op.get(op, op)
        if op in ("×", "÷"):
            calc_text = f"({calc_text}) {d_op} {val:,.2f}"
        else:
            calc_text += f" {d_op} {val:,.2f}"

    st.markdown(
        f"<p style='text-align:center;font-size:16px;color:#666'>{calc_text}</p>",
        unsafe_allow_html=True,
    )

    st.markdown(
        f"<h2 style='text-align:center;margin:0'>💰 Total: ¥ {total:,.2f}</h2>",
        unsafe_allow_html=True,
    )

render_footer()
