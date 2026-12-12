# NEXUS — REST API Reference

Base URL (local): `http://127.0.0.1:8000/api` (Interactive Swagger UI at `http://127.0.0.1:8000/docs`).

## Institutional Data & Ingestion
- `GET /health` — Health check
- `POST /seed?force=true&generate_initial=true` — Reset & seed 6 departments, 16 divisions, 32 faculty, 30 subjects, 25 rooms, and generate initial CP-SAT timetable
- `POST /upload/csv` — Multipart CSV upload (`entity_type`: `departments` | `batches` | `faculty` | `rooms` | `subjects` | `assignments`) with Pandas validation
- `GET/POST /departments`, `DELETE /departments/{id}`
- `GET/POST /batches`, `DELETE /batches/{id}`
- `GET/POST /faculty`, `PATCH /faculty/{id}/availability`, `DELETE /faculty/{id}`
- `GET/POST /rooms`, `PATCH /rooms/{id}/status`, `DELETE /rooms/{id}`
- `GET/POST /subjects`, `DELETE /subjects/{id}`
- `GET/POST /assignments`, `DELETE /assignments/{id}`

## Scheduling & Validation
- `POST /timetable/generate` — Run OR-Tools CP-SAT solver with configurable days, slots, lunch boundary, and soft-constraint weights
- `GET /timetable` — Fetch active schedule + independent validation report
- `GET /timetable/batch/{batch_id}` | `/faculty/{faculty_id}` | `/room/{room_id}` — Filtered timetable views
- `POST /timetable/validate` — Validate active schedule or simulate a manual move in-memory
- `POST /timetable/move` — Validate and persist manual drag-and-drop move (rejects any hard conflict)

## Dynamic Conflict & Swap Assistant
- `POST /conflicts/simulate` — Identify affected classes & batches for a faculty or room outage
- `POST /reschedule` — Compute top-N ranked minimal-disruption CP-SAT swap recommendations with ripple analysis
- `POST /reschedule/approve` — Approve or reject a swap recommendation, atomically updating schedule & saving a `TimetableVersion`
- `GET /reschedule/history`, `GET /outages`, `DELETE /outages/{id}`, `GET /versions`

## Analytics & Exports
- `GET /analytics` — KPIs, faculty workload, room utilization, department breakdown, activity feed
- `GET /export/pdf` — Multi-page ReportLab landscape PDF (supports `?batch_id=`, `?faculty_id=`, `?room_id=`)
- `GET /export/ics` — Standard recurring `.ics` calendar export

