from typing import Dict, List, Tuple
from ortools.sat.python import cp_model
from app.schemas.schemas import SoftConstraintWeights
from app.solver.constraints import ModelVariables, SolverContext


def build_soft_objective(
    model: cp_model.CpModel,
    ctx: SolverContext,
    mv: ModelVariables,
    weights: SoftConstraintWeights,
) -> None:
    """
    Attach configurable weighted soft constraints to the CP-SAT minimization objective:
      1. Student idle gaps within a day
      2. Faculty idle gaps within a day
      3. Consecutive lecture fatigue (3+ back-to-back slots for faculty)
      4. Undesirable late-evening slots (last slot of day)
      5. Room capacity waste (oversized hall for smaller batch)
    """
    penalties: List[cp_model.LinearExpr] = []

    # 1. Student idle gaps
    if weights.student_idle_gap > 0:
        b_active: Dict[Tuple[int, int, int], cp_model.IntVar] = {}
        for b_id in ctx.batch_ids:
            for d in range(ctx.num_days):
                for s in range(ctx.slots_per_day):
                    occ = mv.batch_occ.get((b_id, d, s), [])
                    u = model.NewBoolVar(f"bu_{b_id}_{d}_{s}")
                    if occ:
                        model.Add(u == sum(occ))
                    else:
                        model.Add(u == 0)
                    b_active[(b_id, d, s)] = u

                for s in range(1, ctx.slots_per_day - 1):
                    # Natural lunch gap between lunch_after_slot and lunch_after_slot + 1 is not penalized
                    if s == ctx.lunch_after_slot:
                        continue
                    before = model.NewBoolVar(f"bb_{b_id}_{d}_{s}")
                    after = model.NewBoolVar(f"ba_{b_id}_{d}_{s}")
                    model.AddMaxEquality(before, [b_active[(b_id, d, k)] for k in range(0, s)])
                    model.AddMaxEquality(after, [b_active[(b_id, d, k)] for k in range(s + 1, ctx.slots_per_day)])
                    gap = model.NewBoolVar(f"bgap_{b_id}_{d}_{s}")
                    model.Add(gap >= before + after - b_active[(b_id, d, s)] - 1)
                    penalties.append(gap * weights.student_idle_gap)

    # 2 & 3. Faculty idle gaps and consecutive teaching fatigue
    need_fac_u = weights.faculty_idle_gap > 0 or weights.consecutive_lecture_fatigue > 0
    if need_fac_u:
        f_active: Dict[Tuple[int, int, int], cp_model.IntVar] = {}
        for f_id in ctx.faculty.keys():
            for d in range(ctx.num_days):
                for s in range(ctx.slots_per_day):
                    occ = mv.faculty_occ.get((f_id, d, s), [])
                    u = model.NewBoolVar(f"fu_{f_id}_{d}_{s}")
                    if occ:
                        model.Add(u == sum(occ))
                    else:
                        model.Add(u == 0)
                    f_active[(f_id, d, s)] = u

                if weights.faculty_idle_gap > 0:
                    for s in range(1, ctx.slots_per_day - 1):
                        if s == ctx.lunch_after_slot:
                            continue
                        before = model.NewBoolVar(f"fb_{f_id}_{d}_{s}")
                        after = model.NewBoolVar(f"fa_{f_id}_{d}_{s}")
                        model.AddMaxEquality(before, [f_active[(f_id, d, k)] for k in range(0, s)])
                        model.AddMaxEquality(after, [f_active[(f_id, d, k)] for k in range(s + 1, ctx.slots_per_day)])
                        gap = model.NewBoolVar(f"fgap_{f_id}_{d}_{s}")
                        model.Add(gap >= before + after - f_active[(f_id, d, s)] - 1)
                        penalties.append(gap * weights.faculty_idle_gap)

                if weights.consecutive_lecture_fatigue > 0 and ctx.slots_per_day >= 3:
                    for s in range(ctx.slots_per_day - 2):
                        fatigue = model.NewBoolVar(f"ffat_{f_id}_{d}_{s}")
                        model.Add(
                            fatigue
                            >= f_active[(f_id, d, s)]
                            + f_active[(f_id, d, s + 1)]
                            + f_active[(f_id, d, s + 2)]
                            - 2
                        )
                        penalties.append(fatigue * weights.consecutive_lecture_fatigue)

    # 4. Undesirable late slot (last slot of day)
    last_slot = ctx.slots_per_day - 1
    if weights.undesirable_late_slot > 0:
        for t in ctx.tasks:
            is_late = model.NewBoolVar(f"late_{t.task_idx}")
            end_slot = last_slot - t.duration + 1
            model.Add(mv.slot_var[t.task_idx] >= end_slot).OnlyEnforceIf(is_late)
            model.Add(mv.slot_var[t.task_idx] < end_slot).OnlyEnforceIf(is_late.Not())
            penalties.append(is_late * weights.undesirable_late_slot)

    # 5. Room capacity waste
    if weights.room_capacity_waste > 0:
        for (t_idx, r_id), rb in mv.in_room.items():
            task = ctx.tasks[t_idx]
            waste_bucket = max(0, (ctx.rooms[r_id].capacity - task.batch_size) // 10)
            if waste_bucket > 0:
                penalties.append(rb * (waste_bucket * weights.room_capacity_waste))

    if penalties:
        model.Minimize(sum(penalties))
