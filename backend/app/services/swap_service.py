from typing import Dict, List, Optional, Set, Tuple
from sqlalchemy.orm import Session

from app.database import models
from app.schemas.schemas import ValidationReport
from app.solver.validator import validate_schedule_entries


def _get_entry_block(entries: List[models.ScheduleEntry], entry: models.ScheduleEntry) -> List[models.ScheduleEntry]:
    if entry.session_type == "LAB" and entry.lab_group_id:
        grp = [e for e in entries if e.lab_group_id == entry.lab_group_id]
        return sorted(grp, key=lambda item: item.slot_index)
    return [entry]


def _snapshot(entries: List[models.ScheduleEntry]) -> Dict[int, Tuple[int, int, int]]:
    return {e.id: (e.day_index, e.slot_index, e.room_id) for e in entries}


def _restore(entries: List[models.ScheduleEntry], snap: Dict[int, Tuple[int, int, int]]) -> None:
    for e in entries:
        d, s, r = snap[e.id]
        e.day_index = d
        e.slot_index = s
        e.room_id = r


def _load_room_context(db: Session):
    batches = {b.id: b for b in db.query(models.Batch).all()}
    subjects = {s.id: s for s in db.query(models.Subject).all()}
    rooms = {r.id: r for r in db.query(models.Room).all()}
    room_outages: List[Tuple[int, Optional[int], Optional[int]]] = []
    for out in (
        db.query(models.UnavailableResource)
        .filter(models.UnavailableResource.is_active.is_(True), models.UnavailableResource.resource_type == "ROOM")
        .all()
    ):
        room_outages.append((out.resource_id, out.day_index, out.slot_index))
    return batches, subjects, rooms, room_outages


def _is_room_out(room_id: int, day_idx: int, slot_idx: int, room_outages: List[Tuple[int, Optional[int], Optional[int]]]) -> bool:
    return any(
        rid == room_id and (od is None or od == day_idx) and (os is None or os == slot_idx)
        for rid, od, os in room_outages
    )


def find_compatible_free_room(
    entry: models.ScheduleEntry,
    day_idx: int,
    slots: List[int],
    occupied_room_slots: Set[Tuple[int, int, int]],
    preferred_room_ids: List[int],
    batches: Dict[int, models.Batch],
    subjects: Dict[int, models.Subject],
    rooms: Dict[int, models.Room],
    room_outages: List[Tuple[int, Optional[int], Optional[int]]],
) -> Optional[int]:
    batch = batches.get(entry.batch_id)
    subj = subjects.get(entry.subject_id)
    if not batch:
        return None

    def _fits(room: models.Room) -> bool:
        if not room.is_available or room.capacity < batch.student_count:
            return False
        if entry.session_type == "LAB":
            if room.room_type != "LAB":
                return False
            if subj and subj.required_lab_domain and room.lab_domain not in (subj.required_lab_domain, "GENERAL"):
                return False
        else:
            if room.room_type != "CLASSROOM":
                return False
        for s in slots:
            if _is_room_out(room.id, day_idx, s, room_outages):
                return False
            if (room.id, day_idx, s) in occupied_room_slots:
                return False
        return True

    seen: Set[int] = set()
    for pref_id in preferred_room_ids:
        if pref_id in seen:
            continue
        seen.add(pref_id)
        rm = rooms.get(pref_id)
        if rm and _fits(rm):
            return rm.id

    candidates = [rm for rm in rooms.values() if rm.id not in seen and _fits(rm)]
    candidates.sort(key=lambda rm: (rm.capacity - batch.student_count, rm.code))
    return candidates[0].id if candidates else None


def find_free_room_for_move(
    db: Session,
    entries: List[models.ScheduleEntry],
    moved_block: List[models.ScheduleEntry],
    target_day_index: int,
    target_slots: List[int],
) -> Optional[int]:
    batches, subjects, rooms, room_outages = _load_room_context(db)
    moved_ids = {e.id for e in moved_block}
    occupied = {(e.room_id, e.day_index, e.slot_index) for e in entries if e.id not in moved_ids}
    rep = moved_block[0]
    return find_compatible_free_room(
        entry=rep,
        day_idx=target_day_index,
        slots=target_slots,
        occupied_room_slots=occupied,
        preferred_room_ids=[rep.room_id],
        batches=batches,
        subjects=subjects,
        rooms=rooms,
        room_outages=room_outages,
    )


