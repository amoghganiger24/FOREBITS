import ast
import io
import re
from typing import Dict, List, Optional, Tuple
import pandas as pd
from sqlalchemy.orm import Session
from app.database import models

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

DAY_NAME_MAP = {
    "mon": 0,
    "monday": 0,
    "tue": 1,
    "tues": 1,
    "tuesday": 1,
    "wed": 2,
    "wednesday": 2,
    "thu": 3,
    "thur": 3,
    "thurs": 3,
    "thursday": 3,
    "fri": 4,
    "friday": 4,
    "sat": 5,
    "saturday": 5,
    "sun": 6,
    "sunday": 6,
}

REQUIRED_COLUMNS: Dict[str, List[str]] = {
    "departments": ["code", "name"],
    "batches": ["code", "name", "department_code", "semester", "student_count"],
    "faculty": ["employee_id", "name", "email", "department_code", "max_weekly_hours"],
    "rooms": ["code", "name", "room_type", "capacity"],
    "subjects": ["code", "name", "department_code", "weekly_lecture_hours", "weekly_lab_hours"],
    "assignments": ["batch_code", "subject_code", "faculty_employee_id"],
}


def _parse_blocked_slots(raw: str) -> Tuple[List[Tuple[int, int]], Optional[str]]:
    """
    Parse faculty blocked_slots from CSV. Supports:
      - empty / "[]" / "none"
      - Python/JSON list of pairs: "[(0, 0), (4, 6)]" or "[[0,0],[4,6]]"
      - Delimited pairs: "0:0;4:6", "0-0;4-6", "0:0|4:6", "Mon:0;Fri:6"
    """
    text = (raw or "").strip()
    if not text or text.lower() in ("none", "null", "[]", "na", "n/a", "-"):
        return [], None

    pairs: List[Tuple[int, int]] = []
    if text.startswith("[") or text.startswith("("):
        try:
            parsed = ast.literal_eval(text)
            if isinstance(parsed, tuple) and len(parsed) == 2 and all(isinstance(x, int) for x in parsed):
                parsed = [parsed]
            if not isinstance(parsed, (list, tuple)):
                return [], f"Invalid blocked_slots format '{text}'."
            for item in parsed:
                if not isinstance(item, (list, tuple)) or len(item) != 2:
                    return [], f"Invalid blocked_slots entry '{item}'."
                d_val, s_val = int(item[0]), int(item[1])
                if not (0 <= d_val <= 6) or not (0 <= s_val <= 10):
                    return [], f"blocked_slots ({d_val}, {s_val}) out of range (day 0-6, slot 0-10)."
                pairs.append((d_val, s_val))
            return sorted(set(pairs)), None
        except Exception:
            return [], f"Invalid blocked_slots format '{text}'. Use e.g. '0:0;4:6' or '[(0,0),(4,6)]'."

    tokens = [t.strip() for t in re.split(r"[;|,]+", text) if t.strip()]
    for tok in tokens:
        parts = [p.strip() for p in re.split(r"[:\-/]", tok) if p.strip()]
        if len(parts) != 2:
            return [], f"Invalid blocked_slots token '{tok}'. Use e.g. '0:0;4:6' or 'Mon:0;Fri:6'."
        raw_d, raw_s = parts
        if raw_d.lower() in DAY_NAME_MAP:
            d_val = DAY_NAME_MAP[raw_d.lower()]
        else:
            try:
                d_val = int(raw_d)
            except ValueError:
                return [], f"Invalid day '{raw_d}' in blocked_slots."
        try:
            s_val = int(raw_s)
        except ValueError:
            return [], f"Invalid slot '{raw_s}' in blocked_slots."
        if not (0 <= d_val <= 6) or not (0 <= s_val <= 10):
            return [], f"blocked_slots ({d_val}, {s_val}) out of range (day 0-6, slot 0-10)."
        pairs.append((d_val, s_val))

    return sorted(set(pairs)), None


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
        df = pd.read_csv(io.BytesIO(file_bytes), dtype=str, encoding="utf-8-sig").fillna("")
    except UnicodeDecodeError:
        try:
            df = pd.read_csv(io.BytesIO(file_bytes), dtype=str, encoding="latin-1").fillna("")
        except Exception as exc:
            return {"success": False, "errors": [f"Invalid CSV format: {exc}"], "inserted": 0, "updated": 0}
    except Exception as exc:
        return {"success": False, "errors": [f"Invalid CSV format: {exc}"], "inserted": 0, "updated": 0}

    df.columns = [c.strip().lower().lstrip("\ufeff") for c in df.columns]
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
    seen_emails = set()

    dept_by_code = {d.code.upper(): d for d in db.query(models.Department).all()}
    batch_by_code = {b.code.upper(): b for b in db.query(models.Batch).all()}
    subj_by_code = {s.code.upper(): s for s in db.query(models.Subject).all()}
    fac_by_emp = {f.employee_id.upper(): f for f in db.query(models.Faculty).all()}
    fac_by_email = {f.email.lower(): f for f in fac_by_emp.values()}
    room_by_code = {r.code.upper(): r for r in db.query(models.Room).all()}
    has_blocked_col = "blocked_slots" in df.columns

    for idx, row in df.iterrows():
        row_num = idx + 2  # 1-indexed + header
        if entity_type == "departments":
            code = row["code"].strip().upper()
            name = row["name"].strip()
            head_email = row.get("head_email", "").strip().lower() or None
            if not code or not name:
                errors.append(f"Row {row_num}: 'code' and 'name' are required.")
                continue
            if head_email and not EMAIL_RE.match(head_email):
                errors.append(f"Row {row_num}: Invalid head_email '{head_email}'.")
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
            blocked_pairs: List[Tuple[int, int]] = []
            if has_blocked_col:
                blocked_pairs, blocked_err = _parse_blocked_slots(row.get("blocked_slots", ""))
                if blocked_err:
                    errors.append(f"Row {row_num}: {blocked_err}")
                    continue

            if not emp_id or not name or not EMAIL_RE.match(email):
                errors.append(f"Row {row_num}: Valid employee_id, name, and email are required.")
                continue
            if emp_id in seen_keys:
                errors.append(f"Row {row_num}: Duplicate employee_id '{emp_id}' in CSV.")
                continue
            if email in seen_emails:
                errors.append(f"Row {row_num}: Duplicate email '{email}' in CSV.")
                continue
            seen_keys.add(emp_id)
            seen_emails.add(email)

            email_owner = fac_by_email.get(email)
            if email_owner and email_owner.employee_id.upper() != emp_id:
                errors.append(f"Row {row_num}: Email '{email}' already belongs to faculty '{email_owner.employee_id}'.")
                continue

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
                if existing.email.lower() != email:
                    fac_by_email.pop(existing.email.lower(), None)
                existing.name = name
                existing.email = email
                existing.department_id = dept.id
                existing.designation = designation
                existing.max_weekly_hours = max_h
                fac_by_email[email] = existing
                fac_obj = existing
                updated += 1
            else:
                fac_obj = models.Faculty(
                    employee_id=emp_id,
                    name=name,
                    email=email,
                    department_id=dept.id,
                    designation=designation,
                    max_weekly_hours=max_h,
                )
                db.add(fac_obj)
                db.flush()
                fac_by_emp[emp_id] = fac_obj
                fac_by_email[email] = fac_obj
                inserted += 1

            if has_blocked_col:
                db.query(models.FacultyAvailability).filter_by(faculty_id=fac_obj.id).delete()
                for d_idx, s_idx in blocked_pairs:
                    db.add(
                        models.FacultyAvailability(
                            faculty_id=fac_obj.id,
                            day_index=d_idx,
                            slot_index=s_idx,
                            is_available=False,
                        )
                    )

        elif entity_type == "rooms":
            code = row["code"].strip().upper()
            name = row["name"].strip()
            rtype = row["room_type"].strip().upper()
            building = row.get("building", "").strip() or "Academic Block"
            lab_domain = row.get("lab_domain", "").strip().upper() or None
            if rtype == "CLASSROOM":
                lab_domain = None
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
            lab_domain = (row.get("lab_domain", "") or row.get("required_lab_domain", "")).strip().upper() or None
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
            if lab_h == 0:
                lab_domain = None
            existing = subj_by_code.get(code)
            if existing:
                existing.name = name
                existing.department_id = dept.id
                existing.weekly_lecture_hours = lec_h
                existing.weekly_lab_hours = lab_h
                existing.required_lab_domain = lab_domain
                db.query(models.SubjectRequirement).filter_by(subject_id=existing.id).update(
                    {"weekly_lecture_hours": lec_h, "weekly_lab_hours": lab_h}
                )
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
            if existing_req:
                existing_req.weekly_lecture_hours = subj.weekly_lecture_hours
                existing_req.weekly_lab_hours = subj.weekly_lab_hours
            else:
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
