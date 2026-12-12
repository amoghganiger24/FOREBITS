import json
import time
from typing import Dict, List, Set, Tuple
from ortools.sat.python import cp_model
from sqlalchemy.orm import Session

from app.database import models
from app.schemas.schemas import GenerateTimetableRequest
from app.solver.constraints import (
    FacultySpec,
    RoomSpec,
    SolverContext,
    TaskSpec,
    build_hard_constraints,
    is_room_compatible,
)
from app.solver.optimizer import build_soft_objective
from app.solver.validator import validate_schedule_entries


STATUS_MAP = {
    cp_model.OPTIMAL: "OPTIMAL",
    cp_model.FEASIBLE: "FEASIBLE",
    cp_model.INFEASIBLE: "INFEASIBLE",
    cp_model.UNKNOWN: "UNKNOWN",
    cp_model.MODEL_INVALID: "UNKNOWN",
}


def build_solver_context(
    db: Session,
    working_days: List[str],
    slots_per_day: int,
    lunch_after_slot: int,
) -> Tuple[SolverContext, List[str]]:
    batches = {b.id: b for b in db.query(models.Batch).all()}
    subjects = {s.id: s for s in db.query(models.Subject).all()}
    rooms_db = db.query(models.Room).all()
    faculty_db = db.query(models.Faculty).all()
    assignments = db.query(models.FacultySubjectAssignment).all()
    requirements = {
        (r.batch_id, r.subject_id): r for r in db.query(models.SubjectRequirement).all()
    }
    avails = db.query(models.FacultyAvailability).filter(models.FacultyAvailability.is_available.is_(False)).all()
    outages = db.query(models.UnavailableResource).filter(models.UnavailableResource.is_active.is_(True)).all()

    rooms: Dict[int, RoomSpec] = {
        r.id: RoomSpec(
            id=r.id,
            code=r.code,
            room_type=r.room_type,
            lab_domain=r.lab_domain,
            capacity=r.capacity,
            is_available=r.is_available,
        )
        for r in rooms_db
    }

    fac_blocked_map: Dict[int, Set[Tuple[int, int]]] = {}
    for av in avails:
        fac_blocked_map.setdefault(av.faculty_id, set()).add((av.day_index, av.slot_index))

    faculty: Dict[int, FacultySpec] = {
        f.id: FacultySpec(
            id=f.id,
            employee_id=f.employee_id,
            name=f.name,
            max_weekly_hours=f.max_weekly_hours,
            is_available=f.is_available,
            blocked_slots=fac_blocked_map.get(f.id, set()),
        )
        for f in faculty_db
    }

    room_outages: Set[Tuple[int, int, int]] = set()
    faculty_outages: Set[Tuple[int, int, int]] = set()
    num_days = len(working_days)
    for out in outages:
        days = [out.day_index] if out.day_index is not None else range(num_days)
        slots = [out.slot_index] if out.slot_index is not None else range(slots_per_day)
        for d in days:
            for s in slots:
                if out.resource_type == "ROOM":
                    room_outages.add((out.resource_id, d, s))
                elif out.resource_type == "FACULTY":
                    faculty_outages.add((out.resource_id, d, s))

    tasks: List[TaskSpec] = []
    warnings: List[str] = []

    if not assignments:
        warnings.append("No faculty-subject assignments found in database.")

    for assign in assignments:
        batch = batches.get(assign.batch_id)
        subj = subjects.get(assign.subject_id)
        fac = faculty.get(assign.faculty_id)
        if not batch or not subj or not fac:
            continue

        req = requirements.get((batch.id, subj.id))
        lec_h = req.weekly_lecture_hours if req else subj.weekly_lecture_hours
        lab_h = req.weekly_lab_hours if req else subj.weekly_lab_hours

        for _ in range(lec_h):
            t = TaskSpec(
                task_idx=len(tasks),
                batch_id=batch.id,
                batch_code=batch.code,
                batch_size=batch.student_count,
                subject_id=subj.id,
                subject_code=subj.code,
                faculty_id=fac.id,
                faculty_name=fac.name,
                session_type="LECTURE",
                duration=1,
                required_lab_domain=None,
            )
            t.compatible_room_ids = [r_id for r_id, rm in rooms.items() if is_room_compatible(t, rm)]
            tasks.append(t)

        block_size = max(1, subj.lab_block_size)
        if lab_h > 0:
            num_blocks = lab_h // block_size
            for b_idx in range(num_blocks):
                t = TaskSpec(
                    task_idx=len(tasks),
                    batch_id=batch.id,
                    batch_code=batch.code,
                    batch_size=batch.student_count,
                    subject_id=subj.id,
                    subject_code=subj.code,
                    faculty_id=fac.id,
                    faculty_name=fac.name,
                    session_type="LAB",
                    duration=block_size,
                    required_lab_domain=subj.required_lab_domain,
                    lab_group_key=f"{batch.code}-{subj.code}-L{b_idx + 1}",
                )
                t.compatible_room_ids = [r_id for r_id, rm in rooms.items() if is_room_compatible(t, rm)]
                tasks.append(t)

    ctx = SolverContext(
        num_days=num_days,
        slots_per_day=slots_per_day,
        lunch_after_slot=lunch_after_slot,
        tasks=tasks,
        rooms=rooms,
        faculty=faculty,
        batch_ids=list(batches.keys()),
        room_outages=room_outages,
        faculty_outages=faculty_outages,
    )
    return ctx, warnings


