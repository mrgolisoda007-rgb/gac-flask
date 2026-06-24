# Google Drive backup — one-time setup

`backup_to_drive.py` exports the whole database into a dated Excel file and uploads
it to a Google Drive folder, keeping the latest 30. Run it from your laptop anytime,
or schedule it on Render.

## A. Create a Google "service account" (free, ~10 min)
1. Go to **console.cloud.google.com** → create a project (any name).
2. Search **"Google Drive API"** → **Enable**.
3. Left menu → **APIs & Services → Credentials → Create credentials → Service account**.
   Give it a name → Create → Done.
4. Click the new service account → **Keys → Add key → Create new key → JSON** → it downloads a `.json` file. **Keep it safe** — this is the login for the backup.
5. Open that JSON, copy the **`client_email`** value (looks like `...@...iam.gserviceaccount.com`).

## B. Make a Drive folder and share it
6. In **Google Drive**, create a folder, e.g. **"GAC Backups"**.
7. Right-click it → **Share** → paste the `client_email` → give **Editor** → Send.
8. Open the folder; its URL ends with `/folders/XXXXXXXX`. Copy that **XXXXXXXX** — it's your **folder id**.

## C. Run it from your laptop (free)
```bash
pip install -r backup_requirements.txt
# put the downloaded key file next to the script, named service_account.json
export DATABASE_URL="your-supabase-connection-string"
export GDRIVE_FOLDER_ID="XXXXXXXX"
python backup_to_drive.py
```
Check the Drive folder — a file like `gacfinance_backup_2026-06-22_0900.xlsx` appears.

(Windows Command Prompt: use `set DATABASE_URL=...` instead of `export`.)

## D. Optional — run it automatically (Render Cron Job, small paid add-on)
In Render: **New + → Cron Job**, point it at this same repo, then:
- **Build command:** `pip install -r backup_requirements.txt`
- **Start command:** `python backup_to_drive.py`
- **Schedule:** `30 18 * * *`  (18:30 UTC = 12:00 AM IST, i.e. daily midnight India time)
- **Environment variables:**
  - `DATABASE_URL` = your Supabase string
  - `GDRIVE_FOLDER_ID` = the folder id
  - `GOOGLE_CREDENTIALS_JSON` = paste the **entire contents** of the downloaded JSON key file (as one value)

That's it — a fresh Excel backup lands in your Drive every night, oldest beyond 30 auto-deleted.

## Notes
- Backups are **data** (Entries, Franchises, Categories, Settings). The app rebuilds the
  table structure automatically on start, so this Excel is everything needed to restore.
- To restore: open the latest backup and use the app's **Import Excel/CSV → Replace all**
  (the Entries sheet matches the import format).
- The in-app **Export CSV** button is your instant manual backup at any time.
