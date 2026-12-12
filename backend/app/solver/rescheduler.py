import json
from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple
from ortools.sat.python import cp_model
from sqlalchemy.orm import Session

from app.database import models
from app.schemas.schemas import (
    AffectedClassInfo,
    RescheduleOption,
    SwapChangeItem,
)
from app.solver.constraints import is_room_compatible, is_valid_start_slot
from app.solver.scheduler import build_solver_context


@dataclass
class UnitBlock:
    """Represents either a single 1-hour lecture or an atomic 2-hour lab block in the active schedule."""
    unit_key: str
    entry_ids: List[int]
    batch_id: int
    batch_code: str
    batch_size: int
    subject_id: int
    subject_code: str
    faculty_id: int
    faculty_name: str
    session_type: str
    duration: int
    required_lab_domain: Optional[str]
    orig_day: int
    orig_slot: int
    orig_room_id: int
    orig_room_code: str
    is_affected: bool
    compatible_room_ids: List[int]


def _group_entries_into_units(
    db: Session,
    entries: List[models.ScheduleEntry],
    affected_entry_ids: Set[int],
    rooms_map: Dict[int, models.Room],
    batches_map: Dict[int, models.Batch],
    subjects_map: Dict[int, models.Subject],
    faculty_map: Dict[int, models.Faculty],
) -> List[UnitBlock]:
    units: List[UnitBlock] = []
    lab_buckets: Dict[str, List[models.ScheduleEntry]] = {}
    singles: List[models.ScheduleEntry] = []

    for e in entries:
        if e.session_type == "LAB" and e.lab_group_id:
            lab_buckets.setdefault(e.lab_group_id, []).append(e)
        else:
            singles.append(e)

    def _compat_rooms(batch: models.Batch, subj: models.Subject, session_type: str) -> List[int]:
        res = []
        for r_id, rm in rooms_map.items():
            if not rm.is_available or rm.capacity < batch.student_count:
                continue
            if session_type == "LAB":
                if rm.room_type != "LAB":
                    continue
                if subj.required_lab_domain and rm.lab_domain not in (subj.required_lab_domain, "GENERAL"):
                    continue
            else:
                if rm.room_type != "CLASSROOM":
                    continue
            res.append(r_id)
        return res

    for e in singles:
        b = batches_map[e.batch_id]
        s = subjects_map[e.subject_id]
        f = faculty_map[e.faculty_id]
        r = rooms_map[e.room_id]
        units.append(
            UnitBlock(
                unit_key=f"E-{e.id}",
                entry_ids=[e.id],
                batch_id=b.id,
                batch_code=b.code,
                batch_size=b.student_count,
                subject_id=s.id,
                subject_code=s.code,
                faculty_id=f.id,
                faculty_name=f.name,
                session_type=e.session_type,
                duration=1,
                required_lab_domain=s.required_lab_domain,
                orig_day=e.day_index,
                orig_slot=e.slot_index,
                orig_room_id=r.id,
                orig_room_code=r.code,
                is_affected=e.id in affected_entry_ids,
                compatible_room_ids=_compat_rooms(b, s, e.session_type),
            )
        )

    for grp_key, grp in lab_buckets.items():
        grp_sorted = sorted(grp, key=lambda item: item.slot_index)
        first = grp_sorted[0]
        b = batches_map[first.batch_id]
        s = subjects_map[first.subject_id]
        f = faculty_map[first.faculty_id]
        r = rooms_map[first.room_id]
        units.append(
            UnitBlock(
                unit_key=f"L-{grp_key}",
                entry_ids=[g.id for g in grp_sorted],
                batch_id=b.id,
                batch_code=b.code,
                batch_size=b.student_count,
                subject_id=s.id,
                subject_code=s.code,
                faculty_id=f.id,
                faculty_name=f.name,
                session_type="LAB",
                duration=len(grp_sorted),
                required_lab_domain=s.required_lab_domain,
                orig_day=first.day_index,
                orig_slot=first.slot_index,
                orig_room_id=r.id,
                orig_room_code=r.code,
                is_affected=any(g.id in affected_entry_ids for g in grp_sorted),
                compatible_room_ids=_compat_rooms(b, s, "LAB"),
            )
        )

    return units


