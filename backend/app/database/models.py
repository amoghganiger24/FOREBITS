from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database.connection import Base


def utcnow():
    return datetime.now(timezone.utc)


class Department(Base):
    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(16), unique=True, nullable=False, index=True)
    name = Column(String(120), nullable=False)
    head_email = Column(String(150), nullable=True)

    batches = relationship("Batch", back_populates="department", cascade="all, delete-orphan")
    faculty = relationship("Faculty", back_populates="department", cascade="all, delete-orphan")
    subjects = relationship("Subject", back_populates="department", cascade="all, delete-orphan")


class Batch(Base):
    __tablename__ = "batches"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)  # e.g., CSE-A
    name = Column(String(120), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="CASCADE"), nullable=False)
    semester = Column(Integer, nullable=False, default=5)
    student_count = Column(Integer, nullable=False, default=60)

    __table_args__ = (
        CheckConstraint("student_count > 0", name="ck_batch_student_count_positive"),
    )

    department = relationship("Department", back_populates="batches")
    subject_requirements = relationship("SubjectRequirement", back_populates="batch", cascade="all, delete-orphan")
    assignments = relationship("FacultySubjectAssignment", back_populates="batch", cascade="all, delete-orphan")


class Faculty(Base):
    __tablename__ = "faculty"

    id = Column(Integer, primary_key=True, index=True)
    employee_id = Column(String(32), unique=True, nullable=False, index=True)  # e.g., FAC-CSE-01
    name = Column(String(120), nullable=False)
    email = Column(String(150), unique=True, nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="CASCADE"), nullable=False)
    designation = Column(String(80), nullable=False, default="Assistant Professor")
    max_weekly_hours = Column(Integer, nullable=False, default=18)
    is_available = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("max_weekly_hours > 0", name="ck_faculty_max_hours_positive"),
    )

    department = relationship("Department", back_populates="faculty")
    availabilities = relationship("FacultyAvailability", back_populates="faculty", cascade="all, delete-orphan")
    assignments = relationship("FacultySubjectAssignment", back_populates="faculty", cascade="all, delete-orphan")


class FacultyAvailability(Base):
    __tablename__ = "faculty_availability"

    id = Column(Integer, primary_key=True, index=True)
    faculty_id = Column(Integer, ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False)
    day_index = Column(Integer, nullable=False)  # 0=Mon .. 5=Sat
    slot_index = Column(Integer, nullable=False)  # 0..6
    is_available = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        UniqueConstraint("faculty_id", "day_index", "slot_index", name="uq_faculty_day_slot"),
    )

    faculty = relationship("Faculty", back_populates="availabilities")


class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)  # e.g., LH-101, CSE-LAB-1
    name = Column(String(120), nullable=False)
    building = Column(String(80), nullable=False, default="Academic Block A")
    room_type = Column(String(32), nullable=False, default="CLASSROOM")  # CLASSROOM | LAB
    lab_domain = Column(String(32), nullable=True)  # e.g., CSE, ECE, EEE, MECH, CIVIL, CHEM, GENERAL
    capacity = Column(Integer, nullable=False, default=65)
    is_available = Column(Boolean, nullable=False, default=True)

    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_room_capacity_positive"),
    )


