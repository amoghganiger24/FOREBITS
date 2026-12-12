import io
import re
from typing import Dict, List, Tuple
import pandas as pd
from sqlalchemy.orm import Session
from app.database import models

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

REQUIRED_COLUMNS: Dict[str, List[str]] = {
    "departments": ["code", "name"],
    "batches": ["code", "name", "department_code", "semester", "student_count"],
    "faculty": ["employee_id", "name", "email", "department_code", "max_weekly_hours"],
    "rooms": ["code", "name", "room_type", "capacity"],
    "subjects": ["code", "name", "department_code", "weekly_lecture_hours", "weekly_lab_hours"],
    "assignments": ["batch_code", "subject_code", "faculty_employee_id"],
}


def process_csv_upload(db: Session, entity_type: str, file_bytes: bytes) -> dict:
    entity_type = entity_type.lower().strip()
    if entity_type not in REQUIRED_COLUMNS:
        return {
            "success": False,
            "errors": [f"Unsupported entity_type '{entity_type}'. Expected one of: {', '.join(REQUIRED_COLUMNS.keys())}."],
            "inserted": 0,
            "updated": 0,
        }

    if not file_bytes or not file_bytes.strip():
        return {"success": False, "errors": ["Uploaded CSV file is empty."], "inserted": 0, "updated": 0}

    try:
        df = pd.read_csv(io.BytesIO(file_bytes), dtype=str).fillna("")
    except Exception as exc:
        return {"success": False, "errors": [f"Invalid CSV format: {exc}"], "inserted": 0, "updated": 0}

    df.columns = [c.strip().lower() for c in df.columns]
    missing_cols = [c for c in REQUIRED_COLUMNS[entity_type] if c not in df.columns]
    if missing_cols:
        return {
            "success": False,
            "errors": [f"Missing required column(s): {', '.join(missing_cols)}"],
            "inserted": 0,
            "updated": 0,
        }

    if len(df) == 0:
        return {"success": False, "errors": ["CSV contains headers but zero data rows."], "inserted": 0, "updated": 0}

    errors: List[str] = []
    inserted = 0
    updated = 0
    seen_keys = set()

    dept_by_code = {d.code.upper(): d for d in db.query(models.Department).all()}
    batch_by_code = {b.code.upper(): b for b in db.query(models.Batch).all()}
    subj_by_code = {s.code.upper(): s for s in db.query(models.Subject).all()}
    fac_by_emp = {f.employee_id.upper(): f for f in db.query(models.Faculty).all()}
    room_by_code = {r.code.upper(): r for r in db.query(models.Room).all()}

    for idx, row in df.iterrows():
        row_num = idx + 2  # 1-indexed + header
        if entity_type == "departments":
            code = row["code"].strip().upper()
            name = row["name"].strip()
            head_email = row.get("head_email", "").strip() or None
            if not code or not name:
                errors.append(f"Row {row_num}: 'code' and 'name' are required.")
                continue
            if code in seen_keys:
                errors.append(f"Row {row_num}: Duplicate department code '{code}' in CSV.")
                continue
            seen_keys.add(code)
            existing = dept_by_code.get(code)
            if existing:
                existing.name = name
                existing.head_email = head_email
                updated += 1
            else:
                obj = models.Department(code=code, name=name, head_email=head_email)
                db.add(obj)
                db.flush()
                dept_by_code[code] = obj
                inserted += 1

        elif entity_type == "batches":
            code = row["code"].strip().upper()
            name = row["name"].strip()
            dept_code = row["department_code"].strip().upper()
            if not code or not name:
                errors.append(f"Row {row_num}: 'code' and 'name' are required.")
                continue
            if code in seen_keys:
                errors.append(f"Row {row_num}: Duplicate batch code '{code}' in CSV.")
                continue
            seen_keys.add(code)
            dept = dept_by_code.get(dept_code)
            if not dept:
                errors.append(f"Row {row_num}: Unknown department_code '{dept_code}'.")
                continue
            try:
                semester = int(row["semester"].strip())
                student_count = int(row["student_count"].strip())
                if semester < 1 or semester > 8 or student_count <= 0:
                    raise ValueError()
            except ValueError:
                errors.append(f"Row {row_num}: Invalid semester (1-8) or student_count (>0).")
                continue
            existing = batch_by_code.get(code)
            if existing:
                existing.name = name
                existing.department_id = dept.id
                existing.semester = semester
                existing.student_count = student_count
                updated += 1
            else:
                obj = models.Batch(
                    code=code, name=name, department_id=dept.id, semester=semester, student_count=student_count
                )
                db.add(obj)
                db.flush()
                batch_by_code[code] = obj
                inserted += 1

        elif entity_type == "faculty":
            emp_id = row["employee_id"].strip().upper()
            name = row["name"].strip()
            email = row["email"].strip().lower()
            dept_code = row["department_code"].strip().upper()
            designation = row.get("designation", "").strip() or "Assistant Professor"
            if not emp_id or not name or not EMAIL_RE.match(email):
                errors.append(f"Row {row_num}: Valid employee_id, name, and email are required.")
                continue
            if emp_id in seen_keys:
                errors.append(f"Row {row_num}: Duplicate employee_id '{emp_id}' in CSV.")
                continue
            seen_keys.add(emp_id)
            dept = dept_by_code.get(dept_code)
            if not dept:
                errors.append(f"Row {row_num}: Unknown department_code '{dept_code}'.")
                continue
            try:
                max_h = int(row["max_weekly_hours"].strip())
                if max_h <= 0 or max_h > 40:
                    raise ValueError()
            except ValueError:
                errors.append(f"Row {row_num}: max_weekly_hours must be an integer between 1 and 40.")
                continue
            existing = fac_by_emp.get(emp_id)
            if existing:
                existing.name = name
                existing.email = email
                existing.department_id = dept.id
                existing.designation = designation
                existing.max_weekly_hours = max_h
                updated += 1
            else:
                obj = models.Faculty(
                    employee_id=emp_id,
                    name=name,
                    email=email,
                    department_id=dept.id,
                    designation=designation,
                    max_weekly_hours=max_h,
                )
                db.add(obj)
                db.flush()
                fac_by_emp[emp_id] = obj
                inserted += 1

        elif entity_type == "rooms":
            code = row["code"].strip().upper()
            name = row["name"].strip()
            rtype = row["room_type"].strip().upper()
            building = row.get("building", "").strip() or "Academic Block"
            lab_domain = row.get("lab_domain", "").strip().upper() or None
            if not code or not name or rtype not in ("CLASSROOM", "LAB"):
                errors.append(f"Row {row_num}: Valid code, name, and room_type (CLASSROOM/LAB) required.")
                continue
            if code in seen_keys:
                errors.append(f"Row {row_num}: Duplicate room code '{code}' in CSV.")
                continue
            seen_keys.add(code)
            try:
                cap = int(row["capacity"].strip())
                if cap <= 0:
                    raise ValueError()
            except ValueError:
                errors.append(f"Row {row_num}: Room capacity must be a positive integer.")
                continue
            existing = room_by_code.get(code)
            if existing:
                existing.name = name
                existing.room_type = rtype
                existing.building = building
                existing.lab_domain = lab_domain
                existing.capacity = cap
                updated += 1
            else:
                obj = models.Room(
                    code=code,
                    name=name,
                    building=building,
                    room_type=rtype,
                    lab_domain=lab_domain,
                    capacity=cap,
                )
                db.add(obj)
                db.flush()
                room_by_code[code] = obj
                inserted += 1

        elif entity_type == "subjects":
            code = row["code"].strip().upper()
            name = row["name"].strip()
            dept_code = row["department_code"].strip().upper()
            lab_domain = row.get("required_lab_domain", "").strip().upper() or None
            if not code or not name:
                errors.append(f"Row {row_num}: Subject code and name are required.")
                continue
            if code in seen_keys:
                errors.append(f"Row {row_num}: Duplicate subject code '{code}' in CSV.")
                continue
            seen_keys.add(code)
            dept = dept_by_code.get(dept_code)
            if not dept:
                errors.append(f"Row {row_num}: Unknown department_code '{dept_code}'.")
                continue
            try:
                lec_h = int(row["weekly_lecture_hours"].strip())
                lab_h = int(row["weekly_lab_hours"].strip())
                if lec_h < 0 or lab_h < 0 or (lec_h == 0 and lab_h == 0) or (lab_h % 2 != 0):
                    raise ValueError()
            except ValueError:
                errors.append(
                    f"Row {row_num}: Lecture/lab hours must be non-negative integers (lab hours must be a multiple of 2)."
                )
                continue
            existing = subj_by_code.get(code)
            if existing:
                existing.name = name
                existing.department_id = dept.id
                existing.weekly_lecture_hours = lec_h
                existing.weekly_lab_hours = lab_h
                existing.required_lab_domain = lab_domain
                updated += 1
            else:
                obj = models.Subject(
                    code=code,
                    name=name,
                    department_id=dept.id,
                    weekly_lecture_hours=lec_h,
                    weekly_lab_hours=lab_h,
                    lab_block_size=2,
                    required_lab_domain=lab_domain,
                )
                db.add(obj)
                db.flush()
                subj_by_code[code] = obj
                inserted += 1

        elif entity_type == "assignments":
            b_code = row["batch_code"].strip().upper()
            s_code = row["subject_code"].strip().upper()
            f_emp = row["faculty_employee_id"].strip().upper()
            batch = batch_by_code.get(b_code)
            subj = subj_by_code.get(s_code)
            fac = fac_by_emp.get(f_emp)
            if not batch or not subj or not fac:
                errors.append(f"Row {row_num}: Unknown batch_code='{b_code}', subject_code='{s_code}', or faculty='{f_emp}'.")
                continue
            key = (batch.id, subj.id)
            if key in seen_keys:
                errors.append(f"Row {row_num}: Duplicate assignment for {b_code} + {s_code}.")
                continue
            seen_keys.add(key)

            existing_assign = (
                db.query(models.FacultySubjectAssignment)
                .filter_by(batch_id=batch.id, subject_id=subj.id)
                .first()
            )
            if existing_assign:
                existing_assign.faculty_id = fac.id
                updated += 1
            else:
                db.add(models.FacultySubjectAssignment(batch_id=batch.id, subject_id=subj.id, faculty_id=fac.id))
                inserted += 1

            existing_req = (
                db.query(models.SubjectRequirement)
                .filter_by(batch_id=batch.id, subject_id=subj.id)
                .first()
            )
            if not existing_req:
                db.add(
                    models.SubjectRequirement(
                        batch_id=batch.id,
                        subject_id=subj.id,
                        weekly_lecture_hours=subj.weekly_lecture_hours,
                        weekly_lab_hours=subj.weekly_lab_hours,
                    )
                )

    if errors:
        db.rollback()
        return {
            "success": False,
            "errors": errors,
            "inserted": 0,
            "updated": 0,
        }

    db.add(
        models.ActivityLog(
            action="CSV_IMPORTED",
            category="DATA",
            message=f"Imported {entity_type} CSV: {inserted} inserted, {updated} updated.",
            severity="SUCCESS",
        )
    )
    db.commit()
    return {"success": True, "errors": [], "inserted": inserted, "updated": updated}

