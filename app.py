"""
Employee Attendance Management System
-------------------------------------
Local, offline Flask application for restaurant staff clock-in / clock-out.

Run:
    pip install -r requirements.txt
    python app.py

Then open http://127.0.0.1:5000 in your browser.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from flask import (
    Flask,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_from_directory,
    session,
    url_for,
)

from utils.attendance_logic import (
    clock_in,
    clock_out,
    dashboard_summary,
    employee_hours_summary,
    filter_attendance,
    get_active_employees,
    monthly_report,
    next_employee_id,
    today_str,
    update_attendance_record,
    weekly_report,
)
from utils.auth import admin_required, is_admin_logged_in, login_admin, logout_admin, verify_credentials
from utils.excel_export import export_attendance_excel
from utils.json_store import (
    BASE_DIR,
    load_attendance,
    load_employees,
    load_settings,
    save_attendance,
    save_employees,
    save_settings,
)

app = Flask(__name__)
# Stable local secret so admin sessions survive restarts on this laptop
app.secret_key = "harbor-hearth-local-attendance-secret"

# Ensure required folders exist on startup
for folder in ("photos", "reports", "backups", "static/css", "static/js", "static/icons", "static/vendor"):
    (BASE_DIR / folder).mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Template context
# ---------------------------------------------------------------------------

@app.context_processor
def inject_globals():
    settings = load_settings()
    return {
        "restaurant_name": settings.get("restaurant_name", "Restaurant"),
        "admin_logged_in": is_admin_logged_in(),
        "now": datetime.now(),
    }


# ---------------------------------------------------------------------------
# Public / Home
# ---------------------------------------------------------------------------

@app.route("/")
def home():
    settings = load_settings()
    employees = get_active_employees()
    return render_template(
        "home.html",
        employees=employees,
        restaurant_name=settings.get("restaurant_name", "Restaurant"),
    )


@app.route("/api/employees/active")
def api_active_employees():
    """JSON list of active employees for the home dropdown."""
    employees = get_active_employees()
    return jsonify({"ok": True, "employees": employees})


@app.route("/api/clock-in", methods=["POST"])
def api_clock_in():
    data = request.get_json(silent=True) or {}
    result = clock_in(data.get("employee", ""), data.get("photo", ""))
    status = 200 if result.get("ok") else 400
    return jsonify(result), status


@app.route("/api/clock-out", methods=["POST"])
def api_clock_out():
    data = request.get_json(silent=True) or {}
    result = clock_out(data.get("employee", ""), data.get("photo", ""))
    status = 200 if result.get("ok") else 400
    return jsonify(result), status


@app.route("/api/today-timeline")
def api_today_timeline():
    summary = dashboard_summary()
    return jsonify({"ok": True, "timeline": summary["timeline"], "date": summary["date"]})


# ---------------------------------------------------------------------------
# Admin auth
# ---------------------------------------------------------------------------

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if is_admin_logged_in():
        return redirect(url_for("dashboard"))

    error = None
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        if verify_credentials(username, password):
            login_admin(username)
            flash("Welcome back.", "success")
            return redirect(url_for("dashboard"))
        error = "Invalid username or password."

    return render_template("admin_login.html", error=error)


@app.route("/admin/logout")
def admin_logout():
    logout_admin()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))


# ---------------------------------------------------------------------------
# Admin dashboard
# ---------------------------------------------------------------------------

@app.route("/admin/dashboard")
@admin_required
def dashboard():
    summary = dashboard_summary()
    settings = load_settings()
    return render_template(
        "dashboard.html",
        summary=summary,
        settings=settings,
    )


@app.route("/api/admin/summary")
@admin_required
def api_admin_summary():
    return jsonify({"ok": True, **dashboard_summary()})


# ---------------------------------------------------------------------------
# Employees
# ---------------------------------------------------------------------------

@app.route("/admin/employees")
@admin_required
def employees_page():
    employees = load_employees()
    hours = employee_hours_summary()
    return render_template(
        "employees.html",
        employees=employees,
        hours_summary=hours,
        today=today_str(),
    )


@app.route("/api/admin/employees", methods=["GET", "POST"])
@admin_required
def api_employees():
    if request.method == "GET":
        return jsonify({"ok": True, "employees": load_employees()})

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    status = (data.get("status") or "active").strip().lower()
    joining_date = (data.get("joining_date") or "").strip()

    if not name:
        return jsonify({"ok": False, "error": "Employee name is required."}), 400
    if status not in {"active", "inactive"}:
        return jsonify({"ok": False, "error": "Status must be active or inactive."}), 400

    employees = load_employees()
    if any(e.get("name", "").lower() == name.lower() for e in employees):
        return jsonify({"ok": False, "error": "An employee with that name already exists."}), 400

    emp = {
        "id": next_employee_id(employees),
        "name": name,
        "status": status,
        "joining_date": joining_date,
    }
    employees.append(emp)
    try:
        save_employees(employees)
    except PermissionError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500

    return jsonify({"ok": True, "employee": emp, "message": f"Added {name}."})


@app.route("/api/admin/employees/<emp_id>", methods=["PUT", "DELETE"])
@admin_required
def api_employee_detail(emp_id: str):
    employees = load_employees()
    index = next((i for i, e in enumerate(employees) if e.get("id") == emp_id), None)
    if index is None:
        return jsonify({"ok": False, "error": "Employee not found."}), 404

    if request.method == "DELETE":
        removed = employees.pop(index)
        try:
            save_employees(employees)
        except PermissionError as exc:
            return jsonify({"ok": False, "error": str(exc)}), 500
        return jsonify({"ok": True, "message": f"Deleted {removed.get('name')}."})

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or employees[index].get("name", "")).strip()
    status = (data.get("status") or employees[index].get("status", "active")).strip().lower()
    joining_date = data.get("joining_date")
    if joining_date is None:
        joining_date = employees[index].get("joining_date", "")
    else:
        joining_date = str(joining_date).strip()

    if not name:
        return jsonify({"ok": False, "error": "Employee name is required."}), 400
    if status not in {"active", "inactive"}:
        return jsonify({"ok": False, "error": "Status must be active or inactive."}), 400

    # Prevent duplicate names (excluding self)
    for i, e in enumerate(employees):
        if i != index and e.get("name", "").lower() == name.lower():
            return jsonify({"ok": False, "error": "An employee with that name already exists."}), 400

    old_name = employees[index].get("name")
    employees[index]["name"] = name
    employees[index]["status"] = status
    employees[index]["joining_date"] = joining_date

    # If name changed, update attendance records to keep history consistent
    if old_name != name:
        attendance = load_attendance()
        changed = False
        for row in attendance:
            if row.get("employee") == old_name:
                row["employee"] = name
                changed = True
        if changed:
            save_attendance(attendance)

    try:
        save_employees(employees)
    except PermissionError as exc:
        return jsonify({"ok": False, "error": str(exc)}), 500

    return jsonify({"ok": True, "employee": employees[index], "message": "Employee updated."})


# ---------------------------------------------------------------------------
# Attendance
# ---------------------------------------------------------------------------

@app.route("/admin/attendance")
@admin_required
def attendance_page():
    employees = load_employees()
    date = request.args.get("date", "")
    month = request.args.get("month", "")
    employee = request.args.get("employee", "")
    status = request.args.get("status", "")
    search = request.args.get("search", "")

    rows = filter_attendance(
        date=date or None,
        month=month or None,
        employee=employee or None,
        status=status or None,
        search=search or None,
    )
    return render_template(
        "attendance.html",
        rows=rows,
        employees=employees,
        filters={
            "date": date,
            "month": month,
            "employee": employee,
            "status": status,
            "search": search,
        },
    )


@app.route("/api/admin/attendance")
@admin_required
def api_attendance_list():
    rows = filter_attendance(
        date=request.args.get("date") or None,
        month=request.args.get("month") or None,
        employee=request.args.get("employee") or None,
        status=request.args.get("status") or None,
        search=request.args.get("search") or None,
    )
    return jsonify({"ok": True, "rows": rows})


@app.route("/api/admin/attendance/edit", methods=["POST"])
@admin_required
def api_attendance_edit():
    data = request.get_json(silent=True) or {}
    result = update_attendance_record(
        date=data.get("date", ""),
        employee=data.get("employee", ""),
        clock_in_time=data.get("clock_in"),
        clock_out_time=data.get("clock_out"),
        remarks=data.get("remarks"),
    )
    status = 200 if result.get("ok") else 400
    return jsonify(result), status


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

@app.route("/admin/reports")
@admin_required
def reports_page():
    now = datetime.now()
    month = request.args.get("month") or now.strftime("%Y-%m")
    week_start = request.args.get("week_start") or today_str()
    monthly = monthly_report(month)
    weekly = weekly_report(week_start)
    return render_template(
        "reports.html",
        monthly=monthly,
        weekly=weekly,
        month=month,
        week_start=weekly["week_start"],
    )


@app.route("/api/admin/reports/monthly")
@admin_required
def api_monthly_report():
    month = request.args.get("month") or datetime.now().strftime("%Y-%m")
    return jsonify({"ok": True, "month": month, "rows": monthly_report(month)})


@app.route("/api/admin/reports/weekly")
@admin_required
def api_weekly_report():
    week_start = request.args.get("week_start") or today_str()
    return jsonify({"ok": True, **weekly_report(week_start)})


@app.route("/admin/export")
@admin_required
def export_excel():
    result = export_attendance_excel(
        date=request.args.get("date") or None,
        month=request.args.get("month") or None,
        employee=request.args.get("employee") or None,
        status=request.args.get("status") or None,
    )
    if not result.get("ok"):
        flash(result.get("error", "Export failed."), "error")
        return redirect(url_for("reports_page"))

    flash(result.get("message", "Excel exported."), "success")
    # Stream the file for download
    reports_dir = BASE_DIR / "reports"
    return send_from_directory(
        reports_dir,
        result["filename"],
        as_attachment=True,
        download_name=result["filename"],
    )


@app.route("/api/admin/export", methods=["POST"])
@admin_required
def api_export_excel():
    data = request.get_json(silent=True) or {}
    result = export_attendance_excel(
        date=data.get("date") or None,
        month=data.get("month") or None,
        employee=data.get("employee") or None,
        status=data.get("status") or None,
    )
    status = 200 if result.get("ok") else 400
    if result.get("ok"):
        result["download_url"] = url_for("download_report", filename=result["filename"])
    return jsonify(result), status


@app.route("/admin/reports/download/<path:filename>")
@admin_required
def download_report(filename: str):
    reports_dir = BASE_DIR / "reports"
    # Prevent path traversal
    safe = Path(filename).name
    return send_from_directory(reports_dir, safe, as_attachment=True, download_name=safe)


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------

@app.route("/admin/settings", methods=["GET", "POST"])
@admin_required
def settings_page():
    settings = load_settings()
    if request.method == "POST":
        restaurant_name = (request.form.get("restaurant_name") or "").strip()
        admin_username = (request.form.get("admin_username") or "").strip()
        admin_password = request.form.get("admin_password") or ""
        late_threshold = (request.form.get("late_threshold") or "09:30:00").strip()
        theme = (request.form.get("theme") or "light").strip()

        if not restaurant_name:
            flash("Restaurant name is required.", "error")
            return render_template("settings.html", settings=settings)
        if not admin_username:
            flash("Admin username is required.", "error")
            return render_template("settings.html", settings=settings)

        settings["restaurant_name"] = restaurant_name
        settings["admin_username"] = admin_username
        if admin_password.strip():
            settings["admin_password"] = admin_password.strip()
        settings["late_threshold"] = late_threshold
        settings["theme"] = theme if theme in {"light", "dark"} else "light"

        try:
            save_settings(settings)
            flash("Settings saved.", "success")
        except PermissionError as exc:
            flash(str(exc), "error")

        return redirect(url_for("settings_page"))

    return render_template("settings.html", settings=settings)


# ---------------------------------------------------------------------------
# Media
# ---------------------------------------------------------------------------

@app.route("/photos/<path:filepath>")
def serve_photo(filepath: str):
    """Serve stored attendance photos from the local photos/ folder."""
    photos_dir = BASE_DIR / "photos"
    return send_from_directory(photos_dir, filepath)


# ---------------------------------------------------------------------------
# Entrypoint
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # debug=True is convenient for local laptop use; disable for shared machines
    print("=" * 56)
    print("  Employee Attendance Management System")
    print("  Open http://127.0.0.1:5000 in your browser")
    print("=" * 56)
    app.run(host="0.0.0.0", port=5000, debug=True)
