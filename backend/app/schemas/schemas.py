from datetime import datetime
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, EmailStr, Field


# --- Departments ---
class DepartmentBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=16)
    name: str = Field(..., min_length=1, max_length=120)
    head_email: Optional[str] = None


class DepartmentCreate(DepartmentBase):
    code: str = Field(..., min_length=2, max_length=16)
    name: str = Field(..., min_length=2, max_length=120)


class DepartmentOut(DepartmentBase):
    id: int
    model_config = {"from_attributes": True}


# --- Batches ---
class BatchBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=120)
    department_id: int
    semester: int = Field(default=5, ge=1, le=8)
    student_count: int = Field(default=60, ge=1, le=300)


class BatchCreate(BatchBase):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)


class BatchOut(BatchBase):
    id: int
    department_code: Optional[str] = None
    model_config = {"from_attributes": True}


# --- Faculty ---
class FacultyAvailabilitySlot(BaseModel):
    day_index: int = Field(..., ge=0, le=6)
    slot_index: int = Field(..., ge=0, le=10)
    is_available: bool


class FacultyBase(BaseModel):
    employee_id: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=120)
    email: EmailStr
    department_id: int
    designation: str = "Assistant Professor"
    max_weekly_hours: int = Field(default=18, ge=1, le=40)
    is_available: bool = True


class FacultyCreate(FacultyBase):
    employee_id: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)
    blocked_slots: List[FacultyAvailabilitySlot] = []


class FacultyOut(FacultyBase):
    id: int
    department_code: Optional[str] = None
    assigned_hours: int = 0
    availabilities: List[FacultyAvailabilitySlot] = []
    model_config = {"from_attributes": True}


class FacultyAvailabilityUpdate(BaseModel):
    is_available: Optional[bool] = None
    blocked_slots: Optional[List[FacultyAvailabilitySlot]] = None


# --- Rooms ---
class RoomBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=120)
    building: str = "Academic Block A"
    room_type: Literal["CLASSROOM", "LAB"] = "CLASSROOM"
    lab_domain: Optional[str] = None
    capacity: int = Field(default=65, ge=1, le=500)
    is_available: bool = True


class RoomCreate(RoomBase):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=120)


class RoomOut(RoomBase):
    id: int
    model_config = {"from_attributes": True}


class RoomStatusUpdate(BaseModel):
    is_available: bool


# --- Subjects ---
class SubjectBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=32)
    name: str = Field(..., min_length=1, max_length=150)
    department_id: int
    weekly_lecture_hours: int = Field(default=3, ge=0, le=15)
    weekly_lab_hours: int = Field(default=0, ge=0, le=12)
    lab_block_size: int = Field(default=2, ge=1, le=4)
    required_lab_domain: Optional[str] = None


class SubjectCreate(SubjectBase):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=150)


class SubjectOut(SubjectBase):
    id: int
    department_code: Optional[str] = None
    model_config = {"from_attributes": True}


# --- Assignments ---
class AssignmentCreate(BaseModel):
    batch_id: int
    subject_id: int
    faculty_id: int


class AssignmentOut(BaseModel):
    id: int
    batch_id: int
    batch_code: str
    subject_id: int
    subject_code: str
    subject_name: str
    faculty_id: int
    faculty_name: str
    faculty_employee_id: str
    weekly_lecture_hours: int
    weekly_lab_hours: int


# --- Solver & Timetable ---
class SoftConstraintWeights(BaseModel):
    student_idle_gap: int = Field(default=10, ge=0, le=100)
    faculty_idle_gap: int = Field(default=8, ge=0, le=100)
    consecutive_lecture_fatigue: int = Field(default=12, ge=0, le=100)
    undesirable_late_slot: int = Field(default=5, ge=0, le=100)
    room_capacity_waste: int = Field(default=3, ge=0, le=100)


class GenerateTimetableRequest(BaseModel):
    name: str = "Master Academic Timetable"
    working_days: List[str] = ["Mon", "Tue", "Wed", "Thu", "Fri"]
    slots_per_day: int = Field(default=7, ge=4, le=10)
    lunch_after_slot: int = Field(default=3, ge=1, le=6)
    max_time_seconds: int = Field(default=15, ge=2, le=60)
    weights: SoftConstraintWeights = SoftConstraintWeights()


