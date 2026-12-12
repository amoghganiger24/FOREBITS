import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { AlertCircle, CheckCircle2, FileSpreadsheet, Plus, Trash2, UploadCloud } from "lucide-react";
import { api } from "../services/api";
import { Badge, Button, GlassCard, Input, SectionHeader, Select } from "../components/ui/GlassUI";

type TabKey = "batches" | "subjects" | "assignments" | "departments" | "csv";

const batchSchema = z.object({
  code: z.string().min(2),
  name: z.string().min(2),
  department_id: z.coerce.number().min(1),
  semester: z.coerce.number().min(1).max(8),
  student_count: z.coerce.number().min(1).max(300),
});

const subjectSchema = z.object({
  code: z.string().min(2),
  name: z.string().min(2),
  department_id: z.coerce.number().min(1),
  weekly_lecture_hours: z.coerce.number().min(0).max(12),
  weekly_lab_hours: z.coerce.number().min(0).max(8),
  required_lab_domain: z.string().optional(),
});

export default function DataIngestionPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<TabKey>("batches");
  const [csvEntity, setCsvEntity] = useState("faculty");
  const [csvFile, setCsvFile] = useState<File | null>(null);
  const [csvFeedback, setCsvFeedback] = useState<{ ok: boolean; msg: string; errors?: string[] } | null>(null);

  const { data: departments = [] } = useQuery({ queryKey: ["departments"], queryFn: api.getDepartments });
  const { data: batches = [] } = useQuery({ queryKey: ["batches"], queryFn: api.getBatches });
  const { data: subjects = [] } = useQuery({ queryKey: ["subjects"], queryFn: api.getSubjects });
  const { data: faculty = [] } = useQuery({ queryKey: ["faculty"], queryFn: api.getFaculty });
  const { data: assignments = [] } = useQuery({ queryKey: ["assignments"], queryFn: api.getAssignments });

  const batchForm = useForm<z.infer<typeof batchSchema>>({
    resolver: zodResolver(batchSchema),
    defaultValues: { semester: 5, student_count: 60 },
  });
  const subjForm = useForm<z.infer<typeof subjectSchema>>({
    resolver: zodResolver(subjectSchema),
    defaultValues: { weekly_lecture_hours: 3, weekly_lab_hours: 0 },
  });

  const [deptForm, setDeptForm] = useState({ code: "", name: "", head_email: "" });
  const [assignForm, setAssignForm] = useState({ batch_id: "", subject_id: "", faculty_id: "" });

  const refreshAll = () => qc.invalidateQueries();

  const createBatchMut = useMutation({
    mutationFn: api.createBatch,
    onSuccess: () => {
      batchForm.reset({ semester: 5, student_count: 60 });
      refreshAll();
    },
  });

  const createSubjMut = useMutation({
    mutationFn: (v: z.infer<typeof subjectSchema>) =>
      api.createSubject({
        ...v,
        lab_block_size: 2,
        required_lab_domain: v.required_lab_domain || undefined,
      }),
    onSuccess: () => {
      subjForm.reset({ weekly_lecture_hours: 3, weekly_lab_hours: 0 });
      refreshAll();
    },
  });

  const csvMut = useMutation({
    mutationFn: ({ entity, file }: { entity: string; file: File }) => api.uploadCsv(entity, file),
    onSuccess: (res) => {
      setCsvFeedback({
        ok: true,
        msg: `Successfully processed CSV: ${res.inserted} inserted, ${res.updated} updated.`,
      });
      refreshAll();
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

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <SectionHeader
        title="Institutional Data Ingestion"
        subtitle="Manage departments, student divisions, subject lecture/lab hours, faculty mappings, and validated CSV uploads."
      />

      <div className="flex flex-wrap gap-2">
        {tabs.map((t) => (
          <Button
            key={t.key}
            variant={tab === t.key ? "primary" : "secondary"}
            size="sm"
            onClick={() => setTab(t.key)}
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
              <Input placeholder="Batch Code (e.g. CSE-E)" {...batchForm.register("code")} />
              <Input placeholder="Batch Name" {...batchForm.register("name")} />
              <Select {...batchForm.register("department_id")}>
                <option value="">Select Department</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </Select>
              <div className="grid grid-cols-2 gap-3">
                <Input type="number" placeholder="Semester" {...batchForm.register("semester")} />
                <Input type="number" placeholder="Student Count" {...batchForm.register("student_count")} />
              </div>
              {createBatchMut.error && (
                <div className="text-xs text-[#EF4444]">{(createBatchMut.error as Error).message}</div>
              )}
              <Button type="submit" className="w-full" disabled={createBatchMut.isPending}>
                <Plus className="h-4 w-4" /> Create Division
              </Button>
            </form>
          </GlassCard>

          <GlassCard className="lg:col-span-8 overflow-x-auto">
            <h2 className="font-display text-lg font-semibold mb-4">Active Divisions ({batches.length})</h2>
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-left text-xs uppercase text-[#94A3B8]">
                  <th className="py-2.5 pr-4">Division</th>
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
                    <td className="py-2.5 pr-4">
                      <Badge tone="sky">{b.department_code}</Badge>
                    </td>
                    <td className="py-2.5 pr-4 text-[#94A3B8]">Sem {b.semester}</td>
                    <td className="py-2.5 pr-4 text-[#F8FAFC]">{b.student_count}</td>
                    <td className="py-2.5 text-right">
                      <button
                        onClick={() => api.deleteBatch(b.id).then(refreshAll)}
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
              <Input placeholder="Subject Code (e.g. CS506)" {...subjForm.register("code")} />
              <Input placeholder="Subject Title" {...subjForm.register("name")} />
              <Select {...subjForm.register("department_id")}>
                <option value="">Select Department</option>
                {departments.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.code} — {d.name}
                  </option>
                ))}
              </Select>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="text-[11px] text-[#94A3B8]">Lecture Hrs/Wk</label>
                  <Input type="number" {...subjForm.register("weekly_lecture_hours")} />
                </div>
                <div>
                  <label className="text-[11px] text-[#94A3B8]">Lab Hrs/Wk (multiple of 2)</label>
                  <Input type="number" step={2} {...subjForm.register("weekly_lab_hours")} />
                </div>
              </div>
              <Input placeholder="Required Lab Domain (optional: CSE, ECE...)" {...subjForm.register("required_lab_domain")} />
              {createSubjMut.error && (
                <div className="text-xs text-[#EF4444]">{(createSubjMut.error as Error).message}</div>
              )}
              <Button type="submit" className="w-full">
                <Plus className="h-4 w-4" /> Add Subject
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
                      {s.weekly_lab_hours > 0 ? <Badge tone="emerald">{s.weekly_lab_hours}h ({s.required_lab_domain})</Badge> : "—"}
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        onClick={() => api.deleteSubject(s.id).then(refreshAll)}
                        className="text-slate-500 hover:text-[#EF4444] cursor-pointer"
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
                onChange={(e) => setAssignForm((p) => ({ ...p, batch_id: e.target.value }))}
              >
                <option value="">Select Batch</option>
                {batches.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.code}
                  </option>
                ))}
              </Select>
              <Select
                value={assignForm.subject_id}
                onChange={(e) => setAssignForm((p) => ({ ...p, subject_id: e.target.value }))}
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
                onChange={(e) => setAssignForm((p) => ({ ...p, faculty_id: e.target.value }))}
              >
                <option value="">Select Faculty</option>
                {faculty.map((f) => (
                  <option key={f.id} value={f.id}>
                    {f.employee_id} • {f.name}
                  </option>
                ))}
              </Select>
              <Button
                className="w-full"
                onClick={() => {
                  if (assignForm.batch_id && assignForm.subject_id && assignForm.faculty_id) {
                    api
                      .createAssignment({
                        batch_id: Number(assignForm.batch_id),
                        subject_id: Number(assignForm.subject_id),
                        faculty_id: Number(assignForm.faculty_id),
                      })
                      .then(refreshAll);
                  }
                }}
              >
                <Plus className="h-4 w-4" /> Save Mapping
              </Button>
            </div>
          </GlassCard>

          <GlassCard className="lg:col-span-8 overflow-x-auto max-h-[540px] overflow-y-auto">
            <h2 className="font-display text-lg font-semibold mb-4">Faculty-Subject Mappings ({assignments.length})</h2>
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
                {assignments.map((a) => (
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
                        onClick={() => api.deleteAssignment(a.id).then(refreshAll)}
                        className="text-slate-500 hover:text-[#EF4444] cursor-pointer"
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

      {tab === "departments" && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <GlassCard className="lg:col-span-4 h-fit">
            <h2 className="font-display text-lg font-semibold mb-4">Add Department</h2>
            <div className="space-y-3">
              <Input
                placeholder="Code (e.g. AI)"
                value={deptForm.code}
                onChange={(e) => setDeptForm((p) => ({ ...p, code: e.target.value }))}
              />
              <Input
                placeholder="Department Name"
                value={deptForm.name}
                onChange={(e) => setDeptForm((p) => ({ ...p, name: e.target.value }))}
              />
              <Input
                placeholder="HOD Email"
                value={deptForm.head_email}
                onChange={(e) => setDeptForm((p) => ({ ...p, head_email: e.target.value }))}
              />
              <Button
                className="w-full"
                onClick={() => {
                  if (deptForm.code && deptForm.name) {
                    api.createDepartment(deptForm).then(() => {
                      setDeptForm({ code: "", name: "", head_email: "" });
                      refreshAll();
                    });
                  }
                }}
              >
                <Plus className="h-4 w-4" /> Create Department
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
                    onClick={() => api.deleteDepartment(d.id).then(refreshAll)}
                    className="text-slate-500 hover:text-[#EF4444] self-start cursor-pointer"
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
                <option value="departments">Departments CSV (code, name)</option>
                <option value="batches">Batches CSV (code, name, department_code, semester, student_count)</option>
                <option value="faculty">Faculty CSV (employee_id, name, email, department_code, max_weekly_hours)</option>
                <option value="rooms">Rooms CSV (code, name, room_type, capacity)</option>
                <option value="subjects">Subjects CSV (code, name, department_code, weekly_lecture_hours, weekly_lab_hours)</option>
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

