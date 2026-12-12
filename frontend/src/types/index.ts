export interface Department {
  id: number;
  code: string;
  name: string;
  head_email?: string | null;
}

export interface Batch {
  id: number;
  code: string;
  name: string;
  department_id: number;
  department_code?: string | null;
  semester: number;
  student_count: number;
}

export interface FacultyAvailabilitySlot {
  day_index: number;
  slot_index: number;
  is_available: boolean;
}

export interface Faculty {
  id: number;
  employee_id: string;
  name: string;
  email: string;
  department_id: number;
  department_code?: string | null;
  designation: string;
  max_weekly_hours: number;
  is_available: boolean;
  assigned_hours: number;
  availabilities: FacultyAvailabilitySlot[];
}

export interface Room {
  id: number;
  code: string;
  name: string;
  building: string;
  room_type: "CLASSROOM" | "LAB";
  lab_domain?: string | null;
  capacity: number;
  is_available: boolean;
}

export interface Subject {
  id: number;
  code: string;
  name: string;
  department_id: number;
  department_code?: string | null;
  weekly_lecture_hours: number;
  weekly_lab_hours: number;
  lab_block_size: number;
  required_lab_domain?: string | null;
}

export interface Assignment {
  id: number;
  batch_id: number;
  batch_code: string;
  subject_id: number;
  subject_code: string;
  subject_name: string;
  faculty_id: number;
  faculty_name: string;
  faculty_employee_id: string;
  weekly_lecture_hours: number;
  weekly_lab_hours: number;
}

export interface ScheduleEntry {
  id: number;
  schedule_id: number;
  batch_id: number;
  batch_code: string;
  department_code: string;
  subject_id: number;
  subject_code: string;
  subject_name: string;
  faculty_id: number;
  faculty_employee_id: string;
  faculty_name: string;
  room_id: number;
  room_code: string;
  room_type: "CLASSROOM" | "LAB";
  room_capacity: number;
  batch_size: number;
  day_index: number;
  day_name: string;
  slot_index: number;
  session_type: "LECTURE" | "LAB";
  lab_group_id?: string | null;
  is_locked: boolean;
}

export interface ConflictDetail {
  conflict_type: string;
  severity: "HARD" | "SOFT";
  message: string;
  day_index?: number | null;
  slot_index?: number | null;
  entry_ids: number[];
  resource_label?: string | null;
}

export interface ValidationReport {
  valid: boolean;
  hard_violation_count: number;
  soft_warning_count: number;
  conflicts: ConflictDetail[];
  checked_entries: number;
}

export interface TimetableResponse {
  id: number;
  name: string;
  solver_status: "OPTIMAL" | "FEASIBLE" | "INFEASIBLE" | "UNKNOWN";
  solve_time_ms: number;
  objective_score: number;
  quality_score: number;
  working_days: string[];
  slots_per_day: number;
  lunch_after_slot: number;
  weights: Record<string, number>;
  validation_passed: boolean;
  validation_report: ValidationReport;
  infeasibility_reasons: string[];
  entries: ScheduleEntry[];
  created_at: string;
}

export interface SoftConstraintWeights {
  student_idle_gap: number;
  faculty_idle_gap: number;
  consecutive_lecture_fatigue: number;
  undesirable_late_slot: number;
  room_capacity_waste: number;
}

export interface ManualMoveResponse {
  accepted: boolean;
  message: string;
  validation: ValidationReport;
  updated_entries: ScheduleEntry[];
}

export interface AffectedClassInfo {
  entry_id: number;
  batch_code: string;
  subject_code: string;
  subject_name: string;
  faculty_name: string;
  room_code: string;
  day_index: number;
  day_name: string;
  slot_index: number;
  session_type: string;
  lab_group_id?: string | null;
}

export interface ConflictSimulationResponse {
  resource_type: "FACULTY" | "ROOM";
  resource_id: number;
  resource_label: string;
  affected_count: number;
  affected_classes: AffectedClassInfo[];
  explanation: string;
}

export interface SwapChangeItem {
  entry_id: number;
  batch_code: string;
  subject_code: string;
  faculty_name: string;
  session_type: string;
  from_day_index: number;
  from_day_name: string;
  from_slot_index: number;
  from_room_code: string;
  to_day_index: number;
  to_day_name: string;
  to_slot_index: number;
  to_room_id: number;
  to_room_code: string;
  is_ripple: boolean;
}

export interface RescheduleOption {
  rank: number;
  strategy_label: string;
  disruption_score: number;
  classes_moved: number;
  ripple_count: number;
  batches_affected: number;
  rooms_changed: number;
  slots_changed: number;
  explanation: string;
  ai_narrative?: string | null;
  changes: SwapChangeItem[];
}

export interface RescheduleResponse {
  feasible: boolean;
  resource_label: string;
  affected_count: number;
  options: RescheduleOption[];
  message: string;
}

export interface AnalyticsPayload {
  kpis: {
    total_departments: number;
    total_batches: number;
    total_faculty: number;
    total_rooms: number;
    total_subjects: number;
    total_scheduled_classes: number;
    constraint_violations: number;
    soft_warnings: number;
    room_utilization_pct: number;
    avg_faculty_hours: number;
    solver_status: string;
    quality_score: number;
    solve_time_ms: number;
    reschedules_applied: number;
    active_outages: number;
  };
  faculty_workload: {
    id: number;
    employee_id: string;
    name: string;
    assigned_hours: number;
    max_weekly_hours: number;
    utilization_pct: number;
  }[];
  room_utilization: {
    id: number;
    code: string;
    room_type: string;
    capacity: number;
    occupied_slots: number;
    total_slots: number;
    utilization_pct: number;
  }[];
  department_breakdown: {
    code: string;
    name: string;
    batches: number;
    faculty: number;
    subjects: number;
    lecture_hours: number;
    lab_hours: number;
  }[];
  recent_activities: {
    id: number;
    action: string;
    category: string;
    message: string;
    severity: string;
    created_at: string;
  }[];
}

