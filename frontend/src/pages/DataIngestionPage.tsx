import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, CheckCircle2, FileSpreadsheet, Plus, Search, Trash2, UploadCloud } from "lucide-react";
import { api } from "../services/api";
import { Badge, Button, GlassCard, Input, SectionHeader, Select } from "../components/ui/GlassUI";

type TabKey = "batches" | "subjects" | "assignments" | "departments" | "csv";

const batchSchema = z.object({
  code: z.string().trim().min(2, "Batch code must be at least 2 characters"),
  name: z.string().trim().min(2, "Batch name must be at least 2 characters"),
  department_id: z.coerce.number().min(1, "Please select a department"),
  semester: z.coerce.number().min(1, "Semester must be 1–8").max(8, "Semester must be 1–8"),
  student_count: z.coerce.number().min(1, "Students must be at least 1").max(300, "Max 300 students"),
});

const subjectSchema = z.object({
  code: z.string().trim().min(2, "Subject code must be at least 2 characters"),
  name: z.string().trim().min(2, "Subject title must be at least 2 characters"),
  department_id: z.coerce.number().min(1, "Please select a department"),
  weekly_lecture_hours: z.coerce.number().min(0).max(12),
  weekly_lab_hours: z.coerce
    .number()
    .min(0)
    .max(8)
    .refine((v) => v % 2 === 0, "Lab hours must be a multiple of 2 (0, 2, 4, 6, 8)"),
  required_lab_domain: z.string().optional(),
});

