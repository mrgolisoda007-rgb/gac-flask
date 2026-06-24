import os
from contextlib import contextmanager
import psycopg2
from psycopg2.pool import SimpleConnectionPool
from psycopg2.extras import RealDictCursor

# ==============================================================================
#  PASTE YOUR SUPABASE DATABASE LINK BETWEEN THE QUOTES BELOW  👇
#  Get it from:  Supabase -> Project Settings -> Database ->
#                Connection pooling -> Session -> URI
#  (It starts with  postgresql://postgres...  — NOT the https API URL.)
#  Remember to replace [YOUR-PASSWORD] with your database password.
#
#  You can leave this blank if you set DATABASE_URL on Render instead.
# ==============================================================================
SUPABASE_DB_URL = ""
# ==============================================================================

DATABASE_URL = os.environ.get("DATABASE_URL") or SUPABASE_DB_URL
if not DATABASE_URL:
    raise RuntimeError("No database link. Paste it into SUPABASE_DB_URL in db.py, "
                       "or set the DATABASE_URL environment variable on Render.")

# Supabase requires SSL.
if "sslmode=" not in DATABASE_URL:
    DATABASE_URL += ("&" if "?" in DATABASE_URL else "?") + "sslmode=require"

_pool = SimpleConnectionPool(1, 10, dsn=DATABASE_URL)


@contextmanager
def cursor(commit=False):
    conn = _pool.getconn()
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        try:
            yield cur
            if commit:
                conn.commit()
        finally:
            cur.close()
    except Exception:
        conn.rollback()
        raise
    finally:
        _pool.putconn(conn)


SEED_FRANCHISES = [
    ("Sivagangai", "TN"), ("Salem", "TN"), ("Tiruppur", "TN"), ("Pallavaram", "TN"),
    ("Vellore", "TN"), ("Chennai", "TN"), ("Trichy", "TN"),
    ("Nellore", "AP"), ("Guntur", "AP"), ("Annamaya", "AP"), ("Anantapur", "AP"),
    ("Chittoor", "AP"), ("Hyderabad", "AP"), ("Narasarapet", "AP"), ("Visakhapatnam", "AP"),
    ("Nirmal", "AP"), ("Tirupathi", "AP"),
    ("Belgaum", "KA"), ("Hubli", "KA"), ("Chickaballapur", "KA"),
    ("Kolapur", "MH"), ("Raipur", "CH"), ("Nagpur", "MH"), ("Satara", "MH"),
    ("sangli", "MH"), ("jampeshdpur", "CH"), ("Akola", "MH"), ("Nagpur 2", "MH"),
    ("Ahmedabad", "GJ"),
]
SEED_CATEGORIES = ["Launch Event", "Sales Promotion", "Advertising & Marketing",
                   "Branding & Signage", "Travel & Logistics", "Miscellaneous"]


def init_db():
    with cursor(commit=True) as cur:
        cur.execute("""CREATE TABLE IF NOT EXISTS settings(
            id INT PRIMARY KEY DEFAULT 1,
            fee NUMERIC NOT NULL DEFAULT 800000,
            budget_limit NUMERIC NOT NULL DEFAULT 300000,
            warning NUMERIC NOT NULL DEFAULT 200000)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS franchises(
            id SERIAL PRIMARY KEY, name TEXT NOT NULL UNIQUE, state TEXT NOT NULL)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS categories(
            id SERIAL PRIMARY KEY, name TEXT NOT NULL UNIQUE)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS entries(
            id SERIAL PRIMARY KEY,
            edate DATE NOT NULL,
            franchise_id INT NOT NULL REFERENCES franchises(id),
            category_id INT NOT NULL REFERENCES categories(id),
            descr TEXT DEFAULT '',
            amount NUMERIC NOT NULL,
            invoice TEXT DEFAULT '',
            bill TEXT DEFAULT 'Yes',
            remarks TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT now())""")
        cur.execute("INSERT INTO settings(id) VALUES (1) ON CONFLICT (id) DO NOTHING")
        cur.executemany("INSERT INTO franchises(name,state) VALUES (%s,%s) ON CONFLICT (name) DO NOTHING", SEED_FRANCHISES)
        cur.executemany("INSERT INTO categories(name) VALUES (%s) ON CONFLICT (name) DO NOTHING", [(c,) for c in SEED_CATEGORIES])
    print("DB ready")
