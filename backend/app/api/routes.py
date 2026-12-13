import json
from typing import List, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.database import models
from app.database.connection import db_url, get_db
from app.database.seed import seed_database
from app.schemas.schemas import (
    AssignmentCreate,
    AssignmentOut,
    BatchCreate,
    BatchOut,
    ConflictSimulationRequest,
    ConflictSimulationResponse,
    DepartmentCreate,
    DepartmentOut,
    FacultyAvailabilitySlot,
    FacultyAvailabilityUpdate,
    FacultyCreate,
    FacultyOut,
    GenerateTimetableRequest,
    ManualMoveRequest,
    ManualMoveResponse,
    ManualSwapRequest,
    RescheduleApproveRequest,
    RescheduleRequest,
    RescheduleResponse,
    RoomCreate,
    RoomOut,
    RoomStatusUpdate,
    ScheduleEntryOut,
    SubjectCreate,
    SubjectOut,
    TimetableResponse,
    ValidationReport,
)
from app.services.ai_assistant import explain_reschedule_option
from app.services.analytics_service import get_analytics_payload
from app.services.csv_service import process_csv_upload
from app.services.export_service import generate_timetable_ics, generate_timetable_pdf
from app.services.swap_service import (
    attempt_swap_entries,
    compute_valid_targets_for_entry,
    find_free_room_for_move,
)
from app.solver.rescheduler import compute_reschedule_options, detect_affected_entries
from app.solver.scheduler import _compute_quality_score, generate_schedule
from app.solver.validator import validate_schedule_entries

router = APIRouter(prefix="/api", tags=["NEXUS API"])


def _serialize_entries(db: Session, entries: List[models.ScheduleEntry], working_days: List[str]) -> List[ScheduleEntryOut]:
    batches = {b.id: b for b in db.query(models.Batch).all()}
    depts = {d.id: d for d in db.query(models.Department).all()}
    subjects = {s.id: s for s in db.query(models.Subject).all()}
    faculty = {f.id: f for f in db.query(models.Faculty).all()}
    rooms = {r.id: r for r in db.query(models.Room).all()}

    out: List[ScheduleEntryOut] = []
    for e in entries:
        b = batches[e.batch_id]
        d = depts[b.department_id]
        s = subjects[e.subject_id]
        f = faculty[e.faculty_id]
        r = rooms[e.room_id]
        out.append(
            ScheduleEntryOut(
                id=e.id,
                schedule_id=e.schedule_id,
                batch_id=b.id,
                batch_code=b.code,
                department_code=d.code,
                subject_id=s.id,
                subject_code=s.code,
                subject_name=s.name,
                faculty_id=f.id,
                faculty_employee_id=f.employee_id,
                faculty_name=f.name,
                room_id=r.id,
                room_code=r.code,
                room_type=r.room_type,
                room_capacity=r.capacity,
                batch_size=b.student_count,
                day_index=e.day_index,
                day_name=working_days[e.day_index] if e.day_index < len(working_days) else f"D{e.day_index}",
                slot_index=e.slot_index,
                session_type=e.session_type,
                lab_group_id=e.lab_group_id,
                is_locked=e.is_locked,
            )
        )
    out.sort(key=lambda item: (item.day_index, item.slot_index, item.batch_code))
    return out


def _build_timetable_response(
    db: Session,
    schedule: models.Schedule,
    entries: Optional[List[models.ScheduleEntry]] = None,
    infeasibility_reasons: Optional[List[str]] = None,
) -> TimetableResponse:
    working_days = json.loads(schedule.working_days_json)
    all_entries = (
        db.query(models.ScheduleEntry)
        .filter(models.ScheduleEntry.schedule_id == schedule.id)
        .all()
    )
    filtered_entries = all_entries if entries is None else entries
    report = validate_schedule_entries(
        db=db,
        entries=all_entries,
        working_days=working_days,
        slots_per_day=schedule.slots_per_day,
        lunch_after_slot=schedule.lunch_after_slot,
    )
    return TimetableResponse(
        id=schedule.id,
        name=schedule.name,
        solver_status=schedule.solver_status,
        solve_time_ms=schedule.solve_time_ms,
        objective_score=schedule.objective_score,
        quality_score=schedule.quality_score,
        working_days=working_days,
        slots_per_day=schedule.slots_per_day,
        lunch_after_slot=schedule.lunch_after_slot,
        weights=json.loads(schedule.weights_json or "{}"),
        validation_passed=report.valid,
        validation_report=report,
        infeasibility_reasons=infeasibility_reasons or [],
        entries=_serialize_entries(db, filtered_entries, working_days),
        created_at=schedule.created_at,
    )


def _get_active_schedule_or_404(db: Session) -> models.Schedule:
    sched = db.query(models.Schedule).filter(models.Schedule.is_active.is_(True)).order_by(models.Schedule.id.desc()).first()
    if not sched:
        raise HTTPException(status_code=404, detail="No active timetable found. Generate a timetable first.")
    return sched


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    return {
        "status": "ok",
        "service": "NEXUS Institutional Scheduling API",
        "database": {
            "connected": True,
            "dialect": "sqlite" if db_url.startswith("sqlite") else "postgresql",
            "counts": {
                "departments": db.query(models.Department).count(),
                "batches": db.query(models.Batch).count(),
                "faculty": db.query(models.Faculty).count(),
                "rooms": db.query(models.Room).count(),
                "subjects": db.query(models.Subject).count(),
                "assignments": db.query(models.FacultySubjectAssignment).count(),
            },
        },
    }


