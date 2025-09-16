# app.py
import streamlit as st
import pandas as pd
from datetime import datetime, date, timedelta
import db  # your db.py with functions we discussed
import io

# Initialize DB
db.init_db()

st.set_page_config(page_title="FinTrack by AGE", page_icon="💰", layout="wide")

# ---------------- Session state ----------------
if "user" not in st.session_state:
    st.session_state.user = None  # holds dict {id, username, monthly_budget}

# ---------- Sidebar: Auth ----------
st.sidebar.title("FinTrack by AGE")

if st.session_state.user:
    st.sidebar.success(f"Signed in as {st.session_state.user['username']}")
    if st.sidebar.button("Logout"):
        st.session_state.user = None
        st.experimental_rerun()
else:
    choice = st.sidebar.radio("Account", ("Login", "Register"))
    if choice == "Register":
        st.sidebar.subheader("Create account")
        reg_user = st.sidebar.text_input("Username", key="reg_user")
        reg_pass = st.sidebar.text_input("Password", key="reg_pass", type="password")
        if st.sidebar.button("Register"):
            if not reg_user or not reg_pass:
                st.sidebar.error("Provide username & password.")
            else:
                ok = db.register_user(reg_user.strip(), reg_pass)
                if ok:
                    st.sidebar.success("Account created — please log in.")
                else:
                    st.sidebar.error("Username taken. Choose another.")
    else:
        st.sidebar.subheader("Login")
        login_user = st.sidebar.text_input("Username", key="login_user")
        login_pass = st.sidebar.text_input("Password", key="login_pass", type="password")
        if st.sidebar.button("Login"):
            user = db.login_user(login_user.strip(), login_pass)
            if user:
                st.session_state.user = user
                st.sidebar.success(f"Welcome, {user['username']}!")
            else:
                st.sidebar.error("Invalid credentials.")

# If not logged in, show welcome and stop
if not st.session_state.user:
    st.title("Welcome to FinTrack by AGE")
    st.markdown("""
    FinTrack helps you track expenses, set monthly budgets, and view visual reports.
    Please register or log in from the sidebar to get started.
    """)
    st.stop()

# ---------- Main app for logged-in users ----------
user = st.session_state.user
user_id = user["id"]

# Refresh user info (ensure latest budget)
user = db.get_user_by_id(user_id)
st.session_state.user = user

# Sidebar: budget & filters
st.sidebar.markdown("---")
st.sidebar.header("Budget & Filters")

current_budget = float(user.get("monthly_budget", 0.0) or 0.0)
new_budget = st.sidebar.number_input("Monthly budget (₹)", min_value=0.0, step=100.0, value=current_budget)
if st.sidebar.button("Save budget"):
    db.set_monthly_budget(user_id, float(new_budget))
    st.sidebar.success("Budget updated.")
    # update session
    st.session_state.user = db.get_user_by_id(user_id)

st.sidebar.markdown("---")
st.sidebar.subheader("Date Range Filters")
today = date.today()
default_from = today - timedelta(days=90)
filter_from = st.sidebar.date_input("From", default_from)
filter_to = st.sidebar.date_input("To", today)
if filter_from > filter_to:
    st.sidebar.error("From date must be before To date")

# category options (dynamic)
cats = db.get_categories_for_user(user_id)
category_filter = st.sidebar.multiselect("Category (optional)", options=sorted(cats), default=[])

# ---------- Top UI ----------
st.title(f"FinTrack by AGE — {user['username']}")
st.markdown("Personal dashboard — your data is private to your account.")

# ---------- Left: Menu for actions ----------
menu = ["Dashboard", "Add Expense", "View / Edit Expenses", "Reports & Charts"]
section = st.sidebar.radio("Go to", menu)

