# NEXUS — System Architecture

## Overview
**NEXUS (Institutional Scheduling Intelligence Platform)** separates presentation, API orchestration, constraint optimization, and relational persistence into four modular layers:

1. **Frontend (`frontend/`)**: React 18 + TypeScript + Vite + Tailwind CSS v4 (Dark Enterprise Glassmorphic UI), TanStack Query for state synchronization, React Hook Form + Zod for schema-validated forms, `dnd-kit` for manual drag-and-drop scheduling, and Recharts for workload/utilization analytics.
2. **REST API (`backend/app/api/`)**: FastAPI with strict Pydantic request/response contracts, transactional database updates, Pandas CSV validation, ReportLab multi-page PDF generation, and `icalendar` `.ics` exports.
3. **Deterministic CP-SAT Engine (`backend/app/solver/`)**:
   - `constraints.py`: Interval + `AddNoOverlap` CP-SAT formulation enforcing all 10 hard constraints (zero batch/faculty/room double-bookings, capacity compliance, domain-matched consecutive lab blocks without lunch split, faculty availability windows, max weekly hours, and lecture day-spread symmetry breaking).
   - `optimizer.py`: Configurable weighted soft-constraint objective (student idle gaps, faculty idle gaps, 3+ consecutive lecture fatigue, late evening slots, room capacity waste).
   - `validator.py`: Independent post-solve and post-edit verifier — never blindly trusts solver output.
   - `rescheduler.py`: Two-tier minimal-disruption CP-SAT rescheduler (searches zero-ripple solutions first, then minimal-ripple swaps with no-good cuts for top-N ranked options).
4. **Database (`backend/app/database/`)**: SQLAlchemy 2.0 ORM supporting both zero-config local SQLite (`sqlite:///./nexus.db`) and managed Supabase PostgreSQL (`DATABASE_URL`).

## Mathematical CP-SAT Formulation
For each session task $t \in T$ (1-hour lecture or 2-hour atomic lab block):
- Decision variable $\text{start}_t \in \text{AllowedSlots}_t$ on flattened weekly timeline $d \cdot S + s$ (excluding lunch-crossing start slots and faculty-unavailable slots).
- Room assignment boolean $r_{t, k} \in \{0, 1\}$ across compatible rooms $R_t$ ($\text{capacity}_k \ge \text{batch\_size}_t$, matching room type & lab domain), with $\sum_{k \in R_t} r_{t, k} = 1$.
- Optional room intervals `NewOptionalFixedSizeIntervalVar(start_t, duration_t, r_{t,k})` + `AddNoOverlap` per batch, per faculty, and per room.
- Solver status honestly differentiates `OPTIMAL`, `FEASIBLE`, `INFEASIBLE`, and `UNKNOWN`.

