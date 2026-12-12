import io
import json
from datetime import datetime, timedelta, timezone
from typing import Dict, List
from icalendar import Calendar, Event
from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from app.database import models

SLOT_LABELS = [
    "09:00-10:00",
    "10:00-11:00",
    "11:15-12:15",
    "12:15-13:15",
    "14:00-15:00",
    "15:00-16:00",
    "16:00-17:00",
    "17:00-18:00",
]

SLOT_HOURS = [
    (9, 0, 10, 0),
    (10, 0, 11, 0),
    (11, 15, 12, 15),
    (12, 15, 13, 15),
    (14, 0, 15, 0),
    (15, 0, 16, 0),
    (16, 0, 17, 0),
    (17, 0, 18, 0),
]


def _render_grid_table(
    working_days: List[str],
    slots_per_day: int,
    entries: List[models.ScheduleEntry],
    batches: Dict[int, models.Batch],
    subjects: Dict[int, models.Subject],
    faculty: Dict[int, models.Faculty],
    rooms: Dict[int, models.Room],
) -> Table:
    grid: Dict[tuple, List[str]] = {}
    for e in entries:
        b = batches[e.batch_id].code
        s = subjects[e.subject_id].code
        f = faculty[e.faculty_id].name
        r = rooms[e.room_id].code
        tag = "[LAB]" if e.session_type == "LAB" else ""
        grid.setdefault((e.day_index, e.slot_index), []).append(f"{s} {tag}\n{r} • {b}\n{f[:18]}")

    header = ["Day"] + [SLOT_LABELS[i] if i < len(SLOT_LABELS) else f"Slot {i+1}" for i in range(slots_per_day)]
    table_data = [header]
    for d_idx, day_name in enumerate(working_days):
        row = [day_name]
        for s_idx in range(slots_per_day):
            cell_items = grid.get((d_idx, s_idx), [])
            row.append("\n".join(cell_items[:3]) if cell_items else "—")
        table_data.append(row)

    col_widths = [54] + [int((780 - 54) / max(1, slots_per_day))] * slots_per_day
    tbl = Table(table_data, colWidths=col_widths, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#101827")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#F8FAFC")),
                ("BACKGROUND", (0, 1), (0, -1), colors.HexColor("#151F30")),
                ("TEXTCOLOR", (0, 1), (0, -1), colors.HexColor("#38BDF8")),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("LEADING", (0, 0), (-1, -1), 9),
                ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#334155")),
                ("ROWBACKGROUNDS", (1, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return tbl


def generate_timetable_pdf(
    db: Session,
    schedule: models.Schedule,
    entries: List[models.ScheduleEntry],
    subtitle: str = "Institutional Master Schedule",
) -> bytes:
    working_days = json.loads(schedule.working_days_json)
    batches = {b.id: b for b in db.query(models.Batch).all()}
    subjects = {s.id: s for s in db.query(models.Subject).all()}
    faculty = {f.id: f for f in db.query(models.Faculty).all()}
    rooms = {r.id: r for r in db.query(models.Room).all()}

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4), topMargin=24, bottomMargin=24, leftMargin=24, rightMargin=24)
    styles = getSampleStyleSheet()
    elements = []

    distinct_batches = sorted({e.batch_id for e in entries}, key=lambda bid: batches[bid].code)
    if len(distinct_batches) > 1 and subtitle == "Institutional Master Schedule":
        for idx, bid in enumerate(distinct_batches):
            b = batches[bid]
            b_entries = [e for e in entries if e.batch_id == bid]
            elements.append(Paragraph(f"<b>NEXUS — {schedule.name}</b>", styles["Title"]))
            elements.append(
                Paragraph(
                    f"Batch: <b>{b.code}</b> ({b.student_count} students) | Solver: {schedule.solver_status} | Quality: {schedule.quality_score}%",
                    styles["Normal"],
                )
            )
            elements.append(Spacer(1, 10))
            elements.append(
                _render_grid_table(working_days, schedule.slots_per_day, b_entries, batches, subjects, faculty, rooms)
            )
            if idx < len(distinct_batches) - 1:
                elements.append(PageBreak())
    else:
        elements.append(Paragraph(f"<b>NEXUS — {schedule.name}</b>", styles["Title"]))
        elements.append(
            Paragraph(
                f"{subtitle} | Solver: {schedule.solver_status} | Quality Score: {schedule.quality_score}%",
                styles["Normal"],
            )
        )
        elements.append(Spacer(1, 12))
        elements.append(
            _render_grid_table(working_days, schedule.slots_per_day, entries, batches, subjects, faculty, rooms)
        )

    doc.build(elements)
    return buf.getvalue()


def generate_timetable_ics(
    db: Session,
    schedule: models.Schedule,
    entries: List[models.ScheduleEntry],
) -> bytes:
    batches = {b.id: b for b in db.query(models.Batch).all()}
    subjects = {s.id: s for s in db.query(models.Subject).all()}
    faculty = {f.id: f for f in db.query(models.Faculty).all()}
    rooms = {r.id: r for r in db.query(models.Room).all()}

    cal = Calendar()
    cal.add("prodid", "-//NEXUS Institutional Scheduling//nexus.edu.in//")
    cal.add("version", "2.0")

    today = datetime.now(timezone.utc).date()
    days_ahead = (0 - today.weekday()) % 7
    base_monday = today + timedelta(days=days_ahead)

    for e in entries:
        b = batches[e.batch_id]
        s = subjects[e.subject_id]
        f = faculty[e.faculty_id]
        r = rooms[e.room_id]
        sh, sm, eh, em = SLOT_HOURS[e.slot_index] if e.slot_index < len(SLOT_HOURS) else (9 + e.slot_index, 0, 10 + e.slot_index, 0)
        event_date = base_monday + timedelta(days=e.day_index)

        ev = Event()
        ev.add("summary", f"[{b.code}] {s.code} - {s.name} ({e.session_type})")
        ev.add("dtstart", datetime(event_date.year, event_date.month, event_date.day, sh, sm, tzinfo=timezone.utc))
        ev.add("dtend", datetime(event_date.year, event_date.month, event_date.day, eh, em, tzinfo=timezone.utc))
        ev.add("location", f"{r.code} ({r.building})")
        ev.add("description", f"Faculty: {f.name} ({f.email})\nBatch: {b.code} ({b.student_count} students)")
        ev.add("rrule", {"freq": "weekly", "count": 14})
        cal.add_component(ev)

    return cal.to_ical()