def _compute_quality_score(entries: List[models.ScheduleEntry], slots_per_day: int) -> float:
    if not entries:
        return 0.0
    batch_day_slots: Dict[Tuple[int, int], List[int]] = {}
    late_count = 0
    for e in entries:
        batch_day_slots.setdefault((e.batch_id, e.day_index), []).append(e.slot_index)
        if e.slot_index == slots_per_day - 1:
            late_count += 1

    idle_gaps = 0
    for slots in batch_day_slots.values():
        if len(slots) <= 1:
            continue
        s_sorted = sorted(set(slots))
        for i in range(len(s_sorted) - 1):
            diff = s_sorted[i + 1] - s_sorted[i] - 1
            if diff > 0:
                idle_gaps += diff

    penalty = min(40.0, idle_gaps * 0.6 + late_count * 0.25)
    return round(max(50.0, 100.0 - penalty), 1)


def generate_schedule(db: Session, req: GenerateTimetableRequest) -> Tuple[models.Schedule, List[str]]:
    """
    Generate a conflict-free timetable using Google OR-Tools CP-SAT,
    persist to database, and run independent post-solve validation.
    """
    t0 = time.perf_counter()
    ctx, pre_warnings = build_solver_context(
        db=db,
        working_days=req.working_days,
        slots_per_day=req.slots_per_day,
        lunch_after_slot=req.lunch_after_slot,
    )

    if not ctx.tasks:
        sched = models.Schedule(
            name=req.name,
            solver_status="INFEASIBLE",
            solve_time_ms=round((time.perf_counter() - t0) * 1000, 2),
            objective_score=0.0,
            quality_score=0.0,
            working_days_json=json.dumps(req.working_days),
            slots_per_day=req.slots_per_day,
            lunch_after_slot=req.lunch_after_slot,
            weights_json=req.weights.model_dump_json(),
            validation_passed=False,
            validation_summary="No schedulable tasks found.",
            is_active=False,
        )
        db.add(sched)
        db.commit()
        return sched, pre_warnings or ["No assignments/subjects to schedule."]

    model = cp_model.CpModel()
    mv, infeasibility_reasons = build_hard_constraints(model, ctx)

    if infeasibility_reasons or mv is None:
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        sched = models.Schedule(
            name=req.name,
            solver_status="INFEASIBLE",
            solve_time_ms=elapsed_ms,
            objective_score=0.0,
            quality_score=0.0,
            working_days_json=json.dumps(req.working_days),
            slots_per_day=req.slots_per_day,
            lunch_after_slot=req.lunch_after_slot,
            weights_json=req.weights.model_dump_json(),
            validation_passed=False,
            validation_summary="; ".join(infeasibility_reasons[:5]),
            is_active=False,
        )
        db.add(sched)
        db.add(
            models.ActivityLog(
                action="TIMETABLE_INFEASIBLE",
                category="SOLVER",
                message=f"Timetable generation detected infeasibility: {infeasibility_reasons[0]}",
                severity="ERROR",
            )
        )
        db.commit()
        return sched, infeasibility_reasons

    build_soft_objective(model, ctx, mv, req.weights)

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(req.max_time_seconds)
    solver.parameters.num_search_workers = 4
    solver.parameters.cp_model_probing_level = 0

    raw_status = solver.Solve(model)
    status_label = STATUS_MAP.get(raw_status, "UNKNOWN")
    elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)

    if status_label not in ("OPTIMAL", "FEASIBLE"):
        reasons = [
            f"CP-SAT solver returned status {status_label}. Check faculty max weekly hours, room capacities, or overlapping unavailable windows."
        ]
        sched = models.Schedule(
            name=req.name,
            solver_status=status_label,
            solve_time_ms=elapsed_ms,
            objective_score=0.0,
            quality_score=0.0,
            working_days_json=json.dumps(req.working_days),
            slots_per_day=req.slots_per_day,
            lunch_after_slot=req.lunch_after_slot,
            weights_json=req.weights.model_dump_json(),
            validation_passed=False,
            validation_summary=reasons[0],
            is_active=False,
        )
        db.add(sched)
        db.add(
            models.ActivityLog(
                action="TIMETABLE_SOLVE_FAILED",
                category="SOLVER",
                message=reasons[0],
                severity="ERROR",
            )
        )
        db.commit()
        return sched, reasons

    db.query(models.Schedule).filter(models.Schedule.is_active.is_(True)).update({"is_active": False})

    sched = models.Schedule(
        name=req.name,
        solver_status=status_label,
        solve_time_ms=elapsed_ms,
        objective_score=round(float(solver.ObjectiveValue()), 2),
        quality_score=100.0,
        working_days_json=json.dumps(req.working_days),
        slots_per_day=req.slots_per_day,
        lunch_after_slot=req.lunch_after_slot,
        weights_json=req.weights.model_dump_json(),
        validation_passed=False,
        is_active=True,
    )
    db.add(sched)
    db.flush()

    created_entries: List[models.ScheduleEntry] = []
    for t in ctx.tasks:
        d = solver.Value(mv.day_var[t.task_idx])
        s = solver.Value(mv.slot_var[t.task_idx])
        chosen_room_id = next(
            r_id for r_id in t.compatible_room_ids if solver.Value(mv.in_room[(t.task_idx, r_id)]) == 1
        )
        for off in range(t.duration):
            entry = models.ScheduleEntry(
                schedule_id=sched.id,
                batch_id=t.batch_id,
                subject_id=t.subject_id,
                faculty_id=t.faculty_id,
                room_id=chosen_room_id,
                day_index=d,
                slot_index=s + off,
                session_type=t.session_type,
                lab_group_id=t.lab_group_key,
                is_locked=False,
            )
            db.add(entry)
            created_entries.append(entry)

    db.flush()

    report = validate_schedule_entries(
        db=db,
        entries=created_entries,
        working_days=req.working_days,
        slots_per_day=req.slots_per_day,
        lunch_after_slot=req.lunch_after_slot,
    )
    sched.validation_passed = report.valid
    sched.quality_score = _compute_quality_score(created_entries, req.slots_per_day)
    sched.validation_summary = (
        f"Verified {report.checked_entries} entries: {report.hard_violation_count} hard violations, "
        f"{report.soft_warning_count} soft warnings."
    )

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
        for e in created_entries
    ]
    db.add(
        models.TimetableVersion(
            schedule_id=sched.id,
            version_number=1,
            label=f"Initial CP-SAT Solve ({status_label})",
            snapshot_json=json.dumps(snapshot),
        )
    )
    db.add(
        models.ActivityLog(
            action="TIMETABLE_GENERATED",
            category="SOLVER",
            message=f"Generated {len(created_entries)} class slots in {elapsed_ms} ms ({status_label}, Quality {sched.quality_score}%).",
            severity="SUCCESS" if report.valid else "WARNING",
        )
    )
    db.commit()
    db.refresh(sched)
    return sched, []
