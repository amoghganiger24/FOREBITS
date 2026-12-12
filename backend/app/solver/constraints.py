from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple
from ortools.sat.python import cp_model


@dataclass
class TaskSpec:
    task_idx: int
    batch_id: int
    batch_code: str
    batch_size: int
    subject_id: int
    subject_code: str
    faculty_id: int
    faculty_name: str
    session_type: str  # "LECTURE" | "LAB"
    duration: int  # 1 for lecture, 2 for lab
    required_lab_domain: Optional[str]
    compatible_room_ids: List[int] = field(default_factory=list)
    lab_group_key: Optional[str] = None


@dataclass
class RoomSpec:
    id: int
    code: str
    room_type: str
    lab_domain: Optional[str]
    capacity: int
    is_available: bool


@dataclass
class FacultySpec:
    id: int
    employee_id: str
    name: str
    max_weekly_hours: int
    is_available: bool
    blocked_slots: Set[Tuple[int, int]] = field(default_factory=set)


@dataclass
class SolverContext:
    num_days: int
    slots_per_day: int
    lunch_after_slot: int
    tasks: List[TaskSpec]
    rooms: Dict[int, RoomSpec]
    faculty: Dict[int, FacultySpec]
    batch_ids: List[int]
    room_outages: Set[Tuple[int, int, int]]  # (room_id, day_index, slot_index)
    faculty_outages: Set[Tuple[int, int, int]]  # (faculty_id, day_index, slot_index)


@dataclass
class ModelVariables:
    start_abs: Dict[int, cp_model.IntVar]
    day_var: Dict[int, cp_model.IntVar]
    slot_var: Dict[int, cp_model.IntVar]
    in_room: Dict[Tuple[int, int], cp_model.IntVar]
    batch_occ: Dict[Tuple[int, int, int], List[cp_model.IntVar]]
    faculty_occ: Dict[Tuple[int, int, int], List[cp_model.IntVar]]


def is_valid_start_slot(duration: int, slot: int, slots_per_day: int, lunch_after_slot: int) -> bool:
    if slot < 0 or slot + duration > slots_per_day:
        return False
    if duration > 1:
        for offset in range(duration - 1):
            if slot + offset == lunch_after_slot:
                return False
    return True


def is_room_compatible(task: TaskSpec, room: RoomSpec) -> bool:
    if not room.is_available:
        return False
    if room.capacity < task.batch_size:
        return False
    if task.session_type == "LAB":
        if room.room_type != "LAB":
            return False
        if task.required_lab_domain and room.lab_domain:
            if room.lab_domain not in (task.required_lab_domain, "GENERAL"):
                return False
    else:
        if room.room_type != "CLASSROOM":
            return False
    return True


