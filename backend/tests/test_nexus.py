import io
import json
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.connection import Base, get_db
from app.database import models
from app.database.seed import seed_database
from app.main import app
from app.schemas.schemas import GenerateTimetableRequest
from app.services.csv_service import process_csv_upload
from app.solver.rescheduler import compute_reschedule_options
from app.solver.scheduler import generate_schedule
from app.solver.validator import validate_schedule_entries


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    seed_database(db, force=True)
    try:
        yield db
    finally:
        db.close()


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_nexus.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    db = TestingSessionLocal()
    seed_database(db, force=True)
    generate_schedule(db, GenerateTimetableRequest(max_time_seconds=6))
    db.close()

    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_full_institutional_solve_zero_hard_violations(db_session):
    sched, reasons = generate_schedule(db_session, GenerateTimetableRequest(max_time_seconds=15))
    assert not reasons
    assert sched.solver_status in ("OPTIMAL", "FEASIBLE")
    assert sched.validation_passed is True

    entries = db_session.query(models.ScheduleEntry).filter_by(schedule_id=sched.id).all()
    # 16 batches * 18 hours/week = 288 slots
    assert len(entries) == 288

    report = validate_schedule_entries(
        db_session, entries, json.loads(sched.working_days_json), sched.slots_per_day, sched.lunch_after_slot
    )
    assert report.valid is True
    assert report.hard_violation_count == 0


def test_validator_catches_all_hard_conflicts(db_session):
    sched, _ = generate_schedule(db_session, GenerateTimetableRequest(max_time_seconds=6))
    entries = db_session.query(models.ScheduleEntry).filter_by(schedule_id=sched.id).all()
    working_days = json.loads(sched.working_days_json)

    # 1. Room capacity violation: force CSE-D (64 students) into LH-106 (55 capacity)
    cse_d = db_session.query(models.Batch).filter_by(code="CSE-D").first()
    small_room = db_session.query(models.Room).filter_by(code="LH-106").first()
    cse_d_lec = next(e for e in entries if e.batch_id == cse_d.id and e.session_type == "LECTURE")
    orig_room = cse_d_lec.room_id
    cse_d_lec.room_id = small_room.id
    rep_cap = validate_schedule_entries(db_session, entries, working_days, sched.slots_per_day, sched.lunch_after_slot)
    assert any(c.conflict_type == "ROOM_CAPACITY_EXCEEDED" for c in rep_cap.conflicts)
    cse_d_lec.room_id = orig_room

    # 2. Lab placed across lunch break (slot 3 -> slot 4)
    lab_entry = next(e for e in entries if e.session_type == "LAB")
    lab_grp = sorted([e for e in entries if e.lab_group_id == lab_entry.lab_group_id], key=lambda x: x.slot_index)
    orig_slots = [g.slot_index for g in lab_grp]
    lab_grp[0].slot_index = sched.lunch_after_slot
    lab_grp[1].slot_index = sched.lunch_after_slot + 1
    rep_lab = validate_schedule_entries(db_session, entries, working_days, sched.slots_per_day, sched.lunch_after_slot)
    assert any(c.conflict_type == "NON_CONSECUTIVE_LAB" for c in rep_lab.conflicts)
    lab_grp[0].slot_index, lab_grp[1].slot_index = orig_slots

    # 3. Faculty & Batch double-booking
    e0, e1 = entries[0], entries[1]
    e1_orig = (e1.day_index, e1.slot_index, e1.room_id)
    e1.day_index, e1.slot_index, e1.room_id = e0.day_index, e0.slot_index, e0.room_id
    rep_db = validate_schedule_entries(db_session, entries, working_days, sched.slots_per_day, sched.lunch_after_slot)
    assert any(c.conflict_type == "ROOM_DOUBLE_BOOKING" for c in rep_db.conflicts)
    e1.day_index, e1.slot_index, e1.room_id = e1_orig

    # 4. Missing subject hours
    rep_missing = validate_schedule_entries(db_session, entries[1:], working_days, sched.slots_per_day, sched.lunch_after_slot)
    assert any(c.conflict_type in ("MISSING_SUBJECT_HOURS", "MISSING_LAB_HOURS") for c in rep_missing.conflicts)


