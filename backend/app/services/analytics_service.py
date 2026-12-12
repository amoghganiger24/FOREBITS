import json
from typing import Dict
from sqlalchemy.orm import Session
from app.database import models
from app.solver.validator import validate_schedule_entries


def get_analytics_payload(db: Session) -> dict:
    departments = db.query(models.Department).all()
    batches = db.query(models.Batch).all()
    faculty_list = db.query(models.Faculty).all()
    rooms = db.query(models.Room).all()
    subjects = db.query(models.Subject).all()
    active_schedule = (
        db.query(models.Schedule)
        .filter(models.Schedule.is_active.is_(True))
        .order_by(models.Schedule.id.desc())
        .first()
    )
    activities = db.query(models.ActivityLog).order_by(models.ActivityLog.id.desc()).limit(12).all()

    entries = []
    validation_hard = 0
    validation_soft = 0
    total_slots = 35
    if active_schedule:
        working_days = json.loads(active_schedule.working_days_json)
        total_slots = max(1, len(working_days) * active_schedule.slots_per_day)
        entries = db.query(models.ScheduleEntry).filter(models.ScheduleEntry.schedule_id == active_schedule.id).all()
        report = validate_schedule_entries(
            db, entries, working_days, active_schedule.slots_per_day, active_schedule.lunch_after_slot
        )
        validation_hard = report.hard_violation_count
        validation_soft = report.soft_warning_count

    fac_hours: Dict[int, int] = {}
    room_hours: Dict[int, int] = {}
    dept_batch_hours: Dict[int, Dict[str, int]] = {}
    batch_dept_map = {b.id: b.department_id for b in batches}

    for e in entries:
        fac_hours[e.faculty_id] = fac_hours.get(e.faculty_id, 0) + 1
        room_hours[e.room_id] = room_hours.get(e.room_id, 0) + 1
        d_id = batch_dept_map.get(e.batch_id)
        if d_id:
            bucket = dept_batch_hours.setdefault(d_id, {"lecture": 0, "lab": 0})
            if e.session_type == "LAB":
                bucket["lab"] += 1
            else:
                bucket["lecture"] += 1

    faculty_workload = [
        {
            "id": f.id,
            "employee_id": f.employee_id,
            "name": f.name,
            "assigned_hours": fac_hours.get(f.id, 0),
            "max_weekly_hours": f.max_weekly_hours,
            "utilization_pct": round((fac_hours.get(f.id, 0) / max(1, f.max_weekly_hours)) * 100, 1),
        }
        for f in faculty_list
    ]

    room_utilization = sorted(
        [
            {
                "id": r.id,
                "code": r.code,
                "room_type": r.room_type,
                "capacity": r.capacity,
                "occupied_slots": room_hours.get(r.id, 0),
                "total_slots": total_slots,
                "utilization_pct": round((room_hours.get(r.id, 0) / total_slots) * 100, 1),
            }
            for r in rooms
        ],
        key=lambda item: (-item["utilization_pct"], item["code"]),
    )

    avg_room_util = (
        round(sum(item["utilization_pct"] for item in room_utilization) / len(room_utilization), 1)
        if room_utilization
        else 0.0
    )
    avg_fac_hours = (
        round(sum(item["assigned_hours"] for item in faculty_workload) / len(faculty_workload), 1)
        if faculty_workload
        else 0.0
    )

    department_breakdown = [
        {
            "code": d.code,
            "name": d.name,
            "batches": sum(1 for b in batches if b.department_id == d.id),
            "faculty": sum(1 for f in faculty_list if f.department_id == d.id),
            "subjects": sum(1 for s in subjects if s.department_id == d.id),
            "lecture_hours": dept_batch_hours.get(d.id, {}).get("lecture", 0),
            "lab_hours": dept_batch_hours.get(d.id, {}).get("lab", 0),
        }
        for d in departments
    ]

    reschedules_count = db.query(models.ReschedulingHistory).count()
    active_outages = db.query(models.UnavailableResource).filter(models.UnavailableResource.is_active.is_(True)).count()

    return {
        "kpis": {
            "total_departments": len(departments),
            "total_batches": len(batches),
            "total_faculty": len(faculty_list),
            "total_rooms": len(rooms),
            "total_subjects": len(subjects),
            "total_scheduled_classes": len(entries),
            "constraint_violations": validation_hard,
            "soft_warnings": validation_soft,
            "room_utilization_pct": avg_room_util,
            "avg_faculty_hours": avg_fac_hours,
            "solver_status": active_schedule.solver_status if active_schedule else "NOT_GENERATED",
            "quality_score": active_schedule.quality_score if active_schedule else 0.0,
            "solve_time_ms": active_schedule.solve_time_ms if active_schedule else 0.0,
            "reschedules_applied": reschedules_count,
            "active_outages": active_outages,
        },
        "faculty_workload": faculty_workload,
        "room_utilization": room_utilization,
        "department_breakdown": department_breakdown,
        "recent_activities": [
            {
                "id": a.id,
                "action": a.action,
                "category": a.category,
                "message": a.message,
                "severity": a.severity,
                "created_at": a.created_at.isoformat() if a.created_at else "",
            }
            for a in activities
        ],
    }