def build_hard_constraints(
    model: cp_model.CpModel,
    ctx: SolverContext,
) -> Tuple[Optional[ModelVariables], List[str]]:
    """
    Interval + AddNoOverlap CP-SAT formulation:
      - Flattened weekly timeline: abs_slot = day * slots_per_day + slot.
      - Each task has start_abs[t], day_var[t], slot_var[t], and optional room intervals.
      - Batch, Faculty, and Room non-overlapping enforced natively via AddNoOverlap.
      - Symmetry breaking across identical lectures of the same (batch, subject).
    """
    infeasibility_reasons: List[str] = []

    start_abs: Dict[int, cp_model.IntVar] = {}
    day_var: Dict[int, cp_model.IntVar] = {}
    slot_var: Dict[int, cp_model.IntVar] = {}
    in_room: Dict[Tuple[int, int], cp_model.IntVar] = {}

    batch_intervals: Dict[int, List[cp_model.IntervalVar]] = {}
    faculty_intervals: Dict[int, List[cp_model.IntervalVar]] = {}
    room_intervals: Dict[int, List[cp_model.IntervalVar]] = {}

    batch_occ: Dict[Tuple[int, int, int], List[cp_model.IntVar]] = {}
    faculty_occ: Dict[Tuple[int, int, int], List[cp_model.IntVar]] = {}

    # Check faculty weekly capacity feasibility upfront
    fac_required_hours: Dict[int, int] = {}
    for t in ctx.tasks:
        fac_required_hours[t.faculty_id] = fac_required_hours.get(t.faculty_id, 0) + t.duration
    for f_id, req_h in fac_required_hours.items():
        fac = ctx.faculty[f_id]
        if req_h > fac.max_weekly_hours:
            infeasibility_reasons.append(
                f"Faculty {fac.name} ({fac.employee_id}) is assigned {req_h}h/week, exceeding max_weekly_hours ({fac.max_weekly_hours}h)."
            )

    for t in ctx.tasks:
        fac = ctx.faculty[t.faculty_id]
        if not fac.is_available:
            infeasibility_reasons.append(
                f"Faculty {fac.name} ({fac.employee_id}) is marked globally unavailable for {t.batch_code} {t.subject_code}."
            )
            continue

        if not t.compatible_room_ids:
            infeasibility_reasons.append(
                f"No compatible {t.session_type} room found for {t.batch_code} ({t.batch_size} students) "
                f"subject {t.subject_code} (domain={t.required_lab_domain})."
            )
            continue

        # Build allowed (day, slot) pairs considering lunch boundary & faculty availability
        allowed_tuples: List[Tuple[int, int, int]] = []
        for d in range(ctx.num_days):
            for s in range(ctx.slots_per_day):
                if not is_valid_start_slot(t.duration, s, ctx.slots_per_day, ctx.lunch_after_slot):
                    continue
                fac_ok = True
                for off in range(t.duration):
                    sk = s + off
                    if (d, sk) in fac.blocked_slots or (t.faculty_id, d, sk) in ctx.faculty_outages:
                        fac_ok = False
                        break
                if not fac_ok:
                    continue
                # At least one compatible room must be online at (d, s..s+dur-1)
                any_room_ok = any(
                    all((r_id, d, s + off) not in ctx.room_outages for off in range(t.duration))
                    for r_id in t.compatible_room_ids
                )
                if any_room_ok:
                    allowed_tuples.append((d * ctx.slots_per_day + s, d, s))

        if not allowed_tuples:
            infeasibility_reasons.append(
                f"Zero valid time slots exist for {t.batch_code} - {t.subject_code} ({t.session_type}) taught by {fac.name}."
            )
            continue

        st = model.NewIntVarFromDomain(
            cp_model.Domain.FromValues([tup[0] for tup in allowed_tuples]),
            f"st_{t.task_idx}",
        )
        dv = model.NewIntVar(0, ctx.num_days - 1, f"d_{t.task_idx}")
        sv = model.NewIntVar(0, ctx.slots_per_day - 1, f"s_{t.task_idx}")
        model.AddAllowedAssignments([st, dv, sv], allowed_tuples)

        start_abs[t.task_idx] = st
        day_var[t.task_idx] = dv
        slot_var[t.task_idx] = sv

        iv = model.NewFixedSizeIntervalVar(st, t.duration, f"iv_{t.task_idx}")
        batch_intervals.setdefault(t.batch_id, []).append(iv)
        faculty_intervals.setdefault(t.faculty_id, []).append(iv)

        # Optional room assignment variables
        r_bools: List[cp_model.IntVar] = []
        for r_id in t.compatible_room_ids:
            rb = model.NewBoolVar(f"ir_{t.task_idx}_{r_id}")
            in_room[(t.task_idx, r_id)] = rb
            r_bools.append(rb)
            riv = model.NewOptionalFixedSizeIntervalVar(st, t.duration, rb, f"riv_{t.task_idx}_{r_id}")
            room_intervals.setdefault(r_id, []).append(riv)

            # Exclude room outages when rb == 1
            for d in range(ctx.num_days):
                for s in range(ctx.slots_per_day):
                    if any((r_id, d, s + off) in ctx.room_outages for off in range(t.duration)):
                        abs_s = d * ctx.slots_per_day + s
                        # If rb == 1 then st != abs_s
                        is_at_abs = model.NewBoolVar(f"out_{t.task_idx}_{r_id}_{abs_s}")
                        model.Add(st == abs_s).OnlyEnforceIf(is_at_abs)
                        model.Add(st != abs_s).OnlyEnforceIf(is_at_abs.Not())
                        model.AddBoolOr([rb.Not(), is_at_abs.Not()])

        model.AddExactlyOne(r_bools)

        # Lightweight slot occupancy booleans for soft-constraint gap & fatigue modeling
        for abs_s, d, s in allowed_tuples:
            at_start = model.NewBoolVar(f"at_{t.task_idx}_{abs_s}")
            model.Add(st == abs_s).OnlyEnforceIf(at_start)
            model.Add(st != abs_s).OnlyEnforceIf(at_start.Not())
            for off in range(t.duration):
                batch_occ.setdefault((t.batch_id, d, s + off), []).append(at_start)
                faculty_occ.setdefault((t.faculty_id, d, s + off), []).append(at_start)

    if infeasibility_reasons:
        return None, infeasibility_reasons

    # HC1-HC3: Zero double-bookings via native CP-SAT AddNoOverlap
    for b_id, ivs in batch_intervals.items():
        if len(ivs) > 1:
            model.AddNoOverlap(ivs)
    for f_id, ivs in faculty_intervals.items():
        if len(ivs) > 1:
            model.AddNoOverlap(ivs)
    for r_id, ivs in room_intervals.items():
        if len(ivs) > 1:
            model.AddNoOverlap(ivs)

    # HC4: Spread lectures of the same (batch, subject) across distinct days + break lecture symmetry!
    subj_lectures: Dict[Tuple[int, int], List[int]] = {}
    for t in ctx.tasks:
        if t.session_type == "LECTURE":
            subj_lectures.setdefault((t.batch_id, t.subject_id), []).append(t.task_idx)

    for (b_id, subj_id), t_indices in subj_lectures.items():
        if len(t_indices) <= 1:
            continue
        if len(t_indices) <= ctx.num_days:
            # Strict increasing day breaks all k! permutations AND prevents 2 lectures on same day
            for i in range(len(t_indices) - 1):
                model.Add(day_var[t_indices[i]] < day_var[t_indices[i + 1]])
        else:
            for i in range(len(t_indices) - 1):
                model.Add(start_abs[t_indices[i]] < start_abs[t_indices[i + 1]])

    return ModelVariables(
        start_abs=start_abs,
        day_var=day_var,
        slot_var=slot_var,
        in_room=in_room,
        batch_occ=batch_occ,
        faculty_occ=faculty_occ,
    ), []