# ---------- Add Expense ----------
if section == "Add Expense":
    st.header("➕ Add Expense")
    with st.form("add_form"):
        d = st.date_input("Date", value=today)
        cat = st.selectbox("Category", ["Food", "Travel", "Rent", "Shopping", "Health", "Entertainment", "Other"])
        amt = st.number_input("Amount (₹)", min_value=0.0, step=0.01, format="%.2f")
        notes = st.text_input("Notes (optional)")
        submitted = st.form_submit_button("Save")
        if submitted:
            db.add_expense(user_id, d.isoformat(), cat, float(amt), notes)
            st.success("✅ Expense added.")
            st.experimental_rerun()

# ---------- View / Edit / Delete ----------
elif section == "View / Edit Expenses":
    st.header("🧾 Your Expenses")
    rows = db.get_expenses(user_id)
    if not rows:
        st.info("No expenses yet. Add one from 'Add Expense' tab.")
    else:
        df = pd.DataFrame(rows)
        # ensure dtypes
        df["Date"] = pd.to_datetime(df["date"], errors="coerce")
        df["Amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
        # display
        display_df = df[["id", "Date", "category", "amount", "notes"]].copy()
        display_df.rename(columns={"id": "ID", "category": "Category", "amount": "Amount", "notes": "Notes"}, inplace=True)
        display_df["Date"] = display_df["Date"].dt.date
        st.dataframe(display_df.sort_values(by="Date", ascending=False).reset_index(drop=True), use_container_width=True)

        # Select an expense to edit
        st.markdown("---")
        st.subheader("✏️ Update an expense")
        selected_id = st.selectbox("Select Expense ID to edit", options=display_df["ID"].tolist())
        if selected_id:
            rec = db.get_expense_by_id(selected_id, user_id)
            if rec:
                # prefill form
                with st.form("update_form"):
                    ud = st.date_input("Date", value=pd.to_datetime(rec["date"]).date())
                    uc = st.selectbox("Category", ["Food", "Travel", "Rent", "Shopping", "Health", "Entertainment", "Other"], index=0 if rec["category"] is None else max(0, ["Food","Travel","Rent","Shopping","Health","Entertainment","Other"].index(rec["category"]) if rec["category"] in ["Food","Travel","Rent","Shopping","Health","Entertainment","Other"] else 0))
                    ua = st.number_input("Amount (₹)", min_value=0.0, step=0.01, value=float(rec["amount"]))
                    un = st.text_input("Notes", value=rec["notes"] or "")
                    upd = st.form_submit_button("Update")
                    if upd:
                        db.update_expense(selected_id, user_id, ud.isoformat(), uc, float(ua), un)
                        st.success("✅ Expense updated.")
                        st.experimental_rerun()
            else:
                st.error("Selected record not found.")

        st.markdown("---")
        st.subheader("🗑 Delete an expense")
        del_id = st.selectbox("Select Expense ID to delete", options=display_df["ID"].tolist(), key="del_select")
        if st.button("Delete selected expense"):
            db.delete_expense(del_id, user_id)
            st.success("🗑 Expense deleted.")
            st.experimental_rerun()

        # export all
        st.markdown("---")
        csv = display_df.to_csv(index=False)
        st.download_button("⬇ Download all expenses (CSV)", data=csv, file_name="fintrack_all_expenses.csv", mime="text/csv")

# ---------- Dashboard (summary quick view) ----------
elif section == "Dashboard":
    st.header("📊 Dashboard")
    rows = db.get_expenses(user_id)
    df = pd.DataFrame(rows) if rows else pd.DataFrame(columns=["id","date","category","amount","notes"])
    if not df.empty:
        df["Date"] = pd.to_datetime(df["date"], errors="coerce")
        df["Amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    # filtered view
    mask = pd.Series(True, index=df.index)
    if not df.empty:
        mask &= df["Date"].dt.date >= filter_from
        mask &= df["Date"].dt.date <= filter_to
    if category_filter:
        mask &= df["category"].isin(category_filter)
    filtered = df[mask].copy() if not df.empty else df.copy()

    # key metrics
    st.subheader("Key numbers")
    col1, col2, col3 = st.columns(3)
    total_all = filtered["Amount"].sum() if not filtered.empty else 0.0
    col1.metric("Total (filtered)", f"₹{total_all:.2f}")
    # monthly totals
    now = datetime.now()
    monthly_total = db.get_monthly_total_for_user(user_id, now.year, now.month)
    col2.metric("This month", f"₹{monthly_total:.2f}")
    col3.metric("Monthly budget", f"₹{user.get('monthly_budget',0.0):.2f}")

    # budget alert
    budget_val = float(user.get("monthly_budget") or 0.0)
    if budget_val > 0:
        rem = budget_val - monthly_total
        if rem < 0:
            st.error(f"⚠️ You exceeded your budget by ₹{abs(rem):.2f}")
        else:
            st.success(f"✅ Budget remaining: ₹{rem:.2f}")

    st.markdown("---")
    # quick table
    st.subheader("Recent expenses")
    if not filtered.empty:
        recent = filtered.sort_values(by="Date", ascending=False).head(10)
        recent_display = recent.copy()
        recent_display["Date"] = recent_display["Date"].dt.date
        recent_display = recent_display[["id","Date","category","amount","notes"]].rename(columns={"id":"ID","category":"Category","amount":"Amount","notes":"Notes"})
        st.dataframe(recent_display, use_container_width=True)
        st.download_button("⬇ Download filtered CSV", recent_display.to_csv(index=False), file_name="fintrack_filtered.csv", mime="text/csv")
    else:
        st.info("No expenses in selected filters.")

# ---------- Reports & Charts ----------
elif section == "Reports & Charts":
    st.header("📈 Reports & Charts")
    rows = db.get_expenses(user_id)
    if not rows:
        st.info("No expenses to report on. Add some first.")
    else:
        df = pd.DataFrame(rows)
        df["Date"] = pd.to_datetime(df["date"], errors="coerce")
        df["Amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)

        # apply filters
        mask = pd.Series(True, index=df.index)
        mask &= df["Date"].dt.date >= filter_from
        mask &= df["Date"].dt.date <= filter_to
        if category_filter:
            mask &= df["category"].isin(category_filter)
        filtered = df[mask].copy()

        if filtered.empty:
            st.info("No data in selected range / categories.")
        else:
            # 1) Line chart: daily spending (ensure continuous dates)
            st.subheader("Daily spending trend")
            daily = filtered.groupby(filtered["Date"].dt.date)["Amount"].sum().reset_index().rename(columns={"Date":"date","Amount":"total"})
            # build full index
            full_range = pd.date_range(start=filter_from, end=filter_to)
            full_df = pd.DataFrame({"date": full_range})
            full_df["date_only"] = full_df["date"].dt.date
            daily_full = full_df.merge(daily, left_on="date_only", right_on="date", how="left").fillna(0.0)
            daily_full["date"] = pd.to_datetime(daily_full["date_only"])
            daily_full = daily_full.set_index("date")["total"]
            st.line_chart(daily_full)

            # 2) Category breakdown (bar)
            st.subheader("Category breakdown")
            cat_sum = filtered.groupby("category")["Amount"].sum().sort_values(ascending=False)
            st.bar_chart(cat_sum)

            # 3) Pie chart alternative (using dataframe -> chart)
            st.subheader("Category share (pie)")
            try:
                import matplotlib.pyplot as plt
                fig, ax = plt.subplots()
                cat_sum.plot.pie(ax=ax, autopct="%1.1f%%", ylabel="")
                st.pyplot(fig)
            except Exception:
                st.info("Pie chart requires matplotlib. Install with `pip install matplotlib` for pie visuals.")

            # 4) Monthly comparison table
            st.subheader("Monthly totals (last 6 months)")
            last6 = []
            today = datetime.now().date()
            for i in range(6):
                mm = (today.replace(day=1) - pd.DateOffset(months=i)).date()
                year = mm.year
                month = mm.month
                tot = db.get_monthly_total_for_user(user_id, year, month)
                last6.append({"year_month": f"{year}-{month:02d}", "total": tot})
            last6_df = pd.DataFrame(last6)
            st.table(last6_df)

# ---------- Footer ----------
st.markdown("---")
st.write("Made with ❤️ — FinTrack by AGE")
