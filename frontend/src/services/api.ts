import type {
  AnalyticsPayload,
  Assignment,
  Batch,
  ConflictSimulationResponse,
  Department,
  Faculty,
  FacultyAvailabilitySlot,
  ManualMoveResponse,
  RescheduleOption,
  RescheduleResponse,
  Room,
  SoftConstraintWeights,
  Subject,
  TimetableResponse,
  ValidationReport,
} from "../types";

const BASE = (import.meta.env.VITE_API_URL as string | undefined) || "";

function formatApiError(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item: any) => {
        const loc = Array.isArray(item?.loc) ? item.loc.filter((p: any) => p !== "body").join(".") : "";
        const msg = item?.msg || JSON.stringify(item);
        return loc ? `${loc}: ${msg}` : msg;
      })
      .join(" • ");
  }
  if (detail && typeof detail === "object" && "message" in detail && typeof (detail as any).message === "string") {
    return (detail as any).message;
  }
  return detail ? JSON.stringify(detail) : fallback;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(init?.headers || {}),
    },
    ...init,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    const msg = formatApiError(body?.detail, res.statusText);
    const err = new Error(msg) as Error & { details?: unknown };
    err.details = body?.detail;
    throw err;
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () =>
    request<{
      status: string;
      service: string;
      database?: { connected: boolean; dialect: string; counts: Record<string, number> };
    }>("/api/health"),
  getAnalytics: () => request<AnalyticsPayload>("/api/analytics"),
  getDepartments: () => request<Department[]>("/api/departments"),
  createDepartment: (data: { code: string; name: string; head_email?: string }) =>
    request<Department>("/api/departments", { method: "POST", body: JSON.stringify(data) }),
  deleteDepartment: (id: number) => request(`/api/departments/${id}`, { method: "DELETE" }),

  getBatches: () => request<Batch[]>("/api/batches"),
  createBatch: (data: {
    code: string;
    name: string;
    department_id: number;
    semester: number;
    student_count: number;
  }) => request<Batch>("/api/batches", { method: "POST", body: JSON.stringify(data) }),
  deleteBatch: (id: number) => request(`/api/batches/${id}`, { method: "DELETE" }),

  getFaculty: () => request<Faculty[]>("/api/faculty"),
  createFaculty: (data: {
    employee_id: string;
    name: string;
    email: string;
    department_id: number;
    designation: string;
    max_weekly_hours: number;
  }) => request<Faculty>("/api/faculty", { method: "POST", body: JSON.stringify(data) }),
  updateFacultyAvailability: (
    id: number,
    data: { is_available?: boolean; blocked_slots?: FacultyAvailabilitySlot[] }
  ) => request(`/api/faculty/${id}/availability`, { method: "PATCH", body: JSON.stringify(data) }),
  deleteFaculty: (id: number) => request(`/api/faculty/${id}`, { method: "DELETE" }),

  getRooms: () => request<Room[]>("/api/rooms"),
  createRoom: (data: {
    code: string;
    name: string;
    building: string;
    room_type: "CLASSROOM" | "LAB";
    lab_domain?: string;
    capacity: number;
  }) => request<Room>("/api/rooms", { method: "POST", body: JSON.stringify(data) }),
  updateRoomStatus: (id: number, is_available: boolean) =>
    request(`/api/rooms/${id}/status`, { method: "PATCH", body: JSON.stringify({ is_available }) }),
  deleteRoom: (id: number) => request(`/api/rooms/${id}`, { method: "DELETE" }),

  getSubjects: () => request<Subject[]>("/api/subjects"),
  createSubject: (data: {
    code: string;
    name: string;
    department_id: number;
    weekly_lecture_hours: number;
    weekly_lab_hours: number;
    lab_block_size: number;
    required_lab_domain?: string;
  }) => request<Subject>("/api/subjects", { method: "POST", body: JSON.stringify(data) }),
  deleteSubject: (id: number) => request(`/api/subjects/${id}`, { method: "DELETE" }),

  getAssignments: () => request<Assignment[]>("/api/assignments"),
  createAssignment: (data: { batch_id: number; subject_id: number; faculty_id: number }) =>
    request<Assignment>("/api/assignments", { method: "POST", body: JSON.stringify(data) }),
  deleteAssignment: (id: number) => request(`/api/assignments/${id}`, { method: "DELETE" }),

  uploadCsv: async (entityType: string, file: File) => {
    const fd = new FormData();
    fd.append("entity_type", entityType);
    fd.append("file", file);
    return request<{ success: boolean; inserted: number; updated: number; errors: string[] }>(
      "/api/upload/csv",
      { method: "POST", body: fd }
    );
  },

  resetSeed: () => request("/api/seed?force=true&generate_initial=true", { method: "POST" }),

  getTimetable: () => request<TimetableResponse>("/api/timetable"),
  generateTimetable: (payload: {
    name: string;
    working_days: string[];
    slots_per_day: number;
    lunch_after_slot: number;
    max_time_seconds: number;
    weights: SoftConstraintWeights;
  }) => request<TimetableResponse>("/api/timetable/generate", { method: "POST", body: JSON.stringify(payload) }),

  validateMove: (payload?: {
    entry_id: number;
    target_day_index: number;
    target_slot_index: number;
    target_room_id?: number;
  }) =>
    request<ValidationReport>("/api/timetable/validate", {
      method: "POST",
      body: payload ? JSON.stringify(payload) : undefined,
    }),

  moveEntry: (payload: {
    entry_id: number;
    target_day_index: number;
    target_slot_index: number;
    target_room_id?: number;
    auto_assign_room?: boolean;
  }) => request<ManualMoveResponse>("/api/timetable/move", { method: "POST", body: JSON.stringify(payload) }),

  swapEntries: (payload: { source_entry_id: number; target_entry_id: number }) =>
    request<ManualMoveResponse>("/api/timetable/swap", { method: "POST", body: JSON.stringify(payload) }),

  getValidTargets: (entryId: number, viewMode: "BATCH" | "FACULTY" | "ROOM", entityId: number) =>
    request<{
      entry_id: number;
      swappable_entry_ids: number[];
      movable_cells: { day_index: number; slot_index: number }[];
    }>(`/api/timetable/valid-targets/${entryId}?view_mode=${viewMode}&entity_id=${entityId}`),

  simulateConflict: (payload: {
    resource_type: "FACULTY" | "ROOM";
    resource_id: number;
    day_index?: number | null;
    slot_index?: number | null;
    reason: string;
  }) => request<ConflictSimulationResponse>("/api/conflicts/simulate", { method: "POST", body: JSON.stringify(payload) }),

  computeReschedule: (payload: {
    resource_type: "FACULTY" | "ROOM";
    resource_id: number;
    day_index?: number | null;
    slot_index?: number | null;
    reason: string;
    max_options?: number;
  }) => request<RescheduleResponse>("/api/reschedule", { method: "POST", body: JSON.stringify(payload) }),

  approveReschedule: (payload: {
    resource_type: "FACULTY" | "ROOM";
    resource_id: number;
    day_index?: number | null;
    slot_index?: number | null;
    reason: string;
    option: RescheduleOption;
    decision: "APPROVED" | "REJECTED";
  }) => request<{ applied: boolean; status: string }>("/api/reschedule/approve", { method: "POST", body: JSON.stringify(payload) }),

  getRescheduleHistory: () => request<any[]>("/api/reschedule/history"),
  getOutages: () => request<any[]>("/api/outages"),
  clearOutage: (id: number) => request(`/api/outages/${id}`, { method: "DELETE" }),
  getVersions: () => request<any[]>("/api/versions"),

  exportPdfUrl: (params?: { batch_id?: number; faculty_id?: number; room_id?: number }) => {
    const q = new URLSearchParams();
    if (params?.batch_id) q.set("batch_id", String(params.batch_id));
    if (params?.faculty_id) q.set("faculty_id", String(params.faculty_id));
    if (params?.room_id) q.set("room_id", String(params.room_id));
    const qs = q.toString();
    return `${BASE}/api/export/pdf${qs ? `?${qs}` : ""}`;
  },
  exportIcsUrl: (params?: { batch_id?: number; faculty_id?: number; room_id?: number }) => {
    const q = new URLSearchParams();
    if (params?.batch_id) q.set("batch_id", String(params.batch_id));
    if (params?.faculty_id) q.set("faculty_id", String(params.faculty_id));
    if (params?.room_id) q.set("room_id", String(params.room_id));
    const qs = q.toString();
    return `${BASE}/api/export/ics${qs ? `?${qs}` : ""}`;
  },
};