def _apply_block(block: List[models.ScheduleEntry], day_idx: int, start_slot: int, room_id: int) -> None:
    for off, item in enumerate(block):
        item.day_index = day_idx
        item.slot_index = start_slot + off
        item.room_id = room_id


def attempt_swap_entries(
    db: Session,
    entries: List[models.ScheduleEntry],
    source_entry: models.ScheduleEntry,
    target_entry: models.ScheduleEntry,
    working_days: List[str],
    slots_per_day: int,
    lunch_after_slot: int,
) -> Tuple[bool, str, ValidationReport]:
    """
    Attempt to swap two scheduled classes (lecture<->lecture, lab<->lab, or lab<->lecture/pair)
    across any row/column combination while validating every hard constraint independently.
    Mutates `entries` in-place ONLY when a zero-hard-conflict swap is found; otherwise restores original state.
    """
    block_a = _get_entry_block(entries, source_entry)
    block_b = _get_entry_block(entries, target_entry)
    ids_a = {e.id for e in block_a}
    ids_b = {e.id for e in block_b}

    if ids_a & ids_b:
        report = validate_schedule_entries(db, entries, working_days, slots_per_day, lunch_after_slot)
        return False, "Select two different classes to swap.", report

    batches, subjects, rooms, room_outages = _load_room_context(db)
    snap = _snapshot(entries)

    d_a, s_a, r_a = block_a[0].day_index, block_a[0].slot_index, block_a[0].room_id
    d_b, s_b, r_b = block_b[0].day_index, block_b[0].slot_index, block_b[0].room_id

    best_fail_report: Optional[ValidationReport] = None
    best_fail_msg = "Swap rejected due to a hard constraint violation."

    def _try_candidate(assignments: List[Tuple[List[models.ScheduleEntry], int, int, int]]) -> Optional[ValidationReport]:
        nonlocal best_fail_report, best_fail_msg
        _restore(entries, snap)
        for blk, day_i, start_s, room_i in assignments:
            _apply_block(blk, day_i, start_s, room_i)
        report = validate_schedule_entries(db, entries, working_days, slots_per_day, lunch_after_slot)
        if report.valid:
            return report
        if best_fail_report is None or report.hard_violation_count < best_fail_report.hard_violation_count:
            best_fail_report = report
            hard_only = [c for c in report.conflicts if c.severity == "HARD"]
            if hard_only:
                best_fail_msg = hard_only[0].message
        return None

    def _try_with_smart_rooms(plan: List[Tuple[List[models.ScheduleEntry], int, int, List[int]]]) -> Optional[Tuple[ValidationReport, bool]]:
        """Try picking compatible free rooms for each block in `plan` and validate."""
        involved_ids = {e.id for blk, _, _, _ in plan for e in blk}
        occupied = {
            (e.room_id, e.day_index, e.slot_index)
            for e in entries
            if e.id not in involved_ids
        }
        chosen: List[Tuple[List[models.ScheduleEntry], int, int, int]] = []
        room_adjusted = False
        for blk, day_i, start_s, pref_rooms in plan:
            slots = [start_s + off for off in range(len(blk))]
            rid = find_compatible_free_room(
                entry=blk[0],
                day_idx=day_i,
                slots=slots,
                occupied_room_slots=occupied,
                preferred_room_ids=pref_rooms,
                batches=batches,
                subjects=subjects,
                rooms=rooms,
                room_outages=room_outages,
            )
            if rid is None:
                return None
            if rid not in pref_rooms:
                room_adjusted = True
            for s in slots:
                occupied.add((rid, day_i, s))
            chosen.append((blk, day_i, start_s, rid))

        rep = _try_candidate(chosen)
        if rep is not None:
            return rep, room_adjusted
        return None

    def _fmt_label(blk: List[models.ScheduleEntry], day_i: int, start_s: int) -> str:
        subj = subjects.get(blk[0].subject_id)
        code = subj.code if subj else f"#{blk[0].id}"
        day_name = working_days[day_i] if 0 <= day_i < len(working_days) else f"D{day_i}"
        if len(blk) > 1:
            return f"{code} ({day_name} Slots {start_s + 1}–{start_s + len(blk)})"
        return f"{code} ({day_name} Slot {start_s + 1})"

    # --- Case 1: Equal duration swap (1h Lecture <-> 1h Lecture OR 2h Lab <-> 2h Lab) ---
    if len(block_a) == len(block_b):
        # 1a. Direct swap of time slots + rooms
        rep = _try_candidate([(block_a, d_b, s_b, r_b), (block_b, d_a, s_a, r_a)])
        if rep is not None:
            msg = f"Swapped {_fmt_label(block_a, d_a, s_a)} ↔ {_fmt_label(block_b, d_b, s_b)} (0 hard conflicts)."
            return True, msg, rep

        # 1b. Swap time slots, keep each class's original room
        rep = _try_candidate([(block_a, d_b, s_b, r_a), (block_b, d_a, s_a, r_b)])
        if rep is not None:
            msg = f"Swapped {_fmt_label(block_a, d_a, s_a)} ↔ {_fmt_label(block_b, d_b, s_b)} keeping original rooms (0 hard conflicts)."
            return True, msg, rep

        # 1c. Swap time slots with automatic compatible free room assignment if a room clashed
        smart = _try_with_smart_rooms(
            [
                (block_a, d_b, s_b, [r_b, r_a]),
                (block_b, d_a, s_a, [r_a, r_b]),
            ]
        )
        if smart is not None:
            rep, adjusted = smart
            suffix = " (auto-assigned compatible free room)" if adjusted else ""
            msg = f"Swapped {_fmt_label(block_a, d_a, s_a)} ↔ {_fmt_label(block_b, d_b, s_b)}{suffix} — 0 hard conflicts."
            return True, msg, rep

    # --- Case 2: Unequal duration swap (2h Lab <-> 1h Lecture, or 2h Lab <-> 2 adjacent 1h Lectures) ---
    else:
        if len(block_a) > len(block_b):
            lab_blk, lec_blk = block_a, block_b
            d_lab, s_lab, r_lab = d_a, s_a, r_a
            d_lec, s_lec, r_lec = d_b, s_b, r_b
        else:
            lab_blk, lec_blk = block_b, block_a
            d_lab, s_lab, r_lab = d_b, s_b, r_b
            d_lec, s_lec, r_lec = d_a, s_a, r_a

        lab_len = len(lab_blk)
        lec_entry = lec_blk[0]
        candidate_lab_starts = [
            st
            for st in (s_lec, s_lec - 1)
            if 0 <= st and st + lab_len <= slots_per_day and st != lunch_after_slot
        ]

        for cand_start in candidate_lab_starts:
            adj_slot = cand_start + 1 if cand_start == s_lec else cand_start
            # Check if the adjacent slot holds another 1h lecture for the same batch
            adj_same_batch = [
                e
                for e in entries
                if e.day_index == d_lec
                and e.slot_index == adj_slot
                and e.batch_id == lab_blk[0].batch_id
                and e.id != lec_entry.id
                and e.session_type == "LECTURE"
            ]

            if not adj_same_batch:
                # Try placing the single lecture into either slot vacated by the lab
                for target_lec_slot in (s_lab, s_lab + 1):
                    smart = _try_with_smart_rooms(
                        [
                            (lab_blk, d_lec, cand_start, [r_lab]),
                            (lec_blk, d_lab, target_lec_slot, [r_lec]),
                        ]
                    )
                    if smart is not None:
                        rep, _ = smart
                        msg = (
                            f"Swapped {_fmt_label(lab_blk, d_lab, s_lab)} ↔ {_fmt_label(lec_blk, d_lec, s_lec)} "
                            f"(lab placed on {working_days[d_lec]} Slots {cand_start + 1}–{cand_start + lab_len}, 0 hard conflicts)."
                        )
                        return True, msg, rep
            elif len(adj_same_batch) == 1:
                adj_blk = [adj_same_batch[0]]
                r_adj = adj_blk[0].room_id
                for slot_for_lec, slot_for_adj in ((s_lab, s_lab + 1), (s_lab + 1, s_lab)):
                    smart = _try_with_smart_rooms(
                        [
                            (lab_blk, d_lec, cand_start, [r_lab]),
                            (lec_blk, d_lab, slot_for_lec, [r_lec, r_adj]),
                            (adj_blk, d_lab, slot_for_adj, [r_adj, r_lec]),
                        ]
                    )
                    if smart is not None:
                        rep, _ = smart
                        msg = (
                            f"Swapped 2h lab {_fmt_label(lab_blk, d_lab, s_lab)} with 2 adjacent lectures on "
                            f"{working_days[d_lec]} Slots {cand_start + 1}–{cand_start + lab_len} (0 hard conflicts)."
                        )
                        return True, msg, rep

    # Nothing valid found — restore original DB state cleanly
    _restore(entries, snap)
    if best_fail_report is None:
        best_fail_report = validate_schedule_entries(db, entries, working_days, slots_per_day, lunch_after_slot)
        if len(block_a) != len(block_b):
            best_fail_msg = (
                "Cannot swap a 2-hour consecutive lab into that slot without crossing lunch or creating a faculty/batch clash."
            )
    return False, best_fail_msg, best_fail_report


