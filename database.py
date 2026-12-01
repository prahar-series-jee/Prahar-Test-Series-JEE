import sqlite3
import json
import pandas as pd
from datetime import datetime, timedelta

DB_NAME = "prahar_test_series.db"


def init_db():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()

    c.execute('''
        CREATE TABLE IF NOT EXISTS saved_tests (
            test_name TEXT PRIMARY KEY,
            exam_level TEXT,
            syllabus TEXT,
            questions_json TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT,
            student_id TEXT,
            referral_code TEXT DEFAULT 'Direct / Organic',
            test_name TEXT,
            exam_level TEXT,
            total_score INTEGER,
            max_score INTEGER,
            math_score INTEGER,
            physics_score INTEGER,
            chem_score INTEGER,
            accuracy REAL,
            submitted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, test_name)
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS test_schedule (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_date TEXT,
            test_name TEXT,
            exam_level TEXT,
            syllabus TEXT,
            reference_focus TEXT
        )
    ''')

    c.execute('''
        CREATE TABLE IF NOT EXISTS doubt_usage (
            user_key TEXT,
            usage_date TEXT,
            doubts_used INTEGER DEFAULT 0,
            vault_unlocked INTEGER DEFAULT 0,
            PRIMARY KEY (user_key, usage_date)
        )
    ''')

    c.execute("SELECT COUNT(*) FROM test_schedule")
    if c.fetchone() == (0,):
        today = datetime.now()
        sample_tests = (
            ((today + timedelta(days=2)).strftime("%Y-%m-%d"), "PRAHAR TEST SERIES Minor Mock - 01", "JEE Main", "Kinematics, Quadratic Equations, Atomic Structure", "Free Open Test • No Signup Required"),
            ((today + timedelta(days=7)).strftime("%Y-%m-%d"), "PRAHAR TEST SERIES Rank Booster - 02", "JEE Advanced", "Rotational Motion, Definite Integration, GOC", "Free Open Test • IE Irodov + MS Chouhan"),
            ((today + timedelta(days=14)).strftime("%Y-%m-%d"), "PRAHAR TEST SERIES Grand Full Mock - 03", "JEE Advanced", "Complete Class 11 & 12 PCM", "Free Open Test • Pathfinder + Black Book")
        )
        c.executemany("INSERT INTO test_schedule (test_date, test_name, exam_level, syllabus, reference_focus) VALUES (?, ?, ?, ?, ?)", sample_tests)

    conn.commit()
    conn.close()


def save_test_paper(test_name, exam_level, syllabus, questions_list):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        "INSERT OR REPLACE INTO saved_tests (test_name, exam_level, syllabus, questions_json) VALUES (?, ?, ?, ?)",
        (test_name.strip(), exam_level, syllabus, json.dumps(questions_list))
    )
    conn.commit()
    conn.close()


def get_saved_test_names():
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT test_name FROM saved_tests ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    return [name for (name,) in rows]


def load_saved_test(test_name):
    while isinstance(test_name, (tuple, list)):
        test_name, = test_name
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT exam_level, questions_json FROM saved_tests WHERE test_name = ?", (str(test_name).strip(),))
    row = c.fetchone()
    conn.close()
    if row:
        exam_level, q_json = row
        return exam_level, json.loads(q_json)
    return None, None

def save_student_result(name, student_id, referral_code, test_name, level, total, max_s, math_s, phys_s, chem_s, acc):
    while isinstance(test_name, (tuple, list)):
        test_name, = test_name
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    clean_ref = referral_code.strip().upper() if referral_code and referral_code.strip() else "Direct / Organic"
    try:
        c.execute('''
            INSERT INTO results (student_name, student_id, referral_code, test_name, exam_level, total_score, max_score, math_score, physics_score, chem_score, accuracy)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (name.strip(), student_id.strip().lower(), clean_ref, str(test_name).strip(), level, total, max_s, math_s, phys_s, chem_s, acc))
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()


def get_leaderboard(test_name=None):
    conn = sqlite3.connect(DB_NAME)
    query = "SELECT student_name AS 'Student Name', test_name AS 'Test', exam_level AS 'Pattern', total_score AS 'Score', max_score AS 'Max', math_score AS 'Math', physics_score AS 'Physics', chem_score AS 'Chem', accuracy AS 'Accuracy %' FROM results"
    if test_name and test_name != "All Tests":
        query += f" WHERE test_name = '{test_name}'"

    df = pd.read_sql_query(query, conn)
    conn.close()

    if df.empty:
        return df

    df = df.sort_values(by=["Score", "Math", "Physics", "Accuracy %"], ascending=(False, False, False, False)).reset_index(drop=True)
    df.index += 1
    df.index.name = "AIR / Prahar Rank"
    df["Percentile"] = ((len(df) - df.index + 1) / len(df) * 100).round(2)
    return df


def get_growth_analytics():
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query(
        "SELECT referral_code AS 'Source / Creator Code', COUNT(DISTINCT student_id) AS 'Unique Students', COUNT(*) AS 'Total Test Attempts' FROM results GROUP BY referral_code ORDER BY COUNT(*) DESC",
        conn
    )
    conn.close()
    return df


def get_schedule():
    conn = sqlite3.connect(DB_NAME)
    df = pd.read_sql_query(
        "SELECT test_date AS 'Date', test_name AS 'Test Title', exam_level AS 'Pattern', syllabus AS 'Syllabus', reference_focus AS 'Sources & Access' FROM test_schedule ORDER BY test_date ASC",
        conn
    )
    conn.close()
    return df


def add_scheduled_test(date_str, name, level, syllabus, focus):
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute(
        "INSERT INTO test_schedule (test_date, test_name, exam_level, syllabus, reference_focus) VALUES (?, ?, ?, ?, ?)",
        (date_str, name, level, syllabus, focus)
    )
    conn.commit()
    conn.close()


def get_doubt_status(user_key: str):
    today_str = datetime.now().strftime("%Y-%m-%d")
    clean_key = user_key.strip().lower() or "guest_aspirant"
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("SELECT doubts_used, vault_unlocked FROM doubt_usage WHERE user_key = ? AND usage_date = ?", (clean_key, today_str))
    row = c.fetchone()
    if not row:
        c.execute("INSERT INTO doubt_usage (user_key, usage_date, doubts_used, vault_unlocked) VALUES (?, ?, 0, 0)", (clean_key, today_str))
        conn.commit()
        conn.close()
        return 0, False
    conn.close()
    used, unlocked = row
    return int(used), bool(unlocked)


def increment_doubt_usage(user_key: str):
    today_str = datetime.now().strftime("%Y-%m-%d")
    clean_key = user_key.strip().lower() or "guest_aspirant"
    get_doubt_status(clean_key)
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE doubt_usage SET doubts_used = doubts_used + 1 WHERE user_key = ? AND usage_date = ?", (clean_key, today_str))
    conn.commit()
    conn.close()


def unlock_doubt_vault_today(user_key: str):
    today_str = datetime.now().strftime("%Y-%m-%d")
    clean_key = user_key.strip().lower() or "guest_aspirant"
    get_doubt_status(clean_key)
    conn = sqlite3.connect(DB_NAME)
    c = conn.cursor()
    c.execute("UPDATE doubt_usage SET vault_unlocked = 1 WHERE user_key = ? AND usage_date = ?", (clean_key, today_str))
    conn.commit()
    conn.close()
