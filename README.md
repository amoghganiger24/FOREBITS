# NEXUS — Institutional Scheduling Intelligence Platform

> **Beyond Timetables. Intelligent Institutional Scheduling.**  
> Built for **HackIgnite 1.0 — PS03: Automated Academic Timetable & Room Conflict Resolution Engine**.

## Pre-Loaded Institutional Dataset
- **6 Departments**: CSE, ECE, EEE, MECH, CIVIL, CHEM
- **16 Student Divisions**: 4 CSE (`CSE-A`..`D`), 3 ECE (`ECE-A`..`C`), 3 EEE (`EEE-A`..`C`), 2 MECH (`MECH-A`..`B`), 2 CIVIL (`CIVIL-A`..`B`), 2 CHEM (`CHEM-A`..`B`)
- **32 Faculty Members**: Employee ID, Name, Department, Email, Designation, Max Weekly Hours, Blocked Availability Windows
- **30 Subjects**: Weekly Lecture & 2-hour Consecutive Lab requirements
- **25 Rooms**: 12 Classrooms (varied capacities 55–120) + 13 Domain-Specific Laboratories
- **Sample CSVs**: Located in [`datasets/`](./datasets/)

## Quick Start (Local)

### 1. Start the FastAPI + OR-Tools CP-SAT Backend
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
- API Docs: `http://127.0.0.1:8000/docs`
- Automatically creates tables, seeds the 16-division dataset, and solves an initial 288-slot zero-clash timetable on startup!

### 2. Start the React + Vite Frontend
```powershell
cd frontend
npm run dev
```
- Open `http://localhost:5173` in your browser.

### 3. Run Automated Verification Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```

## Optional API Keys & Production Deployment
Copy `backend/.env.example` to `backend/.env`:
- **Supabase PostgreSQL**: Set `DATABASE_URL=postgresql+psycopg2://postgres.[REF]:[PASSWORD]@aws-0-ap-south-1.pooler.supabase.com:6543/postgres` (defaults to SQLite `sqlite:///./nexus.db` for zero-config local run).
- **Gemini API (Optional Explanations)**: Set `GEMINI_API_KEY=...` from Google AI Studio (`https://aistudio.google.com/apikey`). Used strictly for natural-language explanations of CP-SAT swap plans; never for scheduling decisions.
- **Deployment**: Deploy `frontend/` on **Vercel** (`VITE_API_URL=https://your-render-api.onrender.com`) and `backend/` on **Render** (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`).

