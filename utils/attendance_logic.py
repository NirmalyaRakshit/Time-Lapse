"""
Attendance business logic.

Handles clock-in / clock-out rules, working-hours calculation,
status derivation, filtering, and report aggregations.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from utils.json_store import load_attendance, load_employees, load_settings, save_attendance
from utils.photo_handler import save_photo


def today_str(now: datetime | None = None) -> str:
    return (now or datetime.now()).strftime("%Y-%m-%d")


def time_str(now: datetime | None = None) -> str:
    return (now or datetime.now()).strftime("%H:%M:%S")


def parse_time(value: str | None) -> datetime | None:
    """Parse HH:MM:SS or HH:MM into a datetime on a dummy date."""
    if not value:
        return None
    value = value.strip()
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(value, fmt)
        except ValueError:
            continue
    return None


def calculate_working_hours(clock_in: str | None, clock_out: str | None) -> str:
    """
    Return working hours as HH:MM between two time strings.
    Empty string if either time is missing or invalid.
    """
    start = parse_time(clock_in)
    end = parse_time(clock_out)
    if not start or not end:
        return ""
    delta = end - start
    if delta.total_seconds() < 0:
        # Overnight shift support: assume clock-out is next day
        delta += timedelta(days=1)
    total_minutes = int(delta.total_seconds() // 60)
    hours, minutes = divmod(total_minutes, 60)
    return f"{hours:02d}:{minutes:02d}"


def hours_to_minutes(value: str | None) -> int:
    """Convert HH:MM (or HH:MM:SS) working hours to total minutes."""
    if not value:
        return 0
    parts = value.split(":")
    try:
        if len(parts) >= 2:
            return int(parts[0]) * 60 + int(parts[1])
    except ValueError:
        return 0
    return 0


def minutes_to_hours(total: int) -> str:
    hours, minutes = divmod(max(0, total), 60)
    return f"{hours:02d}:{minutes:02d}"


def format_hours_mins(total_minutes: int) -> str:
    """Human-readable duration, e.g. 9h 4m."""
    hours, minutes = divmod(max(0, int(total_minutes)), 60)
    return f"{hours}h {minutes}m"


def elapsed_minutes_from_clock_in(clock_in: str | None, now: datetime | None = None) -> int:
    """Minutes from today's clock-in time until now (for staff still working)."""
    start = parse_time(clock_in)
    if not start:
        return 0
    now = now or datetime.now()
    # Compare on the same dummy date used by parse_time
    current = start.replace(hour=now.hour, minute=now.minute, second=now.second)
    delta = current - start
    if delta.total_seconds() < 0:
        delta += timedelta(days=1)
    return int(delta.total_seconds() // 60)


def employee_hours_summary(now: datetime | None = None) -> list[dict]:
    """
    Per-employee hours between clock-in and clock-out.

    Includes today's session (live elapsed if still working), this month's
    completed hours, and all-time completed hours.
    """
    now = now or datetime.now()
    date = today_str(now)
    month = now.strftime("%Y-%m")
    attendance = load_attendance()
    employees = load_employees()
    rows: list[dict] = []

    for emp in employees:
        name = emp.get("name", "")
        today = find_record(attendance, name, date)
        clock_in = (today or {}).get("clock_in", "") or ""
        clock_out = (today or {}).get("clock_out", "") or ""

        if clock_in and clock_out:
            today_minutes = hours_to_minutes(
                (today or {}).get("working_hours")
                or calculate_working_hours(clock_in, clock_out)
            )
            today_status = "Clocked out"
        elif clock_in:
            today_minutes = elapsed_minutes_from_clock_in(clock_in, now)
            today_status = "Working"
        else:
            today_minutes = 0
            today_status = "Not clocked in"

        month_minutes = 0
        all_minutes = 0
        for row in attendance:
            if row.get("employee") != name:
                continue
            mins = hours_to_minutes(row.get("working_hours"))
            # Prefer stored hours; if missing but both punches exist, compute
            if not mins and row.get("clock_in") and row.get("clock_out"):
                mins = hours_to_minutes(
                    calculate_working_hours(row.get("clock_in"), row.get("clock_out"))
                )
            all_minutes += mins
            if str(row.get("date", "")).startswith(month):
                month_minutes += mins

        # Today still-working time is not in working_hours yet — include in month/all display
        live_extra = today_minutes if (clock_in and not clock_out) else 0

        rows.append(
            {
                "id": emp.get("id", ""),
                "name": name,
                "status": emp.get("status", "active"),
                "today_clock_in": clock_in or "—",
                "today_clock_out": clock_out or ("—" if not clock_in else "Still working"),
                "today_status": today_status,
                "today_minutes": today_minutes,
                "today_hours": format_hours_mins(today_minutes),
                "month_minutes": month_minutes + live_extra,
                "month_hours": format_hours_mins(month_minutes + live_extra),
                "total_minutes": all_minutes + live_extra,
                "total_hours": format_hours_mins(all_minutes + live_extra),
            }
        )

    return rows


def find_record(attendance: list[dict], employee: str, date: str) -> dict | None:
    for row in attendance:
        if row.get("employee") == employee and row.get("date") == date:
            return row
    return None


def get_active_employees() -> list[dict]:
    return [e for e in load_employees() if e.get("status", "active") == "active"]


def get_employee_by_name(name: str) -> dict | None:
    for emp in load_employees():
        if emp.get("name") == name:
            return emp
    return None


def derive_status(record: dict, settings: dict | None = None) -> str:
    """
    Human-readable status for a single attendance row.
    - Present: clocked in and out
    - Working: clocked in only
    - Absent: no clock in (used for report grids)
    - Late: clock in after late_threshold (still Present/Working)
    """
    if not record.get("clock_in"):
        return "Absent"
    if not record.get("clock_out"):
        base = "Working"
    else:
        base = "Present"

    settings = settings or load_settings()
    threshold = parse_time(settings.get("late_threshold", "09:30:00"))
    clock_in = parse_time(record.get("clock_in"))
    if threshold and clock_in and clock_in > threshold:
        return f"Late ({base})" if base != "Present" else "Late"
    return base


def is_late(record: dict, settings: dict | None = None) -> bool:
    settings = settings or load_settings()
    threshold = parse_time(settings.get("late_threshold", "09:30:00"))
    clock_in = parse_time(record.get("clock_in"))
    if not threshold or not clock_in:
        return False
    return clock_in > threshold


def clock_in(employee: str, photo_data_url: str) -> dict[str, Any]:
    """
    Perform a clock-in.

    Returns {"ok": True, "record": ...} or {"ok": False, "error": "..."}.
    """
    employee = (employee or "").strip()
    if not employee:
        return {"ok": False, "error": "Please select an employee before clocking in."}

    emp = get_employee_by_name(employee)
    if not emp:
        return {"ok": False, "error": "Selected employee was not found."}
    if emp.get("status") != "active":
        return {"ok": False, "error": "This employee is inactive and cannot clock in."}

    if not photo_data_url:
        return {"ok": False, "error": "A photo is required to clock in."}

    now = datetime.now()
    date = today_str(now)
    attendance = load_attendance()
    existing = find_record(attendance, employee, date)

    if existing and existing.get("clock_in"):
        return {
            "ok": False,
            "error": f"{employee} has already clocked in today at {existing['clock_in']}.",
        }

    try:
        photo_path = save_photo(employee, "clockin", photo_data_url, when=now)
    except (ValueError, PermissionError, OSError) as exc:
        return {"ok": False, "error": str(exc)}

    record = {
        "employee": employee,
        "date": date,
        "clock_in": time_str(now),
        "clock_out": "",
        "working_hours": "",
        "clock_in_photo": photo_path,
        "clock_out_photo": "",
        "manual_edit": False,
        "remarks": "",
    }

    if existing:
        existing.update(record)
    else:
        attendance.append(record)

    try:
        save_attendance(attendance)
    except PermissionError as exc:
        return {"ok": False, "error": str(exc)}

    return {"ok": True, "record": record, "message": f"Clock in successful for {employee}."}


def clock_out(employee: str, photo_data_url: str) -> dict[str, Any]:
    """Perform a clock-out with validations and hours calculation."""
    employee = (employee or "").strip()
    if not employee:
        return {"ok": False, "error": "Please select an employee before clocking out."}

    emp = get_employee_by_name(employee)
    if not emp:
        return {"ok": False, "error": "Selected employee was not found."}

    if not photo_data_url:
        return {"ok": False, "error": "A photo is required to clock out."}

    now = datetime.now()
    date = today_str(now)
    attendance = load_attendance()
    existing = find_record(attendance, employee, date)

    if not existing or not existing.get("clock_in"):
        return {
            "ok": False,
            "error": f"{employee} has not clocked in today. Clock in first.",
        }

    if existing.get("clock_out"):
        return {
            "ok": False,
            "error": f"{employee} has already clocked out today at {existing['clock_out']}.",
        }

    try:
        photo_path = save_photo(employee, "clockout", photo_data_url, when=now)
    except (ValueError, PermissionError, OSError) as exc:
        return {"ok": False, "error": str(exc)}

    out_time = time_str(now)
    existing["clock_out"] = out_time
    existing["clock_out_photo"] = photo_path
    existing["working_hours"] = calculate_working_hours(existing.get("clock_in"), out_time)

    try:
        save_attendance(attendance)
    except PermissionError as exc:
        return {"ok": False, "error": str(exc)}

    return {
        "ok": True,
        "record": existing,
        "message": (
            f"Clock out successful for {employee}. "
            f"Working hours: {existing['working_hours']}."
        ),
    }


def update_attendance_record(
    date: str,
    employee: str,
    clock_in_time: str | None,
    clock_out_time: str | None,
    remarks: str | None,
) -> dict[str, Any]:
    """Admin manual correction of an attendance row."""
    attendance = load_attendance()
    record = find_record(attendance, employee, date)
    if not record:
        return {"ok": False, "error": "Attendance record not found."}

    if clock_in_time is not None:
        clock_in_time = clock_in_time.strip()
        if clock_in_time and not parse_time(clock_in_time):
            return {"ok": False, "error": "Invalid clock-in time. Use HH:MM or HH:MM:SS."}
        record["clock_in"] = clock_in_time

    if clock_out_time is not None:
        clock_out_time = clock_out_time.strip()
        if clock_out_time and not parse_time(clock_out_time):
            return {"ok": False, "error": "Invalid clock-out time. Use HH:MM or HH:MM:SS."}
        record["clock_out"] = clock_out_time

    if remarks is not None:
        record["remarks"] = remarks.strip()

    # Recalculate hours when both times exist
    if record.get("clock_in") and record.get("clock_out"):
        record["working_hours"] = calculate_working_hours(record["clock_in"], record["clock_out"])
    else:
        record["working_hours"] = ""

    record["manual_edit"] = True

    try:
        save_attendance(attendance)
    except PermissionError as exc:
        return {"ok": False, "error": str(exc)}

    return {"ok": True, "record": record, "message": "Attendance updated."}


def filter_attendance(
    date: str | None = None,
    month: str | None = None,
    employee: str | None = None,
    status: str | None = None,
    search: str | None = None,
) -> list[dict]:
    """
    Filter attendance rows.

    month format: YYYY-MM
    status: Present | Working | Absent | Late | Edited
    """
    settings = load_settings()
    rows = load_attendance()
    results: list[dict] = []

    for row in rows:
        if date and row.get("date") != date:
            continue
        if month and not str(row.get("date", "")).startswith(month):
            continue
        if employee and row.get("employee") != employee:
            continue

        derived = derive_status(row, settings)
        row_view = dict(row)
        row_view["status"] = derived
        row_view["is_late"] = is_late(row, settings)

        if status:
            status_l = status.lower()
            if status_l == "edited" and not row.get("manual_edit"):
                continue
            if status_l == "late" and not row_view["is_late"]:
                continue
            if status_l == "present" and not (
                row.get("clock_in") and row.get("clock_out")
            ):
                continue
            if status_l == "working" and not (
                row.get("clock_in") and not row.get("clock_out")
            ):
                continue
            if status_l == "absent":
                # Absent is not stored as a row; skip for list filter
                continue

        if search:
            q = search.lower()
            hay = " ".join(
                [
                    str(row.get("employee", "")),
                    str(row.get("date", "")),
                    str(row.get("remarks", "")),
                    derived,
                ]
            ).lower()
            if q not in hay:
                continue

        results.append(row_view)

    results.sort(key=lambda r: (r.get("date", ""), r.get("clock_in", "")), reverse=True)
    return results


def dashboard_summary(now: datetime | None = None) -> dict[str, Any]:
    """Build today's summary stats and recent activity for the admin dashboard."""
    now = now or datetime.now()
    date = today_str(now)
    settings = load_settings()
    employees = get_active_employees()
    today_rows = [r for r in load_attendance() if r.get("date") == date]

    present = 0
    working = 0
    clocked_out = 0
    late = 0

    for row in today_rows:
        if row.get("clock_in") and row.get("clock_out"):
            present += 1
            clocked_out += 1
        elif row.get("clock_in"):
            working += 1
            present += 1
        if is_late(row, settings):
            late += 1

    active_count = len(employees)
    absent = max(0, active_count - present)

    # Timeline / recent
    recent_ins = sorted(
        [r for r in today_rows if r.get("clock_in")],
        key=lambda r: r.get("clock_in", ""),
        reverse=True,
    )[:8]
    recent_outs = sorted(
        [r for r in today_rows if r.get("clock_out")],
        key=lambda r: r.get("clock_out", ""),
        reverse=True,
    )[:8]

    timeline = []
    for r in today_rows:
        if r.get("clock_in"):
            timeline.append(
                {
                    "employee": r["employee"],
                    "action": "Clock In",
                    "time": r["clock_in"],
                    "photo": r.get("clock_in_photo", ""),
                }
            )
        if r.get("clock_out"):
            timeline.append(
                {
                    "employee": r["employee"],
                    "action": "Clock Out",
                    "time": r["clock_out"],
                    "photo": r.get("clock_out_photo", ""),
                }
            )
    timeline.sort(key=lambda x: x["time"], reverse=True)

    return {
        "date": date,
        "present": present,
        "absent": absent,
        "working": working,
        "clocked_out": clocked_out,
        "late": late,
        "active_employees": active_count,
        "recent_ins": recent_ins,
        "recent_outs": recent_outs,
        "timeline": timeline,
    }


def monthly_report(month: str) -> list[dict]:
    """
    Monthly aggregation per employee.

    month: YYYY-MM
    """
    settings = load_settings()
    employees = load_employees()
    rows = [r for r in load_attendance() if str(r.get("date", "")).startswith(month)]

    # Days in month for absent calculation (based on unique dates with any activity + calendar)
    try:
        year, mon = map(int, month.split("-"))
        if mon == 12:
            next_month = datetime(year + 1, 1, 1)
        else:
            next_month = datetime(year, mon + 1, 1)
        days_in_month = (next_month - datetime(year, mon, 1)).days
    except ValueError:
        days_in_month = 30

    today = datetime.now().date()
    # Count weekdays so far in month up to today (or full month if past)
    presentable_days = 0
    try:
        year, mon = map(int, month.split("-"))
        for day in range(1, days_in_month + 1):
            d = datetime(year, mon, day).date()
            if d > today:
                break
            # Count all calendar days (restaurant may work weekends)
            presentable_days += 1
    except ValueError:
        presentable_days = days_in_month

    report = []
    for emp in employees:
        name = emp.get("name")
        emp_rows = [r for r in rows if r.get("employee") == name]
        present_days = len([r for r in emp_rows if r.get("clock_in")])
        total_minutes = sum(hours_to_minutes(r.get("working_hours")) for r in emp_rows)
        late_count = sum(1 for r in emp_rows if is_late(r, settings))
        avg_minutes = int(total_minutes / present_days) if present_days else 0
        absent_days = max(0, presentable_days - present_days)

        report.append(
            {
                "employee": name,
                "status": emp.get("status", "active"),
                "present_days": present_days,
                "absent_days": absent_days,
                "total_hours": minutes_to_hours(total_minutes),
                "average_hours": minutes_to_hours(avg_minutes),
                "late_count": late_count,
            }
        )

    return report


def weekly_report(week_start: str) -> dict[str, Any]:
    """
    Weekly present/absent grid.

    week_start: YYYY-MM-DD (Monday preferred; any day accepted and normalized to Monday)
    """
    try:
        start = datetime.strptime(week_start, "%Y-%m-%d").date()
    except ValueError:
        start = datetime.now().date()

    # Normalize to Monday
    start = start - timedelta(days=start.weekday())
    days = [start + timedelta(days=i) for i in range(7)]
    day_labels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    date_strs = [d.strftime("%Y-%m-%d") for d in days]

    attendance = load_attendance()
    employees = get_active_employees()
    grid = []

    for emp in employees:
        name = emp.get("name")
        cells = []
        for ds in date_strs:
            record = find_record(attendance, name, ds)
            if record and record.get("clock_in"):
                cells.append("Present")
            else:
                # Future days stay blank-ish; still mark Absent for past/today
                if datetime.strptime(ds, "%Y-%m-%d").date() > datetime.now().date():
                    cells.append("-")
                else:
                    cells.append("Absent")
        grid.append({"employee": name, "days": cells})

    return {
        "week_start": start.strftime("%Y-%m-%d"),
        "labels": day_labels,
        "dates": date_strs,
        "rows": grid,
    }


def next_employee_id(employees: list[dict] | None = None) -> str:
    """Generate next EMP### id."""
    employees = employees if employees is not None else load_employees()
    max_num = 0
    for emp in employees:
        emp_id = str(emp.get("id", ""))
        if emp_id.upper().startswith("EMP"):
            try:
                max_num = max(max_num, int(emp_id[3:]))
            except ValueError:
                continue
    return f"EMP{max_num + 1:03d}"