@router.post("/seed")
def seed_endpoint(force: bool = False, generate_initial: bool = True, db: Session = Depends(get_db)):
    res = seed_database(db, force=force)
    if generate_initial and (res.get("seeded") or db.query(models.Schedule).filter(models.Schedule.is_active.is_(True)).count() == 0):
        sched, reasons = generate_schedule(db, GenerateTimetableRequest())
        res["initial_schedule_status"] = sched.solver_status
        res["solve_time_ms"] = sched.solve_time_ms
        if reasons:
            res["infeasibility_reasons"] = reasons
    return res


# --- CSV Ingestion ---
@router.post("/upload/csv")
async def upload_csv(
    entity_type: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    content = await file.read()
    result = process_csv_upload(db, entity_type=entity_type, file_bytes=content)
    if not result["success"]:
        raise HTTPException(status_code=422, detail={"message": "CSV validation failed", "errors": result["errors"]})
    return result


# --- Departments ---
@router.get("/departments", response_model=List[DepartmentOut])
def list_departments(db: Session = Depends(get_db)):
    return db.query(models.Department).order_by(models.Department.code).all()


@router.post("/departments", response_model=DepartmentOut, status_code=201)
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db)):
    code = payload.code.strip().upper()
    if db.query(models.Department).filter_by(code=code).first():
        raise HTTPException(status_code=409, detail=f"Department {code} already exists.")
    head_email = payload.head_email.strip() if payload.head_email and payload.head_email.strip() else None
    dept = models.Department(code=code, name=payload.name.strip(), head_email=head_email)
    db.add(dept)
    db.add(
        models.ActivityLog(
            action="DEPARTMENT_CREATED",
            category="DATA",
            message=f"Added department {code} — {dept.name}.",
            severity="SUCCESS",
        )
    )
    db.commit()
    db.refresh(dept)
    return dept


