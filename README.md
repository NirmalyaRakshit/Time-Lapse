# Employee Attendance Management System

Offline, local-first attendance tracker for restaurant staff. Built with **Python Flask**, vanilla HTML/CSS/JS, and JSON file storage — no cloud services, no external database.

## Quick start

```bash
pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5000](http://127.0.0.1:5000) in your browser.

### Admin login

- Username: `admin`
- Password: `admin123`

Credentials (and restaurant name) are stored in `settings.json` and can be changed from **Admin → Settings**.

## Features

- Home clock screen with live date/time, employee dropdown, Clock In / Clock Out
- Webcam photo capture required for every punch
- Duplicate clock-in prevention; clock-out requires prior clock-in
- Photos saved under `photos/YYYY/MM/`
- Attendance records in `attendance.json`
- Admin dashboard with today's summary, activity, and Chart.js chart (bundled offline)
- Employee CRUD
- Attendance filtering, manual corrections (edited badge), photo viewer
- Monthly & weekly reports
- Excel export via openpyxl (`reports/`)
- Automatic JSON backups before writes (`backups/`)
- Dark mode toggle (persisted in the browser)

## Project layout

```
app.py                 Flask application
requirements.txt
employees.json
attendance.json
settings.json
photos/                Captured clock photos
reports/               Excel exports
backups/               Automatic JSON backups
static/css|js|vendor/  Frontend assets (Chart.js bundled)
templates/             Jinja HTML pages
utils/                 Persistence, attendance logic, Excel, auth
```

## Notes

- Camera access requires HTTPS **or** `localhost` / `127.0.0.1` in modern browsers.
- All data stays on this machine. Nothing is sent to external services.