def detect_affected_entries(
    db: Session,
    schedule: models.Schedule,
    resource_type: str,
    resource_id: int,
    day_index: Optional[int],
    slot_index: Optional[int],
) -> Tuple[str, List[AffectedClassInfo], Set[int]]:
    working_days = json.loads(schedule.working_days_json)
    entries = db.query(models.ScheduleEntry).filter(models.ScheduleEntry.schedule_id == schedule.id).all()
    batches = {b.id: b for b in db.query(models.Batch).all()}
    subjects = {s.id: s for s in db.query(models.Subject).all()}
    faculty = {f.id: f for f in db.query(models.Faculty).all()}
    rooms = {r.id: r for r in db.query(models.Room).all()}

    if resource_type == "FACULTY":
        fac = faculty.get(resource_id)
        resource_label = f"{fac.name} ({fac.employee_id})" if fac else f"Faculty #{resource_id}"
    else:
        rm = rooms.get(resource_id)
        resource_label = f"{rm.code} ({rm.name})" if rm else f"Room #{resource_id}"

    affected_ids: Set[int] = set()
    affected_lab_groups: Set[str] = set()
    for e in entries:
        matches_resource = (
            (resource_type == "FACULTY" and e.faculty_id == resource_id)
            or (resource_type == "ROOM" and e.room_id == resource_id)
        )
        matches_day = day_index is None or e.day_index == day_index
        matches_slot = slot_index is None or e.slot_index == slot_index
        if matches_resource and matches_day and matches_slot:
            affected_ids.add(e.id)
            if e.lab_group_id:
                affected_lab_groups.add(e.lab_group_id)

    # Expand to full atomic lab blocks
    for e in entries:
        if e.lab_group_id and e.lab_group_id in affected_lab_groups:
            affected_ids.add(e.id)

    affected_list: List[AffectedClassInfo] = []
    for e in entries:
        if e.id in affected_ids:
            b = batches[e.batch_id]
            s = subjects[e.subject_id]
            f = faculty[e.faculty_id]
            r = rooms[e.room_id]
            affected_list.append(
                AffectedClassInfo(
                    entry_id=e.id,
                    batch_code=b.code,
                    subject_code=s.code,
                    subject_name=s.name,
                    faculty_name=f.name,
                    room_code=r.code,
                    day_index=e.day_index,
                    day_name=working_days[e.day_index] if e.day_index < len(working_days) else f"D{e.day_index}",
                    slot_index=e.slot_index,
                    session_type=e.session_type,
                    lab_group_id=e.lab_group_id,
                )
            )

    affected_list.sort(key=lambda item: (item.day_index, item.slot_index, item.batch_code))
    return resource_label, affected_list, affected_ids