class Subject(Base):
    __tablename__ = "subjects"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(32), unique=True, nullable=False, index=True)
    name = Column(String(150), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id", ondelete="CASCADE"), nullable=False)
    weekly_lecture_hours = Column(Integer, nullable=False, default=3)
    weekly_lab_hours = Column(Integer, nullable=False, default=0)  # Must be multiple of lab_block_size
    lab_block_size = Column(Integer, nullable=False, default=2)
    required_lab_domain = Column(String(32), nullable=True)

    __table_args__ = (
        CheckConstraint("weekly_lecture_hours >= 0", name="ck_subject_lec_nonneg"),
        CheckConstraint("weekly_lab_hours >= 0", name="ck_subject_lab_nonneg"),
    )

    department = relationship("Department", back_populates="subjects")
    requirements = relationship("SubjectRequirement", back_populates="subject", cascade="all, delete-orphan")
    assignments = relationship("FacultySubjectAssignment", back_populates="subject", cascade="all, delete-orphan")


class SubjectRequirement(Base):
    __tablename__ = "subject_requirements"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("batches.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    weekly_lecture_hours = Column(Integer, nullable=False)
    weekly_lab_hours = Column(Integer, nullable=False, default=0)

    __table_args__ = (
        UniqueConstraint("batch_id", "subject_id", name="uq_req_batch_subject"),
    )

    batch = relationship("Batch", back_populates="subject_requirements")
    subject = relationship("Subject", back_populates="requirements")


class FacultySubjectAssignment(Base):
    __tablename__ = "faculty_subject_assignments"

    id = Column(Integer, primary_key=True, index=True)
    batch_id = Column(Integer, ForeignKey("batches.id", ondelete="CASCADE"), nullable=False)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    faculty_id = Column(Integer, ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False)

    __table_args__ = (
        UniqueConstraint("batch_id", "subject_id", name="uq_assign_batch_subject"),
    )

    batch = relationship("Batch", back_populates="assignments")
    subject = relationship("Subject", back_populates="assignments")
    faculty = relationship("Faculty", back_populates="assignments")


class Schedule(Base):
    __tablename__ = "schedules"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False, default="Master Academic Timetable")
    solver_status = Column(String(32), nullable=False, default="UNKNOWN")  # OPTIMAL | FEASIBLE | INFEASIBLE | UNKNOWN
    solve_time_ms = Column(Float, nullable=False, default=0.0)
    objective_score = Column(Float, nullable=False, default=0.0)
    quality_score = Column(Float, nullable=False, default=100.0)
    working_days_json = Column(Text, nullable=False, default='["Mon","Tue","Wed","Thu","Fri"]')
    slots_per_day = Column(Integer, nullable=False, default=7)
    lunch_after_slot = Column(Integer, nullable=False, default=3)  # Lunch between slot 3 and 4
    weights_json = Column(Text, nullable=False, default="{}")
    validation_passed = Column(Boolean, nullable=False, default=False)
    validation_summary = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    entries = relationship("ScheduleEntry", back_populates="schedule", cascade="all, delete-orphan")
    versions = relationship("TimetableVersion", back_populates="schedule", cascade="all, delete-orphan")


class ScheduleEntry(Base):
    __tablename__ = "schedule_entries"

    id = Column(Integer, primary_key=True, index=True)
    schedule_id = Column(Integer, ForeignKey("schedules.id", ondelete="CASCADE"), nullable=False, index=True)
    batch_id = Column(Integer, ForeignKey("batches.id", ondelete="CASCADE"), nullable=False, index=True)
    subject_id = Column(Integer, ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False)
    faculty_id = Column(Integer, ForeignKey("faculty.id", ondelete="CASCADE"), nullable=False, index=True)
    room_id = Column(Integer, ForeignKey("rooms.id", ondelete="CASCADE"), nullable=False, index=True)
    day_index = Column(Integer, nullable=False, index=True)
    slot_index = Column(Integer, nullable=False, index=True)
    session_type = Column(String(16), nullable=False, default="LECTURE")  # LECTURE | LAB
    lab_group_id = Column(String(64), nullable=True)  # Groups consecutive lab slots together
    is_locked = Column(Boolean, nullable=False, default=False)

    schedule = relationship("Schedule", back_populates="entries")
    batch = relationship("Batch")
    subject = relationship("Subject")
    faculty = relationship("Faculty")
    room = relationship("Room")


class UnavailableResource(Base):
    __tablename__ = "unavailable_resources"

    id = Column(Integer, primary_key=True, index=True)
    resource_type = Column(String(16), nullable=False)  # FACULTY | ROOM
    resource_id = Column(Integer, nullable=False, index=True)
    day_index = Column(Integer, nullable=True)  # None = all days
    slot_index = Column(Integer, nullable=True)  # None = all slots on that day
    reason = Column(String(255), nullable=False, default="Ad-hoc unavailability")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class ReschedulingHistory(Base):
    __tablename__ = "rescheduling_history"

    id = Column(Integer, primary_key=True, index=True)
    schedule_id = Column(Integer, ForeignKey("schedules.id", ondelete="CASCADE"), nullable=False)
    trigger_type = Column(String(32), nullable=False)  # FACULTY_OUTAGE | ROOM_OUTAGE
    trigger_resource_id = Column(Integer, nullable=False)
    trigger_label = Column(String(120), nullable=False)
    disruption_score = Column(Float, nullable=False, default=0.0)
    ripple_count = Column(Integer, nullable=False, default=0)
    summary = Column(Text, nullable=False)
    changes_json = Column(Text, nullable=False, default="[]")
    status = Column(String(24), nullable=False, default="APPROVED")  # APPROVED | REJECTED
    created_at = Column(DateTime(timezone=True), default=utcnow)


class TimetableVersion(Base):
    __tablename__ = "timetable_versions"

    id = Column(Integer, primary_key=True, index=True)
    schedule_id = Column(Integer, ForeignKey("schedules.id", ondelete="CASCADE"), nullable=False)
    version_number = Column(Integer, nullable=False)
    label = Column(String(120), nullable=False)
    snapshot_json = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    schedule = relationship("Schedule", back_populates="versions")


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, index=True)
    action = Column(String(64), nullable=False)
    category = Column(String(32), nullable=False, default="SYSTEM")  # SOLVER | RESCHEDULE | DATA | VALIDATION
    message = Column(String(300), nullable=False)
    severity = Column(String(16), nullable=False, default="INFO")  # INFO | SUCCESS | WARNING | ERROR
    created_at = Column(DateTime(timezone=True), default=utcnow)

