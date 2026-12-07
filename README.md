# Livestock Health Record Management

A Flask + SQLite web app: login, animal registration (auto IDs like COW001), health records,
vaccination tracking with reminders, and a combined health history per animal.

## Files
- `app.py` – Flask backend (routes, validation, login, database access)
- `schema.sql` – database tables (created automatically on first start)
- `templates/` – HTML pages · `static/css/style.css` · `static/js/app.js`
- `requirements.txt`, `Procfile`, `render.yaml`, `wsgi.py` – hosting files

## Run on your computer
```
pip install -r requirements.txt
python app.py
```
Open http://localhost:5000 in Chrome, click **Sign up**, then register an animal.

## Put it online (public link)

### Option A – PythonAnywhere (free, data is kept)
1. Create a free account at pythonanywhere.com (your link will be `https://USERNAME.pythonanywhere.com`).
2. **Files** tab → upload `livestock-health-records.zip` → open a **Bash console** and run:
   `unzip livestock-health-records.zip && cd livestock-health-records && pip install --user flask`
3. **Web** tab → *Add a new web app* → *Manual configuration* → choose Python 3.10+.
4. In the Web tab set **Source code** to `/home/USERNAME/livestock-health-records`.
5. Click the **WSGI configuration file** link, delete its contents and paste:
   ```python
   import sys
   sys.path.insert(0, '/home/USERNAME/livestock-health-records')
   from wsgi import application
   ```
6. (Recommended) In *Environment variables / WSGI file* set a secret: add
   `import os; os.environ['SECRET_KEY'] = 'type-a-long-random-text-here'` above the import.
7. Click **Reload**. Share the link.

### Option B – Render.com
Push this folder to a GitHub repository → Render → *New Web Service* → pick the repo
(`render.yaml` is already included). Note: on Render's free plan the disk is erased on
redeploy, so saved records are lost unless you add a paid persistent disk
(set `DATABASE_PATH` to a file on that disk).

## Notes
- Passwords are stored hashed; every farmer only sees their own animals.
- Back up `instance/livestock.db` regularly – it contains all records.
- The system keeps records only; it does not diagnose diseases. Treatment and vaccination
  dates must follow a veterinarian's advice.
Project developed using Python and Flask