@router.delete("/departments/{dept_id}")
def delete_department(dept_id: int, db: Session = Depends(get_db)):
    dept = db.query(models.Department).filter_by(id=dept_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    code = dept.code
    db.delete(dept)
    db.add(
        models.ActivityLog(
            action="DEPARTMENT_DELETED",
            category="DATA",
            message=f"Deleted department {code}.",
            severity="WARNING",
        )
    )
    db.commit()
    return {"deleted": True}


# --- Batches ---
@router.get("/batches", response_model=List[BatchOut])
def list_batches(db: Session = Depends(get_db)):
    depts = {d.id: d.code for d in db.query(models.Department).all()}
    batches = db.query(models.Batch).order_by(models.Batch.code).all()
    return [
        BatchOut(
            id=b.id,
            code=b.code,
            name=b.name,
            department_id=b.department_id,
            department_code=depts.get(b.department_id),
            semester=b.semester,
            student_count=b.student_count,
        )
        for b in batches
    ]


@router.post("/batches", response_model=BatchOut, status_code=201)
def create_batch(payload: BatchCreate, db: Session = Depends(get_db)):
    code = payload.code.strip().upper()
    if db.query(models.Batch).filter_by(code=code).first():
        raise HTTPException(status_code=409, detail=f"Batch {code} already exists.")
    dept = db.query(models.Department).filter_by(id=payload.department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    batch = models.Batch(
        code=code,
        name=payload.name.strip(),
        department_id=payload.department_id,
        semester=payload.semester,
        student_count=payload.student_count,
    )
    db.add(batch)
    db.add(
        models.ActivityLog(
            action="BATCH_CREATED",
            category="DATA",
            message=f"Added student division {code} ({dept.code}, Sem {batch.semester}, {batch.student_count} students).",
            severity="SUCCESS",
        )
    )
    db.commit()
    db.refresh(batch)
    return BatchOut(
        id=batch.id,
        code=batch.code,
        name=batch.name,
        department_id=batch.department_id,
        department_code=dept.code,
        semester=batch.semester,
        student_count=batch.student_count,
    )


@router.delete("/batches/{batch_id}")
def delete_batch(batch_id: int, db: Session = Depends(get_db)):
    batch = db.query(models.Batch).filter_by(id=batch_id).first()
    if not batch:
        raise HTTPException(status_code=404, detail="Batch not found")
    code = batch.code
    db.delete(batch)
    db.add(
        models.ActivityLog(
            action="BATCH_DELETED",
            category="DATA",
            message=f"Deleted student division {code}.",
            severity="WARNING",
        )
    )
    db.commit()
    return {"deleted": True}


# --- Faculty ---
@router.get("/faculty", response_model=List[FacultyOut])
def list_faculty(db: Session = Depends(get_db)):
    depts = {d.id: d.code for d in db.query(models.Department).all()}
    active_sched = (
        db.query(models.Schedule)
        .filter(models.Schedule.is_active.is_(True))
        .order_by(models.Schedule.id.desc())
        .first()
    )
    hours_map = {}
    if active_sched:
        for e in db.query(models.ScheduleEntry).filter(models.ScheduleEntry.schedule_id == active_sched.id).all():
            hours_map[e.faculty_id] = hours_map.get(e.faculty_id, 0) + 1

    avails_map = {}
    for av in db.query(models.FacultyAvailability).all():
        avails_map.setdefault(av.faculty_id, []).append(
            FacultyAvailabilitySlot(day_index=av.day_index, slot_index=av.slot_index, is_available=av.is_available)
        )

    faculty_list = db.query(models.Faculty).order_by(models.Faculty.employee_id).all()
    return [
        FacultyOut(
            id=f.id,
            employee_id=f.employee_id,
            name=f.name,
            email=f.email,
            department_id=f.department_id,
            department_code=depts.get(f.department_id),
            designation=f.designation,
            max_weekly_hours=f.max_weekly_hours,
            is_available=f.is_available,
            assigned_hours=hours_map.get(f.id, 0),
            availabilities=avails_map.get(f.id, []),
        )
        for f in faculty_list
    ]


@router.post("/faculty", response_model=FacultyOut, status_code=201)
def create_faculty(payload: FacultyCreate, db: Session = Depends(get_db)):
    emp_id = payload.employee_id.strip().upper()
    email = payload.email.strip().lower()
    if db.query(models.Faculty).filter((models.Faculty.employee_id == emp_id) | (models.Faculty.email == email)).first():
        raise HTTPException(status_code=409, detail="Faculty employee_id or email already exists.")
    dept = db.query(models.Department).filter_by(id=payload.department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    fac = models.Faculty(
        employee_id=emp_id,
        name=payload.name.strip(),
        email=email,
        department_id=payload.department_id,
        designation=payload.designation.strip() or "Assistant Professor",
        max_weekly_hours=payload.max_weekly_hours,
        is_available=payload.is_available,
    )
    db.add(fac)
    db.flush()
    for slot in payload.blocked_slots:
        db.add(
            models.FacultyAvailability(
                faculty_id=fac.id,
                day_index=slot.day_index,
                slot_index=slot.slot_index,
                is_available=slot.is_available,
            )
        )
    db.add(
        models.ActivityLog(
            action="FACULTY_CREATED",
            category="DATA",
            message=f"Added faculty member {fac.name} ({emp_id}, {dept.code}).",
            severity="SUCCESS",
        )
    )
    db.commit()
    db.refresh(fac)
    return FacultyOut(
        id=fac.id,
        employee_id=fac.employee_id,
        name=fac.name,
        email=fac.email,
        department_id=fac.department_id,
        department_code=dept.code,
        designation=fac.designation,
        max_weekly_hours=fac.max_weekly_hours,
        is_available=fac.is_available,
        assigned_hours=0,
        availabilities=payload.blocked_slots,
    )


@router.patch("/faculty/{faculty_id}/availability")
def update_faculty_availability(
    faculty_id: int,
    payload: FacultyAvailabilityUpdate,
    db: Session = Depends(get_db),
):
    fac = db.query(models.Faculty).filter_by(id=faculty_id).first()
    if not fac:
        raise HTTPException(status_code=404, detail="Faculty not found")
    if payload.is_available is not None:
        fac.is_available = payload.is_available
    if payload.blocked_slots is not None:
        db.query(models.FacultyAvailability).filter_by(faculty_id=faculty_id).delete()
        for slot in payload.blocked_slots:
            if not slot.is_available:
                db.add(
                    models.FacultyAvailability(
                        faculty_id=faculty_id,
                        day_index=slot.day_index,
                        slot_index=slot.slot_index,
                        is_available=False,
                    )
                )
    db.add(
        models.ActivityLog(
            action="FACULTY_AVAILABILITY_UPDATED",
            category="DATA",
            message=f"Updated availability profile for {fac.name} ({fac.employee_id}).",
            severity="INFO",
        )
    )
    db.commit()
    return {"updated": True, "faculty_id": faculty_id}


@router.delete("/faculty/{faculty_id}")
def delete_faculty(faculty_id: int, db: Session = Depends(get_db)):
    fac = db.query(models.Faculty).filter_by(id=faculty_id).first()
    if not fac:
        raise HTTPException(status_code=404, detail="Faculty not found")
    label = f"{fac.name} ({fac.employee_id})"
    db.delete(fac)
    db.add(
        models.ActivityLog(
            action="FACULTY_DELETED",
            category="DATA",
            message=f"Deleted faculty member {label}.",
            severity="WARNING",
        )
    )
    db.commit()
    return {"deleted": True}


# --- Rooms ---
@router.get("/rooms", response_model=List[RoomOut])
def list_rooms(db: Session = Depends(get_db)):
    return db.query(models.Room).order_by(models.Room.room_type, models.Room.code).all()


@router.post("/rooms", response_model=RoomOut, status_code=201)
def create_room(payload: RoomCreate, db: Session = Depends(get_db)):
    code = payload.code.strip().upper()
    if db.query(models.Room).filter_by(code=code).first():
        raise HTTPException(status_code=409, detail=f"Room {code} already exists.")
    room = models.Room(
        code=code,
        name=payload.name.strip(),
        building=payload.building.strip() or "Academic Block A",
        room_type=payload.room_type,
        lab_domain=payload.lab_domain.strip().upper() if payload.lab_domain and payload.lab_domain.strip() else None,
        capacity=payload.capacity,
        is_available=payload.is_available,
    )
    db.add(room)
    db.add(
        models.ActivityLog(
            action="ROOM_CREATED",
            category="DATA",
            message=f"Added {room.room_type.lower()} {code} — {room.name} (cap {room.capacity}).",
            severity="SUCCESS",
        )
    )
    db.commit()
    db.refresh(room)
    return room


@router.patch("/rooms/{room_id}/status")
def update_room_status(room_id: int, payload: RoomStatusUpdate, db: Session = Depends(get_db)):
    room = db.query(models.Room).filter_by(id=room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    room.is_available = payload.is_available
    db.add(
        models.ActivityLog(
            action="ROOM_STATUS_UPDATED",
            category="DATA",
            message=f"Room {room.code} marked {'Online' if payload.is_available else 'Offline'}.",
            severity="WARNING" if not payload.is_available else "INFO",
        )
    )
    db.commit()
    return {"updated": True, "room_id": room_id, "is_available": room.is_available}


@router.delete("/rooms/{room_id}")
def delete_room(room_id: int, db: Session = Depends(get_db)):
    room = db.query(models.Room).filter_by(id=room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    code = room.code
    db.delete(room)
    db.add(
        models.ActivityLog(
            action="ROOM_DELETED",
            category="DATA",
            message=f"Deleted room {code}.",
            severity="WARNING",
        )
    )
    db.commit()
    return {"deleted": True}


# --- Subjects ---
@router.get("/subjects", response_model=List[SubjectOut])
def list_subjects(db: Session = Depends(get_db)):
    depts = {d.id: d.code for d in db.query(models.Department).all()}
    subjects = db.query(models.Subject).order_by(models.Subject.code).all()
    return [
        SubjectOut(
            id=s.id,
            code=s.code,
            name=s.name,
            department_id=s.department_id,
            department_code=depts.get(s.department_id),
            weekly_lecture_hours=s.weekly_lecture_hours,
            weekly_lab_hours=s.weekly_lab_hours,
            lab_block_size=s.lab_block_size,
            required_lab_domain=s.required_lab_domain,
        )
        for s in subjects
    ]


@router.post("/subjects", response_model=SubjectOut, status_code=201)
def create_subject(payload: SubjectCreate, db: Session = Depends(get_db)):
    code = payload.code.strip().upper()
    if db.query(models.Subject).filter_by(code=code).first():
        raise HTTPException(status_code=409, detail=f"Subject {code} already exists.")
    if payload.weekly_lab_hours % payload.lab_block_size != 0:
        raise HTTPException(status_code=422, detail="weekly_lab_hours must be a multiple of lab_block_size.")
    dept = db.query(models.Department).filter_by(id=payload.department_id).first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")
    subj = models.Subject(
        code=code,
        name=payload.name.strip(),
        department_id=payload.department_id,
        weekly_lecture_hours=payload.weekly_lecture_hours,
        weekly_lab_hours=payload.weekly_lab_hours,
        lab_block_size=payload.lab_block_size,
        required_lab_domain=(
            payload.required_lab_domain.strip().upper()
            if payload.required_lab_domain and payload.required_lab_domain.strip()
            else None
        ),
    )
    db.add(subj)
    db.add(
        models.ActivityLog(
            action="SUBJECT_CREATED",
            category="DATA",
            message=f"Added subject {code} — {subj.name} ({subj.weekly_lecture_hours}L + {subj.weekly_lab_hours}P).",
            severity="SUCCESS",
        )
    )
    db.commit()
    db.refresh(subj)
    return SubjectOut(
        id=subj.id,
        code=subj.code,
        name=subj.name,
        department_id=subj.department_id,
        department_code=dept.code,
        weekly_lecture_hours=subj.weekly_lecture_hours,
        weekly_lab_hours=subj.weekly_lab_hours,
        lab_block_size=subj.lab_block_size,
        required_lab_domain=subj.required_lab_domain,
    )


@router.delete("/subjects/{subject_id}")
def delete_subject(subject_id: int, db: Session = Depends(get_db)):
    subj = db.query(models.Subject).filter_by(id=subject_id).first()
    if not subj:
        raise HTTPException(status_code=404, detail="Subject not found")
    code = subj.code
    db.delete(subj)
    db.add(
        models.ActivityLog(
            action="SUBJECT_DELETED",
            category="DATA",
            message=f"Deleted subject {code}.",
            severity="WARNING",
        )
    )
    db.commit()
    return {"deleted": True}


# --- Assignments ---
@router.get("/assignments", response_model=List[AssignmentOut])
def list_assignments(db: Session = Depends(get_db)):
    batches = {b.id: b for b in db.query(models.Batch).all()}
    subjects = {s.id: s for s in db.query(models.Subject).all()}
    faculty = {f.id: f for f in db.query(models.Faculty).all()}
    assigns = db.query(models.FacultySubjectAssignment).all()
    out = []
    for a in assigns:
        b = batches[a.batch_id]
        s = subjects[a.subject_id]
        f = faculty[a.faculty_id]
        out.append(
            AssignmentOut(
                id=a.id,
                batch_id=b.id,
                batch_code=b.code,
                subject_id=s.id,
                subject_code=s.code,
                subject_name=s.name,
                faculty_id=f.id,
                faculty_name=f.name,
                faculty_employee_id=f.employee_id,
                weekly_lecture_hours=s.weekly_lecture_hours,
                weekly_lab_hours=s.weekly_lab_hours,
            )
        )
    out.sort(key=lambda item: (item.batch_code, item.subject_code))
    return out


@router.post("/assignments", response_model=AssignmentOut, status_code=201)
def create_assignment(payload: AssignmentCreate, db: Session = Depends(get_db)):
    batch = db.query(models.Batch).filter_by(id=payload.batch_id).first()
    subj = db.query(models.Subject).filter_by(id=payload.subject_id).first()
    fac = db.query(models.Faculty).filter_by(id=payload.faculty_id).first()
    if not batch or not subj or not fac:
        raise HTTPException(status_code=404, detail="Batch, Subject, or Faculty not found.")

    existing = db.query(models.FacultySubjectAssignment).filter_by(batch_id=batch.id, subject_id=subj.id).first()
    if existing:
        existing.faculty_id = fac.id
        assign = existing
    else:
        assign = models.FacultySubjectAssignment(batch_id=batch.id, subject_id=subj.id, faculty_id=fac.id)
        db.add(assign)

    req = db.query(models.SubjectRequirement).filter_by(batch_id=batch.id, subject_id=subj.id).first()
    if not req:
        db.add(
            models.SubjectRequirement(
                batch_id=batch.id,
                subject_id=subj.id,
                weekly_lecture_hours=subj.weekly_lecture_hours,
                weekly_lab_hours=subj.weekly_lab_hours,
            )
        )
    db.add(
        models.ActivityLog(
            action="ASSIGNMENT_SAVED",
            category="DATA",
            message=f"Assigned {fac.name} ({fac.employee_id}) to teach {subj.code} for {batch.code}.",
            severity="SUCCESS",
        )
    )
    db.commit()
    db.refresh(assign)
    return AssignmentOut(
        id=assign.id,
        batch_id=batch.id,
        batch_code=batch.code,
        subject_id=subj.id,
        subject_code=subj.code,
        subject_name=subj.name,
        faculty_id=fac.id,
        faculty_name=fac.name,
        faculty_employee_id=fac.employee_id,
        weekly_lecture_hours=subj.weekly_lecture_hours,
        weekly_lab_hours=subj.weekly_lab_hours,
    )


@router.delete("/assignments/{assign_id}")
def delete_assignment(assign_id: int, db: Session = Depends(get_db)):
    assign = db.query(models.FacultySubjectAssignment).filter_by(id=assign_id).first()
    if not assign:
        raise HTTPException(status_code=404, detail="Assignment not found")
    db.query(models.SubjectRequirement).filter_by(batch_id=assign.batch_id, subject_id=assign.subject_id).delete()
    db.delete(assign)
    db.commit()
    return {"deleted": True}


# --- Timetable Generation & Retrieval ---
@router.post("/timetable/generate", response_model=TimetableResponse)
def generate_timetable_endpoint(payload: GenerateTimetableRequest, db: Session = Depends(get_db)):
    sched, infeasibility_reasons = generate_schedule(db, payload)
    return _build_timetable_response(db, sched, infeasibility_reasons=infeasibility_reasons)


@router.get("/timetable", response_model=TimetableResponse)
def get_timetable(db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    return _build_timetable_response(db, sched)


@router.get("/timetable/batch/{batch_id}", response_model=TimetableResponse)
def get_timetable_by_batch(batch_id: int, db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    entries = db.query(models.ScheduleEntry).filter_by(schedule_id=sched.id, batch_id=batch_id).all()
    return _build_timetable_response(db, sched, entries=entries)


@router.get("/timetable/faculty/{faculty_id}", response_model=TimetableResponse)
def get_timetable_by_faculty(faculty_id: int, db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    entries = db.query(models.ScheduleEntry).filter_by(schedule_id=sched.id, faculty_id=faculty_id).all()
    return _build_timetable_response(db, sched, entries=entries)


@router.get("/timetable/room/{room_id}", response_model=TimetableResponse)
def get_timetable_by_room(room_id: int, db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    entries = db.query(models.ScheduleEntry).filter_by(schedule_id=sched.id, room_id=room_id).all()
    return _build_timetable_response(db, sched, entries=entries)


@router.post("/timetable/validate", response_model=ValidationReport)
def validate_timetable_endpoint(payload: Optional[ManualMoveRequest] = None, db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    working_days = json.loads(sched.working_days_json)
    entries = db.query(models.ScheduleEntry).filter_by(schedule_id=sched.id).all()

    if payload is not None:
        target = next((e for e in entries if e.id == payload.entry_id), None)
        if not target:
            raise HTTPException(status_code=404, detail="Schedule entry not found")

        # Simulate move in memory without committing
        if target.session_type == "LAB" and target.lab_group_id:
            grp = sorted([e for e in entries if e.lab_group_id == target.lab_group_id], key=lambda item: item.slot_index)
            for idx_off, g in enumerate(grp):
                g.day_index = payload.target_day_index
                g.slot_index = payload.target_slot_index + idx_off
                if payload.target_room_id is not None:
                    g.room_id = payload.target_room_id
        else:
            target.day_index = payload.target_day_index
            target.slot_index = payload.target_slot_index
            if payload.target_room_id is not None:
                target.room_id = payload.target_room_id

    report = validate_schedule_entries(
        db=db,
        entries=entries,
        working_days=working_days,
        slots_per_day=sched.slots_per_day,
        lunch_after_slot=sched.lunch_after_slot,
    )
    db.rollback()  # Ensure in-memory simulation never mutates DB
    return report


@router.post("/timetable/move", response_model=ManualMoveResponse)
def move_timetable_entry(payload: ManualMoveRequest, db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    working_days = json.loads(sched.working_days_json)
    entries = db.query(models.ScheduleEntry).filter_by(schedule_id=sched.id).all()
    target = next((e for e in entries if e.id == payload.entry_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Schedule entry not found")

    if target.session_type == "LAB" and target.lab_group_id:
        moved_block = sorted(
            [e for e in entries if e.lab_group_id == target.lab_group_id],
            key=lambda item: item.slot_index,
        )
    else:
        moved_block = [target]

    orig_room_id = moved_block[0].room_id
    target_slots = [payload.target_slot_index + off for off in range(len(moved_block))]
    for idx_off, g in enumerate(moved_block):
        g.day_index = payload.target_day_index
        g.slot_index = payload.target_slot_index + idx_off
        if payload.target_room_id is not None:
            g.room_id = payload.target_room_id

    report = validate_schedule_entries(
        db=db,
        entries=entries,
        working_days=working_days,
        slots_per_day=sched.slots_per_day,
        lunch_after_slot=sched.lunch_after_slot,
    )

    auto_room_code: Optional[str] = None
    if not report.valid and payload.auto_assign_room and payload.target_room_id is None:
        free_room_id = find_free_room_for_move(
            db=db,
            entries=entries,
            moved_block=moved_block,
            target_day_index=payload.target_day_index,
            target_slots=target_slots,
        )
        if free_room_id is not None and free_room_id != orig_room_id:
            for g in moved_block:
                g.room_id = free_room_id
            alt_report = validate_schedule_entries(
                db=db,
                entries=entries,
                working_days=working_days,
                slots_per_day=sched.slots_per_day,
                lunch_after_slot=sched.lunch_after_slot,
            )
            if alt_report.valid:
                report = alt_report
                rm = db.query(models.Room).filter_by(id=free_room_id).first()
                auto_room_code = rm.code if rm else None

    if not report.valid:
        db.rollback()
        hard_conflicts = [c for c in report.conflicts if c.severity == "HARD"]
        return ManualMoveResponse(
            accepted=False,
            message=hard_conflicts[0].message if hard_conflicts else "Hard constraint violation detected.",
            validation=report,
            updated_entries=[],
        )

    sched.quality_score = _compute_quality_score(entries, sched.slots_per_day)
    sched.validation_passed = True
    room_note = f" (assigned available room {auto_room_code})" if auto_room_code else ""
    db.add(
        models.ActivityLog(
            action="MANUAL_EDIT_VALIDATED",
            category="VALIDATION",
            message=(
                f"Moved entry #{payload.entry_id} to {working_days[payload.target_day_index]} "
                f"Slot {payload.target_slot_index + 1}{room_note} (0 hard clashes)."
            ),
            severity="SUCCESS",
        )
    )
    db.commit()
    return ManualMoveResponse(
        accepted=True,
        message=f"Moved class to {working_days[payload.target_day_index]} Slot {payload.target_slot_index + 1}{room_note} with zero hard conflicts.",
        validation=report,
        updated_entries=_serialize_entries(db, entries, working_days),
    )


@router.post("/timetable/swap", response_model=ManualMoveResponse)
def swap_timetable_entries(payload: ManualSwapRequest, db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    working_days = json.loads(sched.working_days_json)
    entries = db.query(models.ScheduleEntry).filter_by(schedule_id=sched.id).all()
    source = next((e for e in entries if e.id == payload.source_entry_id), None)
    target = next((e for e in entries if e.id == payload.target_entry_id), None)
    if not source or not target:
        raise HTTPException(status_code=404, detail="One or both schedule entries were not found.")

    accepted, message, report = attempt_swap_entries(
        db=db,
        entries=entries,
        source_entry=source,
        target_entry=target,
        working_days=working_days,
        slots_per_day=sched.slots_per_day,
        lunch_after_slot=sched.lunch_after_slot,
    )

    if not accepted:
        db.rollback()
        return ManualMoveResponse(
            accepted=False,
            message=message,
            validation=report,
            updated_entries=[],
        )

    sched.quality_score = _compute_quality_score(entries, sched.slots_per_day)
    sched.validation_passed = True
    db.add(
        models.ActivityLog(
            action="MANUAL_SWAP_VALIDATED",
            category="VALIDATION",
            message=message,
            severity="SUCCESS",
        )
    )
    db.commit()
    return ManualMoveResponse(
        accepted=True,
        message=message,
        validation=report,
        updated_entries=_serialize_entries(db, entries, working_days),
    )


@router.get("/timetable/valid-targets/{entry_id}")
def get_valid_swap_targets(
    entry_id: int,
    view_mode: str = Query(default="BATCH"),
    entity_id: int = Query(...),
    db: Session = Depends(get_db),
):
    sched = _get_active_schedule_or_404(db)
    working_days = json.loads(sched.working_days_json)
    entries = db.query(models.ScheduleEntry).filter_by(schedule_id=sched.id).all()
    source = next((e for e in entries if e.id == entry_id), None)
    if not source:
        raise HTTPException(status_code=404, detail="Schedule entry not found")
    return compute_valid_targets_for_entry(
        db=db,
        schedule=sched,
        entries=entries,
        source_entry=source,
        view_mode=view_mode,
        entity_id=entity_id,
        working_days=working_days,
    )


# --- Dynamic Conflict Simulation & Rescheduling Assistant ---
@router.post("/conflicts/simulate", response_model=ConflictSimulationResponse)
def simulate_conflict(payload: ConflictSimulationRequest, db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    resource_label, affected, _ = detect_affected_entries(
        db, sched, payload.resource_type, payload.resource_id, payload.day_index, payload.slot_index
    )
    if affected:
        batches = sorted({a.batch_code for a in affected})
        explanation = (
            f"Marking {resource_label} unavailable ({payload.reason}) directly impacts "
            f"{len(affected)} scheduled slot(s) across batch(es): {', '.join(batches)}."
        )
    else:
        explanation = f"No scheduled classes are impacted for {resource_label} in the selected time window."

    return ConflictSimulationResponse(
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        resource_label=resource_label,
        affected_count=len(affected),
        affected_classes=affected,
        explanation=explanation,
    )


@router.post("/reschedule", response_model=RescheduleResponse)
def reschedule_endpoint(payload: RescheduleRequest, db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    feasible, resource_label, affected_count, options = compute_reschedule_options(
        db=db,
        schedule=sched,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        day_index=payload.day_index,
        slot_index=payload.slot_index,
        max_options=payload.max_options,
    )
    for opt in options:
        opt.ai_narrative = explain_reschedule_option(resource_label, opt)

    if affected_count == 0:
        msg = f"No scheduled classes are affected for {resource_label}."
    elif feasible:
        msg = f"Generated {len(options)} validated minimal-disruption swap plan(s) for {resource_label}."
    else:
        msg = f"Could not find a clash-free rescheduling plan for {resource_label} without violating hard constraints."

    return RescheduleResponse(
        feasible=feasible,
        resource_label=resource_label,
        affected_count=affected_count,
        options=options,
        message=msg,
    )


@router.post("/reschedule/approve")
def approve_reschedule(payload: RescheduleApproveRequest, db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    working_days = json.loads(sched.working_days_json)

    if payload.resource_type == "FACULTY":
        fac = db.query(models.Faculty).filter_by(id=payload.resource_id).first()
        res_label = f"{fac.name} ({fac.employee_id})" if fac else f"Faculty #{payload.resource_id}"
    else:
        rm = db.query(models.Room).filter_by(id=payload.resource_id).first()
        res_label = f"{rm.code}" if rm else f"Room #{payload.resource_id}"

    if payload.decision == "REJECTED":
        db.add(
            models.ReschedulingHistory(
                schedule_id=sched.id,
                trigger_type=f"{payload.resource_type}_OUTAGE",
                trigger_resource_id=payload.resource_id,
                trigger_label=res_label,
                disruption_score=payload.option.disruption_score,
                ripple_count=payload.option.ripple_count,
                summary=f"Rejected swap plan: {payload.option.strategy_label}",
                changes_json=json.dumps([c.model_dump() for c in payload.option.changes]),
                status="REJECTED",
            )
        )
        db.commit()
        return {"applied": False, "status": "REJECTED"}

    # Persist the outage record so future validations/solves respect it
    db.add(
        models.UnavailableResource(
            resource_type=payload.resource_type,
            resource_id=payload.resource_id,
            day_index=payload.day_index,
            slot_index=payload.slot_index,
            reason=payload.reason,
            is_active=True,
        )
    )

    entries = db.query(models.ScheduleEntry).filter_by(schedule_id=sched.id).all()
    entry_map = {e.id: e for e in entries}
    for ch in payload.option.changes:
        entry = entry_map.get(ch.entry_id)
        if not entry:
            db.rollback()
            raise HTTPException(status_code=404, detail=f"Schedule entry {ch.entry_id} missing.")
        entry.day_index = ch.to_day_index
        entry.slot_index = ch.to_slot_index
        entry.room_id = ch.to_room_id

    db.flush()
    report = validate_schedule_entries(
        db=db,
        entries=entries,
        working_days=working_days,
        slots_per_day=sched.slots_per_day,
        lunch_after_slot=sched.lunch_after_slot,
    )
    if not report.valid:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail={"message": "Swap validation failed hard constraints", "conflicts": [c.model_dump() for c in report.conflicts]},
        )

    sched.quality_score = _compute_quality_score(entries, sched.slots_per_day)
    sched.validation_passed = True

    ver_count = db.query(models.TimetableVersion).filter_by(schedule_id=sched.id).count()
    snapshot = [
        {
            "batch_id": e.batch_id,
            "subject_id": e.subject_id,
            "faculty_id": e.faculty_id,
            "room_id": e.room_id,
            "day_index": e.day_index,
            "slot_index": e.slot_index,
            "session_type": e.session_type,
            "lab_group_id": e.lab_group_id,
        }
        for e in entries
    ]
    db.add(
        models.TimetableVersion(
            schedule_id=sched.id,
            version_number=ver_count + 1,
            label=f"Swap: {res_label} ({payload.option.strategy_label})",
            snapshot_json=json.dumps(snapshot),
        )
    )
    db.add(
        models.ReschedulingHistory(
            schedule_id=sched.id,
            trigger_type=f"{payload.resource_type}_OUTAGE",
            trigger_resource_id=payload.resource_id,
            trigger_label=res_label,
            disruption_score=payload.option.disruption_score,
            ripple_count=payload.option.ripple_count,
            summary=payload.option.explanation,
            changes_json=json.dumps([c.model_dump() for c in payload.option.changes]),
            status="APPROVED",
        )
    )
    db.add(
        models.ActivityLog(
            action="RESCHEDULE_APPROVED",
            category="RESCHEDULE",
            message=f"Applied {payload.option.strategy_label} for {res_label} (Score {payload.option.disruption_score}, {payload.option.ripple_count} ripples).",
            severity="SUCCESS",
        )
    )
    db.commit()
    return {"applied": True, "status": "APPROVED", "validation": report.model_dump()}


@router.get("/reschedule/history")
def get_reschedule_history(db: Session = Depends(get_db)):
    items = db.query(models.ReschedulingHistory).order_by(models.ReschedulingHistory.id.desc()).limit(30).all()
    return [
        {
            "id": item.id,
            "trigger_type": item.trigger_type,
            "trigger_label": item.trigger_label,
            "disruption_score": item.disruption_score,
            "ripple_count": item.ripple_count,
            "summary": item.summary,
            "changes": json.loads(item.changes_json or "[]"),
            "status": item.status,
            "created_at": item.created_at.isoformat() if item.created_at else "",
        }
        for item in items
    ]


@router.get("/outages")
def list_outages(db: Session = Depends(get_db)):
    outages = db.query(models.UnavailableResource).filter(models.UnavailableResource.is_active.is_(True)).all()
    faculty = {f.id: f for f in db.query(models.Faculty).all()}
    rooms = {r.id: r for r in db.query(models.Room).all()}
    return [
        {
            "id": o.id,
            "resource_type": o.resource_type,
            "resource_id": o.resource_id,
            "resource_label": (
                f"{faculty[o.resource_id].name} ({faculty[o.resource_id].employee_id})"
                if o.resource_type == "FACULTY" and o.resource_id in faculty
                else rooms[o.resource_id].code
                if o.resource_type == "ROOM" and o.resource_id in rooms
                else str(o.resource_id)
            ),
            "day_index": o.day_index,
            "slot_index": o.slot_index,
            "reason": o.reason,
            "created_at": o.created_at.isoformat() if o.created_at else "",
        }
        for o in outages
    ]


@router.delete("/outages/{outage_id}")
def clear_outage(outage_id: int, db: Session = Depends(get_db)):
    out = db.query(models.UnavailableResource).filter_by(id=outage_id).first()
    if not out:
        raise HTTPException(status_code=404, detail="Outage record not found")
    out.is_active = False
    db.commit()
    return {"cleared": True}


@router.get("/versions")
def list_versions(db: Session = Depends(get_db)):
    sched = _get_active_schedule_or_404(db)
    versions = (
        db.query(models.TimetableVersion)
        .filter_by(schedule_id=sched.id)
        .order_by(models.TimetableVersion.version_number.desc())
        .all()
    )
    return [
        {
            "id": v.id,
            "version_number": v.version_number,
            "label": v.label,
            "created_at": v.created_at.isoformat() if v.created_at else "",
        }
        for v in versions
    ]


# --- Analytics & Exports ---
@router.get("/analytics")
def analytics_endpoint(db: Session = Depends(get_db)):
    return get_analytics_payload(db)


@router.get("/export/pdf")
def export_pdf(
    batch_id: Optional[int] = Query(default=None),
    faculty_id: Optional[int] = Query(default=None),
    room_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    sched = _get_active_schedule_or_404(db)
    q = db.query(models.ScheduleEntry).filter_by(schedule_id=sched.id)
    subtitle = "Institutional Master Timetable"
    if batch_id:
        q = q.filter_by(batch_id=batch_id)
        b = db.query(models.Batch).filter_by(id=batch_id).first()
        subtitle = f"Batch Schedule: {b.code}" if b else subtitle
    elif faculty_id:
        q = q.filter_by(faculty_id=faculty_id)
        f = db.query(models.Faculty).filter_by(id=faculty_id).first()
        subtitle = f"Faculty Schedule: {f.name}" if f else subtitle
    elif room_id:
        q = q.filter_by(room_id=room_id)
        r = db.query(models.Room).filter_by(id=room_id).first()
        subtitle = f"Room Schedule: {r.code}" if r else subtitle

    pdf_bytes = generate_timetable_pdf(db, sched, q.all(), subtitle=subtitle)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="nexus-timetable.pdf"'},
    )


@router.get("/export/ics")
def export_ics(
    batch_id: Optional[int] = Query(default=None),
    faculty_id: Optional[int] = Query(default=None),
    room_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
):
    sched = _get_active_schedule_or_404(db)
    q = db.query(models.ScheduleEntry).filter_by(schedule_id=sched.id)
    if batch_id:
        q = q.filter_by(batch_id=batch_id)
    elif faculty_id:
        q = q.filter_by(faculty_id=faculty_id)
    elif room_id:
        q = q.filter_by(room_id=room_id)

    ics_bytes = generate_timetable_ics(db, sched, q.all())
    return Response(
        content=ics_bytes,
        media_type="text/calendar",
        headers={"Content-Disposition": 'attachment; filename="nexus-timetable.ics"'},
    )