export default function DataIngestionPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<TabKey>("batches");
  const [csvEntity, setCsvEntity] = useState("departments");
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvFeedback, setCsvFeedback] = useState<{ ok: boolean; msg: string; errors?: string[] } | null>(null);
  const [feedback, setFeedback] = useState<{ ok: boolean; msg: string } | null>(null);
  const [assignSearch, setAssignSearch] = useState("");

  const { data: departments = [] } = useQuery({ queryKey: ["departments"], queryFn: api.getDepartments });
  const { data: batches = [] } = useQuery({ queryKey: ["batches"], queryFn: api.getBatches });
  const { data: subjects = [] } = useQuery({ queryKey: ["subjects"], queryFn: api.getSubjects });
  const { data: faculty = [] } = useQuery({ queryKey: ["faculty"], queryFn: api.getFaculty });
  const { data: assignments = [] } = useQuery({ queryKey: ["assignments"], queryFn: api.getAssignments });

  const batchForm = useForm<z.infer<typeof batchSchema>>({
    resolver: zodResolver(batchSchema),
    defaultValues: { code: "", name: "", department_id: 0, semester: 5, student_count: 60 },
  });
  const subjForm = useForm<z.infer<typeof subjectSchema>>({
    resolver: zodResolver(subjectSchema),
    defaultValues: {
      code: "",
      name: "",
      department_id: 0,
      weekly_lecture_hours: 3,
      weekly_lab_hours: 0,
      required_lab_domain: "",
    },
  });

  const [deptForm, setDeptForm] = useState({ code: "", name: "", head_email: "" });
  const [deptError, setDeptError] = useState<string | null>(null);
  const [assignForm, setAssignForm] = useState({ batch_id: "", subject_id: "", faculty_id: "" });
  const [assignError, setAssignError] = useState<string | null>(null);

  const refreshAll = async () => {
    await qc.invalidateQueries({ refetchType: "all" });
  };

  const createBatchMut = useMutation({
    mutationFn: api.createBatch,
    onSuccess: async (created) => {
      batchForm.reset({ code: "", name: "", department_id: 0, semester: 5, student_count: 60 });
      await refreshAll();
      setFeedback({ ok: true, msg: `Saved student division "${created.code}" (${created.name}) to database.` });
    },
    onError: (err: Error) => {
      setFeedback({ ok: false, msg: err.message });
    },
  });

  const createSubjMut = useMutation({
    mutationFn: (v: z.infer<typeof subjectSchema>) =>
      api.createSubject({
        ...v,
        lab_block_size: 2,
        required_lab_domain: v.required_lab_domain?.trim() || undefined,
      }),
    onSuccess: async (created) => {
      subjForm.reset({
        code: "",
        name: "",
        department_id: 0,
        weekly_lecture_hours: 3,
        weekly_lab_hours: 0,
        required_lab_domain: "",
      });
      await refreshAll();
      setFeedback({ ok: true, msg: `Saved subject "${created.code} — ${created.name}" to database.` });
    },
    onError: (err: Error) => {
      setFeedback({ ok: false, msg: err.message });
    },
  });

  const createDeptMut = useMutation({
    mutationFn: api.createDepartment,
    onSuccess: async (created) => {
      setDeptForm({ code: "", name: "", head_email: "" });
      setDeptError(null);
      await refreshAll();
      setFeedback({ ok: true, msg: `Saved department "${created.code} — ${created.name}" to database.` });
    },
    onError: (err: Error) => {
      setDeptError(err.message);
      setFeedback({ ok: false, msg: err.message });
    },
  });

  const createAssignMut = useMutation({
    mutationFn: api.createAssignment,
    onSuccess: async (created) => {
      setAssignForm({ batch_id: "", subject_id: "", faculty_id: "" });
      setAssignError(null);
      await refreshAll();
      setFeedback({
        ok: true,
        msg: `Saved mapping: ${created.batch_code} • ${created.subject_code} -> ${created.faculty_name}.`,
      });
    },
    onError: (err: Error) => {
      setAssignError(err.message);
      setFeedback({ ok: false, msg: err.message });
    },
  });

  const deleteMut = useMutation({
    mutationFn: async ({ kind, id }: { kind: "batch" | "subject" | "assignment" | "department"; id: number }) => {
      if (kind === "batch") return api.deleteBatch(id);
      if (kind === "subject") return api.deleteSubject(id);
      if (kind === "assignment") return api.deleteAssignment(id);
      return api.deleteDepartment(id);
    },
    onSuccess: async (_, vars) => {
      await refreshAll();
      setFeedback({ ok: true, msg: `Deleted ${vars.kind} from database.` });
    },
    onError: (err: Error) => {
      setFeedback({ ok: false, msg: err.message });
    },
  });

  const csvMut = useMutation({
    mutationFn: ({ entity, file }: { entity: string; file: File }) => api.uploadCsv(entity, file),
    onSuccess: async (res) => {
      setCsvFeedback({
        ok: true,
        msg: `Successfully processed CSV: ${res.inserted} inserted, ${res.updated} updated.`,
      });
      await refreshAll();
    },
    onError: (err: any) => {
      const errs = err?.details?.errors || [err.message];
      setCsvFeedback({ ok: false, msg: "CSV validation rejected invalid rows:", errors: errs });
    },
  });

  const tabs: { key: TabKey; label: string; count?: number }[] = [
    { key: "batches", label: "Student Batches", count: batches.length },
    { key: "subjects", label: "Subjects & Hours", count: subjects.length },
    { key: "assignments", label: "Faculty Mapping", count: assignments.length },
    { key: "departments", label: "Departments", count: departments.length },
    { key: "csv", label: "CSV Bulk Upload" },
  ];

  const filteredAssignments = assignments.filter((a) => {
    const q = assignSearch.trim().toLowerCase();
    if (!q) return true;
    return (
      a.batch_code.toLowerCase().includes(q) ||
      a.subject_code.toLowerCase().includes(q) ||
      a.subject_name.toLowerCase().includes(q) ||
      a.faculty_name.toLowerCase().includes(q) ||
      a.faculty_employee_id.toLowerCase().includes(q)
    );
  });

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <SectionHeader
        title="Institutional Data Ingestion"
        subtitle="Manage departments, student divisions, subject lecture/lab hours, faculty mappings, and validated CSV uploads. All changes persist directly to the SQLite database."
      />

      {feedback && (
        <div
          className={`rounded-2xl border p-3.5 text-sm flex items-center justify-between gap-3 ${
            feedback.ok
              ? "bg-[#22C55E]/10 border-[#22C55E]/40 text-[#22C55E]"
              : "bg-[#EF4444]/10 border-[#EF4444]/40 text-[#EF4444]"
          }`}
        >
          <div className="flex items-center gap-2 font-medium">
            {feedback.ok ? <CheckCircle2 className="h-4 w-4 shrink-0" /> : <AlertCircle className="h-4 w-4 shrink-0" />}
            <span>{feedback.msg}</span>
          </div>
          <button
            type="button"
            onClick={() => setFeedback(null)}
            className="text-xs underline opacity-80 cursor-pointer shrink-0"
          >
            Dismiss
          </button>
        </div>
      )}

      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => (
          <Button
            key={t.key}
            variant={tab === t.key ? "primary" : "secondary"}
            size="sm"
            onClick={() => {
              setTab(t.key);
              setFeedback(null);
            }}
          >
            {t.label}
            {t.count !== undefined && <span className="opacity-75">({t.count})</span>}
          </Button>
        ))}
      </div>

      {tab === "batches" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <GlassCard className="lg:col-span-4 h-fit">
            <h2 className="font-display text-lg font-semibold mb-4">Add Student Division</h2>
            <form
              onSubmit={batchForm.handleSubmit((v) => createBatchMut.mutate(v))}
              className="space-y-3"
            >
              <div>
                <Input placeholder="Batch Code (e.g. CSE-E)" {...batchForm.register("code")} />
                {batchForm.formState.errors.code && (
                  <p className="mt-1 text-xs text-[#EF4444]">{batchForm.formState.errors.code.message}</p>
                )}
              </div>
              <div>
                <Input placeholder="Batch Name (e.g. CSE Sem-5 Div E)" {...batchForm.register("name")} />
                {batchForm.formState.errors.name && (
                  <p className="mt-1 text-xs text-[#EF4444]">{batchForm.formState.errors.name.message}</p>
                )}
              </div>
              <div>
                <Select {...batchForm.register("department_id")}>
                  <option value="0">Select Department</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.code} — {d.name}
                    </option>
                  ))}
                </Select>
                {batchForm.formState.errors.department_id && (
                  <p className="mt-1 text-xs text-[#EF4444]">{batchForm.formState.errors.department_id.message}</p>
                )}
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-[11px] text-[#94A3B8]">Semester</label>
                  <Input type="number" placeholder="Semester" {...batchForm.register("semester")} />
                  {batchForm.formState.errors.semester && (
                    <p className="mt-1 text-xs text-[#EF4444]">{batchForm.formState.errors.semester.message}</p>
                  )}
                </div>
                <div>
                  <label className="text-[11px] text-[#94A3B8]">Student Count</label>
                  <Input type="number" placeholder="Student Count" {...batchForm.register("student_count")} />
                  {batchForm.formState.errors.student_count && (
                    <p className="mt-1 text-xs text-[#EF4444]">{batchForm.formState.errors.student_count.message}</p>
                  )}
                </div>
              </div>
              {createBatchMut.error && (
                <div className="text-xs text-[#EF4444]">{(createBatchMut.error as Error).message}</div>
              )}
              <Button type="submit" className="w-full" disabled={createBatchMut.isPending}>
                <Plus className="h-4 w-4" /> {createBatchMut.isPending ? "Saving..." : "Create Division"}
              </Button>
            </form>
          </GlassCard>

          <GlassCard className="lg:col-span-8 overflow-x-auto">
            <h2 className="font-display text-lg font-semibold mb-4">Active Divisions ({batches.length})</h2>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-left text-xs uppercase text-[#94A3B8]">
                  <th className="py-2.5 pr-4">Division</th>
                  <th className="py-2.5 pr-4">Name</th>
                  <th className="py-2.5 pr-4">Department</th>
                  <th className="py-2.5 pr-4">Sem</th>
                  <th className="py-2.5 pr-4">Students</th>
                  <th className="py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {batches.map((b) => (
                  <tr key={b.id} className="hover:bg-slate-800/25">
                    <td className="py-2.5 pr-4 font-semibold text-[#F8FAFC]">{b.code}</td>
                    <td className="py-2.5 pr-4 text-[#94A3B8]">{b.name}</td>
                    <td className="py-2.5 pr-4">
                      <Badge tone="sky">{b.department_code}</Badge>
                    </td>
                    <td className="py-2.5 pr-4 text-[#94A3B8]">Sem {b.semester}</td>
                    <td className="py-2.5 pr-4 text-[#F8FAFC]">{b.student_count}</td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => deleteMut.mutate({ kind: "batch", id: b.id })}
                        className="text-slate-500 hover:text-[#EF4444] cursor-pointer"
                        title="Delete batch"
                      >
                        <Trash2 className="h-4 w-4 inline" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </GlassCard>
        </div>
      )}

      {tab === "subjects" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <GlassCard className="lg:col-span-4 h-fit">
            <h2 className="font-display text-lg font-semibold mb-4">Add Subject</h2>
            <form
              onSubmit={subjForm.handleSubmit((v) => createSubjMut.mutate(v))}
              className="space-y-3"
            >
              <div>
                <Input placeholder="Subject Code (e.g. CS506)" {...subjForm.register("code")} />
                {subjForm.formState.errors.code && (
                  <p className="mt-1 text-xs text-[#EF4444]">{subjForm.formState.errors.code.message}</p>
                )}
              </div>
              <div>
                <Input placeholder="Subject Title" {...subjForm.register("name")} />
                {subjForm.formState.errors.name && (
                  <p className="mt-1 text-xs text-[#EF4444]">{subjForm.formState.errors.name.message}</p>
                )}
              </div>
              <div>
                <Select {...subjForm.register("department_id")}>
                  <option value="0">Select Department</option>
                  {departments.map((d) => (
                    <option key={d.id} value={d.id}>
                      {d.code} — {d.name}
                    </option>
                  ))}
                </Select>
                {subjForm.formState.errors.department_id && (
                  <p className="mt-1 text-xs text-[#EF4444]">{subjForm.formState.errors.department_id.message}</p>
                )}
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-[11px] text-[#94A3B8]">Lecture Hrs/Wk</label>
                  <Input type="number" {...subjForm.register("weekly_lecture_hours")} />
                  {subjForm.formState.errors.weekly_lecture_hours && (
                    <p className="mt-1 text-xs text-[#EF4444]">
                      {subjForm.formState.errors.weekly_lecture_hours.message}
                    </p>
                  )}
                </div>
                <div>
                  <label className="text-[11px] text-[#94A3B8]">Lab Hrs/Wk (multiple of 2)</label>
                  <Input type="number" step={2} {...subjForm.register("weekly_lab_hours")} />
                  {subjForm.formState.errors.weekly_lab_hours && (
                    <p className="mt-1 text-xs text-[#EF4444]">
                      {subjForm.formState.errors.weekly_lab_hours.message}
                    </p>
                  )}
                </div>
              </div>
              <Input
                placeholder="Required Lab Domain (optional: CSE, ECE...)"
                {...subjForm.register("required_lab_domain")}
              />
              {createSubjMut.error && (
                <div className="text-xs text-[#EF4444]">{(createSubjMut.error as Error).message}</div>
              )}
              <Button type="submit" className="w-full" disabled={createSubjMut.isPending}>
                <Plus className="h-4 w-4" /> {createSubjMut.isPending ? "Saving..." : "Add Subject"}
              </Button>
            </form>
          </GlassCard>

          <GlassCard className="lg:col-span-8 overflow-x-auto">
            <h2 className="font-display text-lg font-semibold mb-4">Curriculum Subjects ({subjects.length})</h2>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-left text-xs uppercase text-[#94A3B8]">
                  <th className="py-2.5 pr-4">Code</th>
                  <th className="py-2.5 pr-4">Subject</th>
                  <th className="py-2.5 pr-4">Dept</th>
                  <th className="py-2.5 pr-4">Lec</th>
                  <th className="py-2.5 pr-4">Lab</th>
                  <th className="py-2.5 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {subjects.map((s) => (
                  <tr key={s.id} className="hover:bg-slate-800/25">
                    <td className="py-2.5 pr-4 font-semibold text-[#38BDF8]">{s.code}</td>
                    <td className="py-2.5 pr-4">{s.name}</td>
                    <td className="py-2.5 pr-4">
                      <Badge tone="violet">{s.department_code}</Badge>
                    </td>
                    <td className="py-2.5 pr-4">{s.weekly_lecture_hours}h</td>
                    <td className="py-2.5 pr-4">
                      {s.weekly_lab_hours > 0 ? (
                        <Badge tone="emerald">
                          {s.weekly_lab_hours}h{s.required_lab_domain ? ` (${s.required_lab_domain})` : ""}
                        </Badge>
                      ) : (
                        "—"
                      )}
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        type="button"
                        onClick={() => deleteMut.mutate({ kind: "subject", id: s.id })}
                        className="text-slate-500 hover:text-[#EF4444] cursor-pointer"
                        title="Delete subject"
                      >
                        <Trash2 className="h-4 w-4 inline" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </GlassCard>
        </div>
      )}

      {tab === "assignments" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <GlassCard className="lg:col-span-4 h-fit">
            <h2 className="font-display text-lg font-semibold mb-4">Assign Faculty to Batch Subject</h2>
            <div className="space-y-3">
              <Select
                value={assignForm.batch_id}
                onChange={(e) => {
                  setAssignError(null);
                  setAssignForm((p) => ({ ...p, batch_id: e.target.value }));
                }}
              >
                <option value="">Select Batch</option>
                {batches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.code} — {b.name}
                  </option>
                ))}
              </Select>
              <Select
                value={assignForm.subject_id}
                onChange={(e) => {
                  setAssignError(null);
                  setAssignForm((p) => ({ ...p, subject_id: e.target.value }));
                }}
              >
                <option value="">Select Subject</option>
                {subjects.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code} — {s.name}
                  </option>
                ))}
              </Select>
              <Select
                value={assignForm.faculty_id}
                onChange={(e) => {
                  setAssignError(null);
                  setAssignForm((p) => ({ ...p, faculty_id: e.target.value }));
                }}
              >
                <option value="">Select Faculty</option>
                {faculty.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.employee_id} • {f.name}
                  </option>
                ))}
              </Select>
              {assignError && <div className="text-xs text-[#EF4444]">{assignError}</div>}
              <Button
                className="w-full"
                disabled={createAssignMut.isPending}
                onClick={() => {
                  if (!assignForm.batch_id || !assignForm.subject_id || !assignForm.faculty_id) {
                    setAssignError("Please select a batch, a subject, and a faculty member.");
                    return;
                  }
                  createAssignMut.mutate({
                    batch_id: Number(assignForm.batch_id),
                    subject_id: Number(assignForm.subject_id),
                    faculty_id: Number(assignForm.faculty_id),
                  });
                }}
              >
                <Plus className="h-4 w-4" /> {createAssignMut.isPending ? "Saving..." : "Save Mapping"}
              </Button>
            </div>
          </GlassCard>

          <GlassCard className="lg:col-span-8 overflow-x-auto">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
              <h2 className="font-display text-lg font-semibold">
                Faculty-Subject Mappings ({filteredAssignments.length}
                {assignSearch ? ` of ${assignments.length}` : ""})
              </h2>
              <div className="relative sm:w-64">
                <Search className="h-3.5 w-3.5 text-slate-400 absolute left-3 top-2.5" />
                <Input
                  className="pl-8 py-1.5 text-xs"
                  placeholder="Filter by batch, subject, faculty..."
                  value={assignSearch}
                  onChange={(e) => setAssignSearch(e.target.value)}
                />
              </div>
            </div>
            <div className="max-h-[540px] overflow-y-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-slate-800 text-left text-xs uppercase text-[#94A3B8]">
                    <th className="py-2 pr-3">Batch</th>
                    <th className="py-2 pr-3">Subject</th>
                    <th className="py-2 pr-3">Faculty</th>
                    <th className="py-2 pr-3">Hrs (Lec/Lab)</th>
                    <th className="py-2 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {filteredAssignments.map((a) => (
                    <tr key={a.id} className="hover:bg-slate-800/25">
                      <td className="py-2 pr-3 font-semibold">{a.batch_code}</td>
                      <td className="py-2 pr-3">
                        <span className="text-[#38BDF8] font-medium">{a.subject_code}</span> {a.subject_name}
                      </td>
                      <td className="py-2 pr-3 text-[#94A3B8]">
                        {a.faculty_name} ({a.faculty_employee_id})
                      </td>
                      <td className="py-2 pr-3">
                        {a.weekly_lecture_hours}L + {a.weekly_lab_hours}P
                      </td>
                      <td className="py-2 text-right">
                        <button
                          type="button"
                          onClick={() => deleteMut.mutate({ kind: "assignment", id: a.id })}
                          className="text-slate-500 hover:text-[#EF4444] cursor-pointer"
                          title="Delete mapping"
                        >
                          <Trash2 className="h-4 w-4 inline" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </GlassCard>
        </div>
      )}

      {tab === "departments" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <GlassCard className="lg:col-span-4 h-fit">
            <h2 className="font-display text-lg font-semibold mb-4">Add Department</h2>
            <div className="space-y-3">
              <Input
                placeholder="Code (e.g. AI, min 2 chars)"
                value={deptForm.code}
                onChange={(e) => {
                  setDeptError(null);
                  setDeptForm((p) => ({ ...p, code: e.target.value }));
                }}
              />
              <Input
                placeholder="Department Name"
                value={deptForm.name}
                onChange={(e) => {
                  setDeptError(null);
                  setDeptForm((p) => ({ ...p, name: e.target.value }));
                }}
              />
              <Input
                placeholder="HOD Email (optional)"
                value={deptForm.head_email}
                onChange={(e) => setDeptForm((p) => ({ ...p, head_email: e.target.value }))}
              />
              {deptError && <div className="text-xs text-[#EF4444]">{deptError}</div>}
              <Button
                className="w-full"
                disabled={createDeptMut.isPending}
                onClick={() => {
                  const code = deptForm.code.trim();
                  const name = deptForm.name.trim();
                  if (code.length < 2 || name.length < 2) {
                    setDeptError("Department code and name must each be at least 2 characters.");
                    return;
                  }
                  createDeptMut.mutate({
                    code,
                    name,
                    head_email: deptForm.head_email.trim() || undefined,
                  });
                }}
              >
                <Plus className="h-4 w-4" /> {createDeptMut.isPending ? "Saving..." : "Create Department"}
              </Button>
            </div>
          </GlassCard>
          <GlassCard className="lg:col-span-8">
            <h2 className="font-display text-lg font-semibold mb-4">Departments ({departments.length})</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {departments.map((d) => (
                <div key={d.id} className="rounded-xl bg-[#0B1220] border border-slate-800 p-4 flex justify-between">
                  <div>
                    <Badge tone="sky">{d.code}</Badge>
                    <div className="mt-2 font-semibold text-sm">{d.name}</div>
                    <div className="text-xs text-[#94A3B8]">{d.head_email || "—"}</div>
                  </div>
                  <button
                    type="button"
                    onClick={() => deleteMut.mutate({ kind: "department", id: d.id })}
                    className="text-slate-500 hover:text-[#EF4444] self-start cursor-pointer"
                    title="Delete department"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </GlassCard>
        </div>
      )}

      {tab === "csv" && (
        <GlassCard className="max-w-3xl">
          <div className="flex items-center gap-3 mb-4">
            <FileSpreadsheet className="h-6 w-6 text-[#38BDF8]" />
            <div>
              <h2 className="font-display text-lg font-semibold">Validated CSV Ingestion Pipeline</h2>
              <p className="text-xs text-[#94A3B8]">
                Powered by Pandas. Validates schema, foreign keys, capacities, and duplicate records before committing.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-4">
            <div>
              <label className="text-xs text-[#94A3B8] block mb-1.5">Dataset Entity Type</label>
              <Select value={csvEntity} onChange={(e) => setCsvEntity(e.target.value)}>
                <option value="departments">Departments CSV (code, name, head_email)</option>
                <option value="batches">Batches CSV (code, name, department_code, semester, student_count)</option>
                <option value="faculty">Faculty CSV (employee_id, name, email, department_code, designation, max_weekly_hours, blocked_slots)</option>
                <option value="rooms">Rooms CSV (code, name, building, room_type, lab_domain, capacity)</option>
                <option value="subjects">Subjects CSV (code, name, department_code, weekly_lecture_hours, weekly_lab_hours, lab_domain)</option>
                <option value="assignments">Assignments CSV (batch_code, subject_code, faculty_employee_id)</option>
              </Select>
            </div>
            <div>
              <label className="text-xs text-[#94A3B8] block mb-1.5">Select CSV File</label>
              <input
                type="file"
                accept=".csv"
                onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
                className="w-full text-sm text-[#94A3B8] file:mr-3 file:rounded-xl file:border-0 file:bg-[#38BDF8]/20 file:px-3.5 file:py-2 file:text-xs file:font-semibold file:text-[#38BDF8] hover:file:bg-[#38BDF8]/30 cursor-pointer"
              />
            </div>
          </div>

          <Button
            onClick={() => csvFile && csvMut.mutate({ entity: csvEntity, file: csvFile })}
            disabled={!csvFile || csvMut.isPending}
          >
            <UploadCloud className="h-4 w-4" />
            {csvMut.isPending ? "Validating & Ingesting..." : "Validate & Import CSV"}
          </Button>

          {csvFeedback && (
            <div
              className={`mt-5 rounded-xl border p-4 ${
                csvFeedback.ok
                  ? "bg-[#22C55E]/10 border-[#22C55E]/40 text-[#22C55E]"
                  : "bg-[#EF4444]/10 border-[#EF4444]/40 text-[#EF4444]"
              }`}
            >
              <div className="flex items-center gap-2 font-semibold text-sm">
                {csvFeedback.ok ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
                {csvFeedback.msg}
              </div>
              {csvFeedback.errors && (
                <ul className="mt-2 list-disc list-inside text-xs space-y-1">
                  {csvFeedback.errors.map((e, i) => (
                    <li key={i}>{e}</li>
                  ))}
                </ul>
              )}
            </div>
          )}
        </GlassCard>
      )}
    </motion.div>
  );
}

