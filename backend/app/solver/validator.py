from typing import Dict, List, Set, Tuple
from sqlalchemy.orm import Session
from app.database import models
from app.schemas.schemas import ConflictDetail, ValidationReport


def validate_schedule_entries(
    db: Session,
    entries: List[models.ScheduleEntry],
    working_days: List[str],
    slots_per_day: int,
    lunch_after_slot: int,
) -> ValidationReport:
    """
    Independent post-solve / post-edit validator.
    Never trusts the solver blindly — verifies all hard and soft constraints directly.
    """
    conflicts: List[ConflictDetail] = []

    batches = {b.id: b for b in db.query(models.Batch).all()}
    faculty_map = {f.id: f for f in db.query(models.Faculty).all()}
    rooms = {r.id: r for r in db.query(models.Room).all()}
    subjects = {s.id: s for s in db.query(models.Subject).all()}
    requirements = db.query(models.SubjectRequirement).all()

    # Load faculty availability blocks & active outages
    fac_blocked: Set[Tuple[int, int, int]] = set()
    for av in db.query(models.FacultyAvailability).filter(models.FacultyAvailability.is_available.is_(False)).all():
        fac_blocked.add((av.faculty_id, av.day_index, av.slot_index))

    fac_outages: Set[Tuple[int, Optional[int], Optional[int]]] = set()
    room_outages: Set[Tuple[int, Optional[int], Optional[int]]] = set()
    for out in db.query(models.UnavailableResource).filter(models.UnavailableResource.is_active.is_(True)).all():
        if out.resource_type == "FACULTY":
            fac_outages.add((out.resource_id, out.day_index, out.slot_index))
        elif out.resource_type == "ROOM":
            room_outages.add((out.resource_id, out.day_index, out.slot_index))

    def _day_label(d: int) -> str:
        return working_days[d] if 0 <= d < len(working_days) else f"Day {d}"

    # Group by (resource, day, slot) for double-booking detection
    fac_slot_map: Dict[Tuple[int, int, int], List[models.ScheduleEntry]] = {}
    room_slot_map: Dict[Tuple[int, int, int], List[models.ScheduleEntry]] = {}
    batch_slot_map: Dict[Tuple[int, int, int], List[models.ScheduleEntry]] = {}
    lab_groups: Dict[str, List[models.ScheduleEntry]] = {}
    assigned_hours: Dict[Tuple[int, int, str], int] = {}

    for e in entries:
        fac_slot_map.setdefault((e.faculty_id, e.day_index, e.slot_index), []).append(e)
        room_slot_map.setdefault((e.room_id, e.day_index, e.slot_index), []).append(e)
        batch_slot_map.setdefault((e.batch_id, e.day_index, e.slot_index), []).append(e)
        assigned_hours[(e.batch_id, e.subject_id, e.session_type)] = (
            assigned_hours.get((e.batch_id, e.subject_id, e.session_type), 0) + 1
        )
        if e.session_type == "LAB":
            key = e.lab_group_id or f"single-{e.id}"
            lab_groups.setdefault(key, []).append(e)

        batch = batches.get(e.batch_id)
        fac = faculty_map.get(e.faculty_id)
        room = rooms.get(e.room_id)
        subj = subjects.get(e.subject_id)

        # HC: Bounds check
        if not (0 <= e.day_index < len(working_days)) or not (0 <= e.slot_index < slots_per_day):
            conflicts.append(
                ConflictDetail(
                    conflict_type="OUT_OF_BOUNDS_SLOT",
                    severity="HARD",
                    message=f"Entry {e.id} placed outside configured grid ({e.day_index}, slot {e.slot_index}).",
                    day_index=e.day_index,
                    slot_index=e.slot_index,
                    entry_ids=[e.id],
                )
            )

        # HC: Room capacity & availability & lab suitability
        if batch and room:
            if batch.student_count > room.capacity:
                conflicts.append(
                    ConflictDetail(
                        conflict_type="ROOM_CAPACITY_EXCEEDED",
                        severity="HARD",
                        message=(
                            f"Capacity violation: {batch.code} ({batch.student_count} students) exceeds "
                            f"{room.code} capacity ({room.capacity})."
                        ),
                        day_index=e.day_index,
                        slot_index=e.slot_index,
                        entry_ids=[e.id],
                        resource_label=room.code,
                    )
                )
            if not room.is_available or any(
                rid == room.id and (od is None or od == e.day_index) and (os is None or os == e.slot_index)
                for rid, od, os in room_outages
            ):
                conflicts.append(
                    ConflictDetail(
                        conflict_type="ROOM_UNAVAILABLE",
                        severity="HARD",
                        message=f"Room {room.code} is unavailable on {_day_label(e.day_index)} Slot {e.slot_index + 1}.",
                        day_index=e.day_index,
                        slot_index=e.slot_index,
                        entry_ids=[e.id],
                        resource_label=room.code,
                    )
                )
            if e.session_type == "LAB":
                if room.room_type != "LAB":
                    conflicts.append(
                        ConflictDetail(
                            conflict_type="LAB_RESOURCE_MISMATCH",
                            severity="HARD",
                            message=f"Lab session {subj.code if subj else ''} assigned to non-lab classroom {room.code}.",
                            day_index=e.day_index,
                            slot_index=e.slot_index,
                            entry_ids=[e.id],
                            resource_label=room.code,
                        )
                    )
                elif subj and subj.required_lab_domain and room.lab_domain not in (subj.required_lab_domain, "GENERAL"):
                    conflicts.append(
                        ConflictDetail(
                            conflict_type="LAB_DOMAIN_MISMATCH",
                            severity="HARD",
                            message=f"Lab {room.code} ({room.lab_domain}) incompatible with {subj.code} ({subj.required_lab_domain}).",
                            day_index=e.day_index,
                            slot_index=e.slot_index,
                            entry_ids=[e.id],
                            resource_label=room.code,
                        )
                    )

        # HC: Faculty availability
        if fac:
            if (
                not fac.is_available
                or (fac.id, e.day_index, e.slot_index) in fac_blocked
                or any(
                    fid == fac.id and (od is None or od == e.day_index) and (os is None or os == e.slot_index)
                    for fid, od, os in fac_outages
                )
            ):
                conflicts.append(
                    ConflictDetail(
                        conflict_type="FACULTY_UNAVAILABLE",
                        severity="HARD",
                        message=f"{fac.name} is unavailable on {_day_label(e.day_index)} Slot {e.slot_index + 1}.",
                        day_index=e.day_index,
                        slot_index=e.slot_index,
                        entry_ids=[e.id],
                        resource_label=fac.name,
                    )
                )

    # HC: Double-bookings
    for (f_id, d, s), grp in fac_slot_map.items():
        if len(grp) > 1:
            fac = faculty_map.get(f_id)
            batch_codes = ", ".join(batches[g.batch_id].code for g in grp if g.batch_id in batches)
            conflicts.append(
                ConflictDetail(
                    conflict_type="FACULTY_DOUBLE_BOOKING",
                    severity="HARD",
                    message=f"Faculty clash: {fac.name if fac else f_id} assigned to [{batch_codes}] on {_day_label(d)} Slot {s + 1}.",
                    day_index=d,
                    slot_index=s,
                    entry_ids=[g.id for g in grp],
                    resource_label=fac.name if fac else str(f_id),
                )
            )

    for (r_id, d, s), grp in room_slot_map.items():
        if len(grp) > 1:
            room = rooms.get(r_id)
            batch_codes = ", ".join(batches[g.batch_id].code for g in grp if g.batch_id in batches)
            conflicts.append(
                ConflictDetail(
                    conflict_type="ROOM_DOUBLE_BOOKING",
                    severity="HARD",
                    message=f"Room clash: {room.code if room else r_id} double-booked for [{batch_codes}] on {_day_label(d)} Slot {s + 1}.",
                    day_index=d,
                    slot_index=s,
                    entry_ids=[g.id for g in grp],
                    resource_label=room.code if room else str(r_id),
                )
            )

    for (b_id, d, s), grp in batch_slot_map.items():
        if len(grp) > 1:
            batch = batches.get(b_id)
            conflicts.append(
                ConflictDetail(
                    conflict_type="BATCH_DOUBLE_BOOKING",
                    severity="HARD",
                    message=f"Batch clash: {batch.code if batch else b_id} has {len(grp)} classes on {_day_label(d)} Slot {s + 1}.",
                    day_index=d,
                    slot_index=s,
                    entry_ids=[g.id for g in grp],
                    resource_label=batch.code if batch else str(b_id),
                )
            )

    # HC: Consecutive lab block integrity
    for key, grp in lab_groups.items():
        if len(grp) < 2:
            e0 = grp[0]
            conflicts.append(
                ConflictDetail(
                    conflict_type="NON_CONSECUTIVE_LAB",
                    severity="HARD",
                    message=f"Lab group {key} is incomplete (only {len(grp)} slot instead of 2 consecutive slots).",
                    day_index=e0.day_index,
                    slot_index=e0.slot_index,
                    entry_ids=[e.id for e in grp],
                )
            )
            continue
        grp_sorted = sorted(grp, key=lambda item: item.slot_index)
        same_day = len({g.day_index for g in grp_sorted}) == 1
        same_room = len({g.room_id for g in grp_sorted}) == 1
        consecutive = all(
            grp_sorted[i + 1].slot_index == grp_sorted[i].slot_index + 1
            for i in range(len(grp_sorted) - 1)
        )
        crosses_lunch = any(grp_sorted[i].slot_index == lunch_after_slot for i in range(len(grp_sorted) - 1))
        if not (same_day and same_room and consecutive) or crosses_lunch:
            conflicts.append(
                ConflictDetail(
                    conflict_type="NON_CONSECUTIVE_LAB",
                    severity="HARD",
                    message=f"Lab session {key} must occupy consecutive slots in the same lab without spanning lunch.",
                    day_index=grp_sorted[0].day_index,
                    slot_index=grp_sorted[0].slot_index,
                    entry_ids=[g.id for g in grp_sorted],
                )
            )

    # HC: Weekly subject hours compliance (only check when schedule has entries)
    if entries:
        for req in requirements:
            batch = batches.get(req.batch_id)
            subj = subjects.get(req.subject_id)
            lec_actual = assigned_hours.get((req.batch_id, req.subject_id, "LECTURE"), 0)
            lab_actual = assigned_hours.get((req.batch_id, req.subject_id, "LAB"), 0)
            if lec_actual != req.weekly_lecture_hours:
                conflicts.append(
                    ConflictDetail(
                        conflict_type="MISSING_SUBJECT_HOURS",
                        severity="HARD",
                        message=(
                            f"{batch.code if batch else req.batch_id} {subj.code if subj else req.subject_id} "
                            f"lecture hours mismatch: scheduled {lec_actual}h vs required {req.weekly_lecture_hours}h."
                        ),
                    )
                )
            if lab_actual != req.weekly_lab_hours:
                conflicts.append(
                    ConflictDetail(
                        conflict_type="MISSING_LAB_HOURS",
                        severity="HARD",
                        message=(
                            f"{batch.code if batch else req.batch_id} {subj.code if subj else req.subject_id} "
                            f"lab hours mismatch: scheduled {lab_actual}h vs required {req.weekly_lab_hours}h."
                        ),
                    )
                )

    # SOFT: Consecutive lecture fatigue (3+ consecutive slots for faculty)
    for f_id, fac in faculty_map.items():
        for d in range(len(working_days)):
            busy_slots = sorted(
                {s for (fid, day, s) in fac_slot_map.keys() if fid == f_id and day == d}
            )
            streak = 1
            for i in range(1, len(busy_slots)):
                if busy_slots[i] == busy_slots[i - 1] + 1:
                    streak += 1
                    if streak >= 3:
                        conflicts.append(
                            ConflictDetail(
                                conflict_type="FACULTY_CONSECUTIVE_FATIGUE",
                                severity="SOFT",
                                message=f"{fac.name} has {streak} consecutive hours on {_day_label(d)}.",
                                day_index=d,
                                slot_index=busy_slots[i],
                                resource_label=fac.name,
                            )
                        )
                else:
                    streak = 1

    hard_count = sum(1 for c in conflicts if c.severity == "HARD")
    soft_count = sum(1 for c in conflicts if c.severity == "SOFT")

    return ValidationReport(
        valid=hard_count == 0,
        hard_violation_count=hard_count,
        soft_warning_count=soft_count,
        conflicts=conflicts,
        checked_entries=len(entries),
    )