def compute_reschedule_options(
    db: Session,
    schedule: models.Schedule,
    resource_type: str,
    resource_id: int,
    day_index: Optional[int],
    slot_index: Optional[int],
    max_options: int = 3,
) -> Tuple[bool, str, int, List[RescheduleOption]]:
    """
    Minimal-Disruption & Ripple-Effect CP-SAT Rescheduler:
    1. Freezes unaffected classes as heavily preferred, allowing minimal ripple swaps only if needed.
    2. Never violates any hard constraint (batch/faculty/room double-booking, capacity, lab consecutiveness, availability).
    3. Iteratively adds no-good cuts to surface top `max_options` distinct ranked swap plans.
    """
    working_days: List[str] = json.loads(schedule.working_days_json)
    num_days = len(working_days)
    slots_per_day = schedule.slots_per_day
    lunch_after = schedule.lunch_after_slot

    resource_label, affected_info, affected_ids = detect_affected_entries(
        db, schedule, resource_type, resource_id, day_index, slot_index
    )
    if not affected_ids:
        return True, resource_label, 0, []

    entries = db.query(models.ScheduleEntry).filter(models.ScheduleEntry.schedule_id == schedule.id).all()
    batches_map = {b.id: b for b in db.query(models.Batch).all()}
    subjects_map = {s.id: s for s in db.query(models.Subject).all()}
    faculty_map = {f.id: f for f in db.query(models.Faculty).all()}
    rooms_map = {r.id: r for r in db.query(models.Room).all()}

    ctx, _ = build_solver_context(db, working_days, slots_per_day, lunch_after)

    # Add simulated outage to context outages
    sim_days = [day_index] if day_index is not None else list(range(num_days))
    sim_slots = [slot_index] if slot_index is not None else list(range(slots_per_day))
    for d in sim_days:
        for s in sim_slots:
            if resource_type == "FACULTY":
                ctx.faculty_outages.add((resource_id, d, s))
            else:
                ctx.room_outages.add((resource_id, d, s))

    units = _group_entries_into_units(
        db, entries, affected_ids, rooms_map, batches_map, subjects_map, faculty_map
    )

    def _solve_pass(allow_ripple: bool, excluded_signatures: List[List[Tuple[int, int, int, int]]]) -> Optional[RescheduleOption]:
        model = cp_model.CpModel()
        x: Dict[Tuple[int, int, int, int], cp_model.IntVar] = {}
        batch_occ: Dict[Tuple[int, int, int], List[cp_model.IntVar]] = {}
        fac_occ: Dict[Tuple[int, int, int], List[cp_model.IntVar]] = {}
        room_occ: Dict[Tuple[int, int, int], List[cp_model.IntVar]] = {}

        disruption_terms: List[cp_model.LinearExpr] = []
        unit_vars: Dict[int, List[Tuple[Tuple[int, int, int, int], cp_model.IntVar]]] = {}

        for u_idx, u in enumerate(units):
            fac_spec = ctx.faculty[u.faculty_id]
            u_list: List[Tuple[Tuple[int, int, int, int], cp_model.IntVar]] = []

            if not u.is_affected and not allow_ripple:
                # Freeze unaffected unit strictly at its original (day, slot, room)
                d, s, r_id = u.orig_day, u.orig_slot, u.orig_room_id
                var = model.NewConstant(1)
                key = (u_idx, d, s, r_id)
                x[key] = var
                u_list.append((key, var))
                for off in range(u.duration):
                    batch_occ.setdefault((u.batch_id, d, s + off), []).append(var)
                    fac_occ.setdefault((u.faculty_id, d, s + off), []).append(var)
                    room_occ.setdefault((r_id, d, s + off), []).append(var)
                unit_vars[u_idx] = u_list
                continue

            for d in range(num_days):
                for s in range(slots_per_day):
                    if not is_valid_start_slot(u.duration, s, slots_per_day, lunch_after):
                        continue
                    fac_ok = True
                    for off in range(u.duration):
                        sk = s + off
                        if (d, sk) in fac_spec.blocked_slots or (u.faculty_id, d, sk) in ctx.faculty_outages:
                            fac_ok = False
                            break
                    if not fac_ok:
                        continue

                    for r_id in u.compatible_room_ids:
                        room_ok = True
                        for off in range(u.duration):
                            if (r_id, d, s + off) in ctx.room_outages:
                                room_ok = False
                                break
                        if not room_ok:
                            continue

                        var = model.NewBoolVar(f"rx_{u_idx}_{d}_{s}_{r_id}")
                        key = (u_idx, d, s, r_id)
                        x[key] = var
                        u_list.append((key, var))

                        for off in range(u.duration):
                            sk = s + off
                            batch_occ.setdefault((u.batch_id, d, sk), []).append(var)
                            fac_occ.setdefault((u.faculty_id, d, sk), []).append(var)
                            room_occ.setdefault((r_id, d, sk), []).append(var)

                        # Disruption weighting
                        same_time = d == u.orig_day and s == u.orig_slot
                        same_room = r_id == u.orig_room_id
                        if same_time and same_room:
                            cost = 0
                        elif not u.is_affected:
                            # Ripple cost: heavily penalize moving unaffected classes
                            cost = 100 + (0 if same_time else 40) + (0 if same_room else 15)
                        else:
                            # Affected class: prefer keeping same time (room swap only) over moving slot
                            cost = (0 if same_time else 25) + (0 if same_room else 10)
                        if cost > 0:
                            disruption_terms.append(var * cost)

            if not u_list:
                return None
            model.Add(sum(v for _, v in u_list) == 1)
            unit_vars[u_idx] = u_list

        # Enforce zero double-bookings
        for occ_dict in (batch_occ, fac_occ, room_occ):
            for vars_list in occ_dict.values():
                if len(vars_list) > 1:
                    model.Add(sum(vars_list) <= 1)

        # No-good cuts to ensure each option proposes a genuinely different plan
        for sig in excluded_signatures:
            matched_vars = [x[k] for k in sig if k in x]
            if matched_vars and len(matched_vars) == len(sig):
                model.Add(sum(matched_vars) <= len(matched_vars) - 1)

        if disruption_terms:
            model.Minimize(sum(disruption_terms))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 6.0
        solver.parameters.num_search_workers = 4
        solver.parameters.cp_model_probing_level = 0
        status = solver.Solve(model)
        if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            return None

        changes: List[SwapChangeItem] = []
        sig: List[Tuple[int, int, int, int]] = []
        batches_touched: Set[str] = set()
        ripple_count = 0
        rooms_changed = 0
        slots_changed = 0

        for u_idx, u in enumerate(units):
            for key, var in unit_vars[u_idx]:
                if solver.Value(var) == 1:
                    _, d, s, r_id = key
                    if u.is_affected or d != u.orig_day or s != u.orig_slot or r_id != u.orig_room_id:
                        sig.append(key)
                    if d != u.orig_day or s != u.orig_slot or r_id != u.orig_room_id:
                        to_room = rooms_map[r_id]
                        if not u.is_affected:
                            ripple_count += 1
                        if r_id != u.orig_room_id:
                            rooms_changed += 1
                        if d != u.orig_day or s != u.orig_slot:
                            slots_changed += 1
                        batches_touched.add(u.batch_code)
                        for idx_in_block, entry_id in enumerate(u.entry_ids):
                            changes.append(
                                SwapChangeItem(
                                    entry_id=entry_id,
                                    batch_code=u.batch_code,
                                    subject_code=u.subject_code,
                                    faculty_name=u.faculty_name,
                                    session_type=u.session_type,
                                    from_day_index=u.orig_day,
                                    from_day_name=working_days[u.orig_day],
                                    from_slot_index=u.orig_slot + idx_in_block,
                                    from_room_code=u.orig_room_code,
                                    to_day_index=d,
                                    to_day_name=working_days[d],
                                    to_slot_index=s + idx_in_block,
                                    to_room_id=r_id,
                                    to_room_code=to_room.code,
                                    is_ripple=not u.is_affected,
                                )
                            )
                    break

        excluded_signatures.append(sig)
        total_score = round(float(solver.ObjectiveValue()), 1) if disruption_terms else 0.0
        strategy = (
            "Same-Slot Room Reallocation (Zero Time Shift)"
            if slots_changed == 0 and ripple_count == 0
            else "Zero-Ripple Time & Room Shift"
            if ripple_count == 0
            else f"Minimal-Ripple Swap ({ripple_count} cascading adjustment{'s' if ripple_count > 1 else ''})"
        )
        explanation = (
            f"Resolves {len(affected_info)} affected slot(s) for {resource_label} by moving "
            f"{len(changes)} slot(s) across {len(batches_touched)} batch(es) with {ripple_count} downstream ripple change(s) "
            f"and zero hard-constraint violations."
        )
        return RescheduleOption(
            rank=0,
            strategy_label=strategy,
            disruption_score=total_score,
            classes_moved=len(changes),
            ripple_count=ripple_count,
            batches_affected=len(batches_touched),
            rooms_changed=rooms_changed,
            slots_changed=slots_changed,
            explanation=explanation,
            changes=changes,
        )

    options: List[RescheduleOption] = []
    excluded_sigs: List[List[Tuple[int, int, int, int]]] = []

    # First search zero-ripple solutions
    for _ in range(max_options):
        opt = _solve_pass(allow_ripple=False, excluded_signatures=excluded_sigs)
        if opt is None:
            break
        options.append(opt)

    # If fewer than max_options found (or zero-ripple infeasible), search ripple-enabled solutions
    while len(options) < max_options:
        opt = _solve_pass(allow_ripple=True, excluded_signatures=excluded_sigs)
        if opt is None:
            break
        options.append(opt)

    options.sort(key=lambda o: (o.disruption_score, o.ripple_count, o.classes_moved))
    for i, opt in enumerate(options, start=1):
        opt.rank = i

    return len(options) > 0, resource_label, len(affected_info), options

