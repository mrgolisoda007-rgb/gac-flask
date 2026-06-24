"""
Backup the franchise database to Google Drive as a dated Excel file.

Runs two ways:
  • Manually from your laptop:   python backup_to_drive.py
  • Automatically on a schedule:  Render Cron Job running this same file.

What it does: connects to the database, exports every table into one .xlsx
workbook (Entries, Franchises, Categories, Settings), uploads it to a Google
Drive folder, and keeps only the most recent 30 backups.

Setup is in SETUP_GOOGLE_DRIVE.md (one-time Google service-account steps).
"""
import os
import io
import json
import datetime
import psycopg2
from psycopg2.extras import RealDictCursor
from openpyxl import Workbook
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseUpload

# ---- config (from environment, with the same paste-spot idea as db.py) ----
DATABASE_URL = os.environ.get("DATABASE_URL") or ""        # Supabase connection string
GDRIVE_FOLDER_ID = os.environ.get("GDRIVE_FOLDER_ID") or "" # target Drive folder id
KEEP = int(os.environ.get("BACKUP_KEEP", "30"))
NAME_PREFIX = "gacfinance_backup_"
SCOPES = ["https://www.googleapis.com/auth/drive"]

if not DATABASE_URL:
    raise SystemExit("Set DATABASE_URL (your Supabase connection string).")
if "sslmode=" not in DATABASE_URL:
    DATABASE_URL += ("&" if "?" in DATABASE_URL else "?") + "sslmode=require"


def dump_workbook():
    """Query all tables and build an .xlsx in memory. Returns (bytes, filename)."""
    conn = psycopg2.connect(DATABASE_URL)
    try:
        cur = conn.cursor(cursor_factory=RealDictCursor)
        wb = Workbook()

        ws = wb.active
        ws.title = "Entries"
        ws.append(["Date", "Franchise", "State", "Category", "Description", "Amount", "Invoice", "Bill", "Remarks"])
        cur.execute("""
            SELECT to_char(e.edate,'YYYY-MM-DD') d, f.name fr, f.state st, c.name cat,
                   e.descr, e.amount::float8 amt, e.invoice, e.bill, e.remarks
            FROM entries e JOIN franchises f ON f.id=e.franchise_id
            JOIN categories c ON c.id=e.category_id ORDER BY e.edate, e.id""")
        for r in cur.fetchall():
            ws.append([r["d"], r["fr"], r["st"], r["cat"], r["descr"], r["amt"], r["invoice"], r["bill"], r["remarks"]])

        wf = wb.create_sheet("Franchises")
        wf.append(["id", "name", "state"])
        cur.execute("SELECT id,name,state FROM franchises ORDER BY id")
        for r in cur.fetchall():
            wf.append([r["id"], r["name"], r["state"]])

        wc = wb.create_sheet("Categories")
        wc.append(["id", "name"])
        cur.execute("SELECT id,name FROM categories ORDER BY id")
        for r in cur.fetchall():
            wc.append([r["id"], r["name"]])

        wsx = wb.create_sheet("Settings")
        cur.execute("SELECT fee::float8 fee, budget_limit::float8 lim, warning::float8 warn FROM settings WHERE id=1")
        s = cur.fetchone()
        wsx.append(["fee", "budget_limit", "warning"])
        wsx.append([s["fee"], s["lim"], s["warn"]])

        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M")
        return buf.getvalue(), f"{NAME_PREFIX}{stamp}.xlsx"
    finally:
        conn.close()


def drive_service():
    raw = os.environ.get("GOOGLE_CREDENTIALS_JSON")
    if raw:
        creds = service_account.Credentials.from_service_account_info(json.loads(raw), scopes=SCOPES)
    else:
        path = os.environ.get("GOOGLE_CREDENTIALS_FILE", "service_account.json")
        creds = service_account.Credentials.from_service_account_file(path, scopes=SCOPES)
    return build("drive", "v3", credentials=creds, cache_discovery=False)


def upload(svc, data, filename):
    meta = {"name": filename}
    if GDRIVE_FOLDER_ID:
        meta["parents"] = [GDRIVE_FOLDER_ID]
    media = MediaIoBaseUpload(
        io.BytesIO(data),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        resumable=False,
    )
    f = svc.files().create(body=meta, media_body=media, fields="id", supportsAllDrives=True).execute()
    return f["id"]


def prune(svc):
    q = f"name contains '{NAME_PREFIX}' and trashed=false"
    if GDRIVE_FOLDER_ID:
        q = f"'{GDRIVE_FOLDER_ID}' in parents and " + q
    res = svc.files().list(q=q, orderBy="name desc", fields="files(id,name)",
                           includeItemsFromAllDrives=True, supportsAllDrives=True, pageSize=1000).execute()
    files = res.get("files", [])
    for old in files[KEEP:]:
        svc.files().delete(fileId=old["id"], supportsAllDrives=True).execute()
        print("Removed old backup:", old["name"])


def main():
    data, filename = dump_workbook()
    svc = drive_service()
    fid = upload(svc, data, filename)
    print(f"Backed up to Google Drive: {filename} (id {fid})")
    prune(svc)


if __name__ == "__main__":
    main()