def compute_valid_targets_for_entry(
    db: Session,
    schedule: models.Schedule,
    entries: List[models.ScheduleEntry],
    source_entry: models.ScheduleEntry,
    view_mode: str,
    entity_id: int,
    working_days: List[str],
) -> Dict[str, object]:
    """
    Fast in-memory preview of all clash-free swap target entry IDs and empty movable cells
    for `source_entry` inside the user's current grid view (BATCH / FACULTY / ROOM).
    """
    num_days = len(working_days)
    slots_per_day = schedule.slots_per_day
    lunch_after_slot = schedule.lunch_after_slot

    batches, subjects, rooms, room_outages = _load_room_context(db)
    faculty_map = {f.id: f for f in db.query(models.Faculty).all()}
    fac_blocked: Set[Tuple[int, int, int]] = {
        (av.faculty_id, av.day_index, av.slot_index)
        for av in db.query(models.FacultyAvailability).filter(models.FacultyAvailability.is_available.is_(False)).all()
    }
    fac_outages: List[Tuple[int, Optional[int], Optional[int]]] = [
        (out.resource_id, out.day_index, out.slot_index)
        for out in db.query(models.UnavailableResource)
        .filter(models.UnavailableResource.is_active.is_(True), models.UnavailableResource.resource_type == "FACULTY")
        .all()
    ]

    def _is_fac_unavailable(fac_id: int, d: int, s: int) -> bool:
        fac = faculty_map.get(fac_id)
        if not fac or not fac.is_available:
            return True
        if (fac_id, d, s) in fac_blocked:
            return True
        return any(
            fid == fac_id and (od is None or od == d) and (os is None or os == s)
            for fid, od, os in fac_outages
        )

    def _can_place_plan(plan: List[Tuple[List[models.ScheduleEntry], int, int, List[int]]]) -> bool:
        involved_ids = {e.id for blk, _, _, _ in plan for e in blk}
        fac_busy = {(e.faculty_id, e.day_index, e.slot_index) for e in entries if e.id not in involved_ids}
        batch_busy = {(e.batch_id, e.day_index, e.slot_index) for e in entries if e.id not in involved_ids}
        room_busy = {(e.room_id, e.day_index, e.slot_index) for e in entries if e.id not in involved_ids}

        for blk, day_i, start_s, pref_rooms in plan:
            dur = len(blk)
            if not (0 <= day_i < num_days) or start_s < 0 or start_s + dur > slots_per_day:
                return False
            if dur > 1 and any(start_s + off == lunch_after_slot for off in range(dur - 1)):
                return False
            rep = blk[0]
            slots = [start_s + off for off in range(dur)]
            for s in slots:
                if _is_fac_unavailable(rep.faculty_id, day_i, s):
                    return False
                if (rep.faculty_id, day_i, s) in fac_busy:
                    return False
                if (rep.batch_id, day_i, s) in batch_busy:
                    return False
            rid = find_compatible_free_room(
                entry=rep,
                day_idx=day_i,
                slots=slots,
                occupied_room_slots=room_busy,
                preferred_room_ids=pref_rooms,
                batches=batches,
                subjects=subjects,
                rooms=rooms,
                room_outages=room_outages,
            )
            if rid is None:
                return False
            for s in slots:
                fac_busy.add((rep.faculty_id, day_i, s))
                batch_busy.add((rep.batch_id, day_i, s))
                room_busy.add((rid, day_i, s))
        return True

    block_a = _get_entry_block(entries, source_entry)
    ids_a = {e.id for e in block_a}
    d_a, s_a, r_a = block_a[0].day_index, block_a[0].slot_index, block_a[0].room_id

    vm = view_mode.upper()
    view_entries = [
        e
        for e in entries
        if (vm == "BATCH" and e.batch_id == entity_id)
        or (vm == "FACULTY" and e.faculty_id == entity_id)
        or (vm == "ROOM" and e.room_id == entity_id)
    ]

    # 1. Check valid swap targets among entries in the current view
    swappable_ids: Set[int] = set()
    checked_blocks: Set[Tuple[int, ...]] = set()
    for cand in view_entries:
        if cand.id in ids_a:
            continue
        block_b = _get_entry_block(entries, cand)
        b_key = tuple(e.id for e in block_b)
        if b_key in checked_blocks:
            continue
        checked_blocks.add(b_key)

        d_b, s_b, r_b = block_b[0].day_index, block_b[0].slot_index, block_b[0].room_id
        ok = False
        if len(block_a) == len(block_b):
            ok = _can_place_plan([(block_a, d_b, s_b, [r_b, r_a]), (block_b, d_a, s_a, [r_a, r_b])])
        else:
            if len(block_a) > len(block_b):
                lab_blk, lec_blk = block_a, block_b
                d_lab, s_lab, r_lab = d_a, s_a, r_a
                d_lec, s_lec, r_lec = d_b, s_b, r_b
            else:
                lab_blk, lec_blk = block_b, block_a
                d_lab, s_lab, r_lab = d_b, s_b, r_b
                d_lec, s_lec, r_lec = d_a, s_a, r_a
            lab_len = len(lab_blk)
            lec_entry = lec_blk[0]
            for cand_start in (s_lec, s_lec - 1):
                if cand_start < 0 or cand_start + lab_len > slots_per_day or cand_start == lunch_after_slot:
                    continue
                adj_slot = cand_start + 1 if cand_start == s_lec else cand_start
                adj_same_batch = [
                    e
                    for e in entries
                    if e.day_index == d_lec
                    and e.slot_index == adj_slot
                    and e.batch_id == lab_blk[0].batch_id
                    and e.id != lec_entry.id
                    and e.session_type == "LECTURE"
                ]
                if not adj_same_batch:
                    if any(
                        _can_place_plan([(lab_blk, d_lec, cand_start, [r_lab]), (lec_blk, d_lab, ts, [r_lec])])
                        for ts in (s_lab, s_lab + 1)
                    ):
                        ok = True
                        break
                elif len(adj_same_batch) == 1:
                    adj_blk = [adj_same_batch[0]]
                    r_adj = adj_blk[0].room_id
                    if any(
                        _can_place_plan(
                            [
                                (lab_blk, d_lec, cand_start, [r_lab]),
                                (lec_blk, d_lab, s1, [r_lec, r_adj]),
                                (adj_blk, d_lab, s2, [r_adj, r_lec]),
                            ]
                        )
                        for s1, s2 in ((s_lab, s_lab + 1), (s_lab + 1, s_lab))
                    ):
                        ok = True
                        break
        if ok:
            swappable_ids.update(b_key)

    # 2. Check valid empty cells to move source_entry into
    occupied_view_cells = {(e.day_index, e.slot_index) for e in view_entries}
    movable_cells: List[Dict[str, int]] = []
    for d in range(num_days):
        for s in range(slots_per_day):
            if (d, s) in occupied_view_cells:
                continue
            if _can_place_plan([(block_a, d, s, [r_a])]):
                movable_cells.append({"day_index": d, "slot_index": s})

    return {
        "entry_id": source_entry.id,
        "swappable_entry_ids": sorted(swappable_ids),
        "movable_cells": movable_cells,
    }
