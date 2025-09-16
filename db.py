import sqlite3
import pandas as pd
from werkzeug.security import generate_password_hash, check_password_hash

DB_FILE = "fintrack.db"

def get_connection():
    return sqlite3.connect(DB_FILE, check_same_thread=False)

def init_db():
    conn = get_connection()
    cursor = conn.cursor()
    # Users
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT
        )
    """)
    # Expenses
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS expenses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            description TEXT,
            category TEXT,
            amount REAL,
            date TEXT
        )
    """)
    conn.commit()
    conn.close()

# ---------------- User Functions ----------------
def register_user(username, password):
    conn = get_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (username, password) VALUES (?, ?)", 
                       (username, generate_password_hash(password)))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def login_user(username, password):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT password FROM users WHERE username=?", (username,))
    result = cursor.fetchone()
    conn.close()
    if result and check_password_hash(result[0], password):
        return True
    return False

# ---------------- Expense Functions ----------------
def add_expense(username, description, category, amount, date):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO expenses (username, description, category, amount, date) VALUES (?, ?, ?, ?, ?)",
                   (username, description, category, amount, date))
    conn.commit()
    conn.close()

def get_expenses(username):
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM expenses WHERE username=?", conn, params=(username,))
    conn.close()
    return df

def update_expense(exp_id, description, category, amount, date):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE expenses SET description=?, category=?, amount=?, date=? WHERE id=?", 
                   (description, category, amount, date, exp_id))
    conn.commit()
    conn.close()

def delete_expense(exp_id):
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM expenses WHERE id=?", (exp_id,))
    conn.commit()
    conn.close()
