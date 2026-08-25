"""
Excel export using openpyxl.

Generates formatted attendance workbooks under reports/.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from utils.attendance_logic import derive_status, filter_attendance
from utils.json_store import BASE_DIR, load_settings

REPORTS_DIR = BASE_DIR / "reports"


def export_attendance_excel(
    date: str | None = None,
    month: str | None = None,
    employee: str | None = None,
    status: str | None = None,
) -> dict:
    """
    Build an Excel attendance report and save it to reports/.

    Returns {"ok": True, "path": "...", "filename": "..."} or error dict.
    """
    settings = load_settings()
    rows = filter_attendance(date=date, month=month, employee=employee, status=status)

    wb = Workbook()
    ws = wb.active
    ws.title = "Attendance"

    headers = [
        "Employee",
        "Date",
        "Clock In",
        "Clock Out",
        "Hours",
        "Status",
        "Remarks",
        "Manual Edit",
    ]

    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill("solid", fgColor="2F4A3C")
    header_align = Alignment(horizontal="center", vertical="center")

    ws.append(headers)
    for col_idx, _ in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col_idx)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align

    ws.freeze_panes = "A2"

    for row in rows:
        status_label = row.get("status") or derive_status(row, settings)
        ws.append(
            [
                row.get("employee", ""),
                row.get("date", ""),
                row.get("clock_in", ""),
                row.get("clock_out", ""),
                row.get("working_hours", ""),
                status_label,
                row.get("remarks", ""),
                "Yes" if row.get("manual_edit") else "No",
            ]
        )

    # Auto-size columns based on content length
    for col_idx in range(1, len(headers) + 1):
        max_len = len(str(headers[col_idx - 1]))
        for row_idx in range(2, ws.max_row + 1):
            value = ws.cell(row=row_idx, column=col_idx).value
            if value is not None:
                max_len = max(max_len, len(str(value)))
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max_len + 4, 40)

    # Meta sheet
    meta = wb.create_sheet("Meta")
    meta.append(["Restaurant", settings.get("restaurant_name", "")])
    meta.append(["Generated", datetime.now().strftime("%Y-%m-%d %H:%M:%S")])
    meta.append(["Filter Date", date or ""])
    meta.append(["Filter Month", month or ""])
    meta.append(["Filter Employee", employee or ""])
    meta.append(["Filter Status", status or ""])
    meta.append(["Row Count", len(rows)])
    for col in meta.column_dimensions.values():
        col.width = 28

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"attendance_report_{stamp}.xlsx"
    full_path = REPORTS_DIR / filename

    try:
        wb.save(full_path)
    except OSError as exc:
        return {"ok": False, "error": f"Failed to save Excel file: {exc}"}

    relative = full_path.relative_to(BASE_DIR).as_posix()
    return {
        "ok": True,
        "path": relative,
        "filename": filename,
        "rows": len(rows),
        "message": f"Excel report saved ({len(rows)} rows).",
    }