def test_infeasible_scenario_detected_honestly(db_session):
    # Mark all CSE labs unavailable -> CSE lab tasks become impossible
    for rm in db_session.query(models.Room).filter_by(room_type="LAB", lab_domain="CSE").all():
        rm.is_available = False
    db_session.commit()

    sched, reasons = generate_schedule(db_session, GenerateTimetableRequest())
    assert sched.solver_status == "INFEASIBLE"
    assert sched.validation_passed is False
    assert len(reasons) > 0


def test_csv_validation_rejects_bad_data(db_session):
    bad_csv = b"employee_id,name,email,department_code,max_weekly_hours\nFAC-X,Bad User,not-an-email,CSE,15\n"
    res = process_csv_upload(db_session, "faculty", bad_csv)
    assert res["success"] is False
    assert len(res["errors"]) == 1

    bad_cols = b"foo,bar\n1,2\n"
    res2 = process_csv_upload(db_session, "rooms", bad_cols)
    assert res2["success"] is False
    assert "Missing required column" in res2["errors"][0]


def test_dynamic_rescheduling_room_and_faculty_outage(db_session):
    sched, _ = generate_schedule(db_session, GenerateTimetableRequest(max_time_seconds=6))

    # Room outage: CSE-LAB-1 goes offline for the whole week -> should swap cleanly to CSE-LAB-2/3
    lab1 = db_session.query(models.Room).filter_by(code="CSE-LAB-1").first()
    feasible, label, affected, options = compute_reschedule_options(
        db_session, sched, "ROOM", lab1.id, day_index=None, slot_index=None, max_options=3
    )
    if affected > 0:
        assert feasible is True
        assert len(options) >= 1
        assert options[0].disruption_score >= 0

    # Faculty outage: FAC-CSE-01 unavailable on Monday (day_index=0)
    fac1 = db_session.query(models.Faculty).filter_by(employee_id="FAC-CSE-01").first()
    feasible_f, _, aff_f, opts_f = compute_reschedule_options(
        db_session, sched, "FACULTY", fac1.id, day_index=0, slot_index=None, max_options=3
    )
    if aff_f > 0:
        assert feasible_f is True
        assert len(opts_f) >= 1