class ScheduleEntryOut(BaseModel):
    id: int
    schedule_id: int
    batch_id: int
    batch_code: str
    department_code: str
    subject_id: int
    subject_code: str
    subject_name: str
    faculty_id: int
    faculty_employee_id: str
    faculty_name: str
    room_id: int
    room_code: str
    room_type: str
    room_capacity: int
    batch_size: int
    day_index: int
    day_name: str
    slot_index: int
    session_type: str
    lab_group_id: Optional[str] = None
    is_locked: bool


class ConflictDetail(BaseModel):
    conflict_type: str
    severity: Literal["HARD", "SOFT"]
    message: str
    day_index: Optional[int] = None
    slot_index: Optional[int] = None
    entry_ids: List[int] = []
    resource_label: Optional[str] = None


class ValidationReport(BaseModel):
    valid: bool
    hard_violation_count: int
    soft_warning_count: int
    conflicts: List[ConflictDetail] = []
    checked_entries: int = 0


class TimetableResponse(BaseModel):
    id: int
    name: str
    solver_status: str
    solve_time_ms: float
    objective_score: float
    quality_score: float
    working_days: List[str]
    slots_per_day: int
    lunch_after_slot: int
    weights: Dict[str, Any]
    validation_passed: bool
    validation_report: ValidationReport
    infeasibility_reasons: List[str] = []
    entries: List[ScheduleEntryOut] = []
    created_at: datetime


class ManualMoveRequest(BaseModel):
    entry_id: int
    target_day_index: int = Field(..., ge=0, le=6)
    target_slot_index: int = Field(..., ge=0, le=10)
    target_room_id: Optional[int] = None
    auto_assign_room: bool = False
    force: bool = False  # Reject hard conflicts unless explicitly inspected via validate


class ManualSwapRequest(BaseModel):
    source_entry_id: int
    target_entry_id: int


class ManualMoveResponse(BaseModel):
    accepted: bool
    message: str
    validation: ValidationReport
    updated_entries: List[ScheduleEntryOut] = []


# --- Dynamic Conflict & Rescheduling Assistant ---
class ConflictSimulationRequest(BaseModel):
    resource_type: Literal["FACULTY", "ROOM"]
    resource_id: int
    day_index: Optional[int] = None  # None => whole week outage
    slot_index: Optional[int] = None  # None => whole day or whole week
    reason: str = "Ad-hoc unavailability"


class AffectedClassInfo(BaseModel):
    entry_id: int
    batch_code: str
    subject_code: str
    subject_name: str
    faculty_name: str
    room_code: str
    day_index: int
    day_name: str
    slot_index: int
    session_type: str
    lab_group_id: Optional[str] = None


class ConflictSimulationResponse(BaseModel):
    resource_type: str
    resource_id: int
    resource_label: str
    affected_count: int
    affected_classes: List[AffectedClassInfo]
    explanation: str


class SwapChangeItem(BaseModel):
    entry_id: int
    batch_code: str
    subject_code: str
    faculty_name: str
    session_type: str
    from_day_index: int
    from_day_name: str
    from_slot_index: int
    from_room_code: str
    to_day_index: int
    to_day_name: str
    to_slot_index: int
    to_room_id: int
    to_room_code: str
    is_ripple: bool = False


class RescheduleOption(BaseModel):
    rank: int
    strategy_label: str
    disruption_score: float
    classes_moved: int
    ripple_count: int
    batches_affected: int
    rooms_changed: int
    slots_changed: int
    explanation: str
    ai_narrative: Optional[str] = None
    changes: List[SwapChangeItem]


class RescheduleRequest(BaseModel):
    resource_type: Literal["FACULTY", "ROOM"]
    resource_id: int
    day_index: Optional[int] = None
    slot_index: Optional[int] = None
    reason: str = "Ad-hoc unavailability"
    max_options: int = Field(default=3, ge=1, le=5)


class RescheduleResponse(BaseModel):
    feasible: bool
    resource_label: str
    affected_count: int
    options: List[RescheduleOption]
    message: str


class RescheduleApproveRequest(BaseModel):
    resource_type: Literal["FACULTY", "ROOM"]
    resource_id: int
    day_index: Optional[int] = None
    slot_index: Optional[int] = None
    reason: str = "Approved dynamic swap"
    option: RescheduleOption
    decision: Literal["APPROVED", "REJECTED"] = "APPROVED"


# --- Analytics & Activity ---
class ActivityOut(BaseModel):
    id: int
    action: str
    category: str
    message: str
    severity: str
    created_at: datetime
    model_config = {"from_attributes": True}