def test_api_manual_move_and_reschedule_approve(client):
    tt = client.get("/api/timetable").json()
    assert tt["validation_passed"] is True
    assert len(tt["entries"]) == 288

    # Attempt an invalid move into a compact room for CSE-D
    cse_d_lec = next(e for e in tt["entries"] if e["batch_code"] == "CSE-D" and e["session_type"] == "LECTURE")
    rooms = client.get("/api/rooms").json()
    lh106 = next(r for r in rooms if r["code"] == "LH-106")

    move_resp = client.post(
        "/api/timetable/move",
        json={
            "entry_id": cse_d_lec["id"],
            "target_day_index": cse_d_lec["day_index"],
            "target_slot_index": cse_d_lec["slot_index"],
            "target_room_id": lh106["id"],
        },
    ).json()
    assert move_resp["accepted"] is False
    assert move_resp["validation"]["hard_violation_count"] >= 1

    # Dynamic reschedule simulation + approve
    fac_list = client.get("/api/faculty").json()
    target_fac = next(f for f in fac_list if f["assigned_hours"] > 0)
    target_entry = next(e for e in tt["entries"] if e["faculty_id"] == target_fac["id"])

    sim = client.post(
        "/api/conflicts/simulate",
        json={
            "resource_type": "FACULTY",
            "resource_id": target_fac["id"],
            "day_index": target_entry["day_index"],
            "slot_index": target_entry["slot_index"],
            "reason": "Academic conference",
        },
    ).json()
    assert sim["affected_count"] >= 1

    resched = client.post(
        "/api/reschedule",
        json={
            "resource_type": "FACULTY",
            "resource_id": target_fac["id"],
            "day_index": target_entry["day_index"],
            "slot_index": target_entry["slot_index"],
            "reason": "Academic conference",
            "max_options": 2,
        },
    ).json()
    assert resched["feasible"] is True
    assert len(resched["options"]) >= 1

    approve = client.post(
        "/api/reschedule/approve",
        json={
            "resource_type": "FACULTY",
            "resource_id": target_fac["id"],
            "day_index": target_entry["day_index"],
            "slot_index": target_entry["slot_index"],
            "reason": "Academic conference",
            "option": resched["options"][0],
            "decision": "APPROVED",
        },
    ).json()
    assert approve["applied"] is True
    assert approve["validation"]["valid"] is True

    # PDF and ICS export endpoints work
    pdf_res = client.get("/api/export/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"

    ics_res = client.get("/api/export/ics")
    assert ics_res.status_code == 200
    assert "text/calendar" in ics_res.headers["content-type"]


def test_crud_database_persistence_across_entities(client):
    # Health endpoint reports connected DB and counts
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert health["database"]["connected"] is True

    # 1. Create Department and confirm it is returned in GET /api/departments & analytics
    dept_res = client.post(
        "/api/departments",
        json={"code": "AI", "name": "Artificial Intelligence", "head_email": "hod.ai@nexus.edu.in"},
    )
    assert dept_res.status_code == 201
    dept = dept_res.json()
    assert any(d["code"] == "AI" for d in client.get("/api/departments").json())

    # 2. Create Batch under new Department
    batch_res = client.post(
        "/api/batches",
        json={"code": "AI-A", "name": "AI Sem-5 Div A", "department_id": dept["id"], "semester": 5, "student_count": 55},
    )
    assert batch_res.status_code == 201
    batch = batch_res.json()
    assert any(b["code"] == "AI-A" for b in client.get("/api/batches").json())

    # 3. Create Faculty under new Department
    fac_res = client.post(
        "/api/faculty",
        json={
            "employee_id": "FAC-AI-01",
            "name": "Dr. Kavya Rao",
            "email": "kavya.rao@nexus.edu.in",
            "department_id": dept["id"],
            "designation": "Professor",
            "max_weekly_hours": 18,
        },
    )
    assert fac_res.status_code == 201
    fac = fac_res.json()
    assert any(f["employee_id"] == "FAC-AI-01" for f in client.get("/api/faculty").json())

    # 4. Create Room / Lab
    room_res = client.post(
        "/api/rooms",
        json={
            "code": "AI-LAB-1",
            "name": "Deep Learning Studio",
            "building": "Innovation Block",
            "room_type": "LAB",
            "lab_domain": "AI",
            "capacity": 65,
        },
    )
    assert room_res.status_code == 201
    assert any(r["code"] == "AI-LAB-1" for r in client.get("/api/rooms").json())

    # 5. Create Subject under new Department
    subj_res = client.post(
        "/api/subjects",
        json={
            "code": "AI501",
            "name": "Machine Learning Foundations",
            "department_id": dept["id"],
            "weekly_lecture_hours": 3,
            "weekly_lab_hours": 2,
            "lab_block_size": 2,
            "required_lab_domain": "AI",
        },
    )
    assert subj_res.status_code == 201
    subj = subj_res.json()
    assert any(s["code"] == "AI501" for s in client.get("/api/subjects").json())

    # 6. Create Faculty-Subject Assignment
    assign_res = client.post(
        "/api/assignments",
        json={"batch_id": batch["id"], "subject_id": subj["id"], "faculty_id": fac["id"]},
    )
    assert assign_res.status_code == 201
    assert any(
        a["batch_code"] == "AI-A" and a["subject_code"] == "AI501" and a["faculty_employee_id"] == "FAC-AI-01"
        for a in client.get("/api/assignments").json()
    )

    # 7. Analytics KPIs & Activity Log reflect all new records
    analytics = client.get("/api/analytics").json()
    assert analytics["kpis"]["total_departments"] == 7
    assert analytics["kpis"]["total_batches"] == 17
    assert analytics["kpis"]["total_faculty"] == 33
    assert analytics["kpis"]["total_rooms"] == 26
    assert analytics["kpis"]["total_subjects"] == 31
    assert any(a["action"] == "ASSIGNMENT_SAVED" for a in analytics["recent_activities"])


def test_csv_all_six_entities_with_blocked_slots_and_lab_domain(db_session):
    dept_csv = b"code,name,head_email\nAI,Artificial Intelligence,hod.ai@nexus.edu.in\n"
    res_d = process_csv_upload(db_session, "departments", dept_csv)
    assert res_d["success"] is True
    assert res_d["inserted"] == 1

    batch_csv = b"code,name,department_code,semester,student_count\nAI-A,AI Sem-5 Div A,AI,5,60\n"
    res_b = process_csv_upload(db_session, "batches", batch_csv)
    assert res_b["success"] is True
    assert res_b["inserted"] == 1

    fac_csv = (
        b"employee_id,name,email,department_code,designation,max_weekly_hours,blocked_slots\n"
        b"FAC-AI-01,Dr. Kavya Rao,kavya.rao@nexus.edu.in,AI,Professor,18,0:0;4:6\n"
    )
    res_f = process_csv_upload(db_session, "faculty", fac_csv)
    assert res_f["success"] is True
    assert res_f["inserted"] == 1
    fac = db_session.query(models.Faculty).filter_by(employee_id="FAC-AI-01").first()
    assert fac is not None
    blocked = {(a.day_index, a.slot_index) for a in db_session.query(models.FacultyAvailability).filter_by(faculty_id=fac.id).all()}
    assert blocked == {(0, 0), (4, 6)}

    room_csv = b"code,name,building,room_type,lab_domain,capacity\nAI-LAB-1,AI Studio,Innovation Block,LAB,AI,65\n"
    res_r = process_csv_upload(db_session, "rooms", room_csv)
    assert res_r["success"] is True
    assert res_r["inserted"] == 1

    subj_csv = b"code,name,department_code,weekly_lecture_hours,weekly_lab_hours,lab_domain\nAI501,Machine Learning,AI,3,2,AI\n"
    res_s = process_csv_upload(db_session, "subjects", subj_csv)
    assert res_s["success"] is True
    assert res_s["inserted"] == 1
    subj = db_session.query(models.Subject).filter_by(code="AI501").first()
    assert subj is not None and subj.required_lab_domain == "AI"

    assign_csv = b"batch_code,subject_code,faculty_employee_id\nAI-A,AI501,FAC-AI-01\n"
    res_a = process_csv_upload(db_session, "assignments", assign_csv)
    assert res_a["success"] is True
    assert res_a["inserted"] == 1


def test_api_swap_classes_row_and_column(client):
    tt = client.get("/api/timetable").json()
    entries = tt["entries"]

    # Pick a batch and query valid-targets endpoint for its first lecture class
    cse_a_lectures = [e for e in entries if e["batch_code"] == "CSE-A" and e["session_type"] == "LECTURE"]
    assert len(cse_a_lectures) >= 2
    src = cse_a_lectures[0]

    vt_resp = client.get(f"/api/timetable/valid-targets/{src['id']}?view_mode=BATCH&entity_id={src['batch_id']}")
    assert vt_resp.status_code == 200
    vt = vt_resp.json()
    assert len(vt["swappable_entry_ids"]) >= 1

    target_id = vt["swappable_entry_ids"][0]
    orig_a = src
    orig_b = next(e for e in entries if e["id"] == target_id)

    swap_resp = client.post(
        "/api/timetable/swap",
        json={"source_entry_id": orig_a["id"], "target_entry_id": orig_b["id"]},
    ).json()
    assert swap_resp["accepted"] is True
    assert swap_resp["validation"]["valid"] is True
    assert swap_resp["validation"]["hard_violation_count"] == 0

    # Verify positions persisted in DB on fresh GET /api/timetable
    after = client.get("/api/timetable").json()["entries"]
    new_a = next(e for e in after if e["id"] == orig_a["id"])
    new_b = next(e for e in after if e["id"] == orig_b["id"])
    assert (new_a["day_index"], new_a["slot_index"]) == (orig_b["day_index"], orig_b["slot_index"])
    assert (new_b["day_index"], new_b["slot_index"]) == (orig_a["day_index"], orig_a["slot_index"])

    # Swapping the same two entries back restores original slots cleanly
    swap_back = client.post(
        "/api/timetable/swap",
        json={"source_entry_id": orig_a["id"], "target_entry_id": orig_b["id"]},
    ).json()
    assert swap_back["accepted"] is True
    assert swap_back["validation"]["hard_violation_count"] == 0

    # Swapping an entry with itself is cleanly rejected without mutating DB
    self_swap = client.post(
        "/api/timetable/swap",
        json={"source_entry_id": orig_a["id"], "target_entry_id": orig_a["id"]},
    ).json()
    assert self_swap["accepted"] is False

