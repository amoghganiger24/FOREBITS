import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { Mail, Plus, Search, ShieldCheck, ShieldOff } from "lucide-react";
import { api } from "../services/api";
import type { Faculty, FacultyAvailabilitySlot } from "../types";
import { Badge, Button, GlassCard, Input, SectionHeader, Select, SLOT_TIME_LABELS } from "../components/ui/GlassUI";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"];

export default function FacultyPage() {
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [deptFilter, setDeptFilter] = useState("ALL");
  const [selectedFac, setSelectedFac] = useState<Faculty | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    employee_id: "",
    name: "",
    email: "",
    department_id: "",
    designation: "Assistant Professor",
    max_weekly_hours: 18,
  });

  const { data: faculty = [] } = useQuery({ queryKey: ["faculty"], queryFn: api.getFaculty });
  const { data: departments = [] } = useQuery({ queryKey: ["departments"], queryFn: api.getDepartments });

  const toggleAvailMut = useMutation({
    mutationFn: ({ id, is_available, blocked_slots }: { id: number; is_available?: boolean; blocked_slots?: FacultyAvailabilitySlot[] }) =>
      api.updateFacultyAvailability(id, { is_available, blocked_slots }),
    onSuccess: () => qc.invalidateQueries(),
  });

  const createMut = useMutation({
    mutationFn: api.createFaculty,
    onSuccess: () => {
      setShowAdd(false);
      setForm({ employee_id: "", name: "", email: "", department_id: "", designation: "Assistant Professor", max_weekly_hours: 18 });
      qc.invalidateQueries();
    },
  });

  const filtered = faculty.filter((f) => {
    const matchesDept = deptFilter === "ALL" || f.department_code === deptFilter;
    const matchesQ =
      f.name.toLowerCase().includes(search.toLowerCase()) ||
      f.employee_id.toLowerCase().includes(search.toLowerCase()) ||
      f.email.toLowerCase().includes(search.toLowerCase());
    return matchesDept && matchesQ;
  });

  const isSlotBlocked = (fac: Faculty, d: number, s: number) =>
    fac.availabilities.some((a) => a.day_index === d && a.slot_index === s && !a.is_available);

  const handleToggleSlot = (fac: Faculty, d: number, s: number) => {
    const blocked = fac.availabilities.filter((a) => !a.is_available);
    const exists = blocked.some((a) => a.day_index === d && a.slot_index === s);
    const next = exists
      ? blocked.filter((a) => !(a.day_index === d && a.slot_index === s))
      : [...blocked, { day_index: d, slot_index: s, is_available: false }];
    toggleAvailMut.mutate({ id: fac.id, blocked_slots: next });
    setSelectedFac({ ...fac, availabilities: next });
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <SectionHeader
        title="Faculty Roster & Availability Windows"
        subtitle="Manage faculty profiles, emails, department allocations, weekly teaching loads, and blocked time-slot matrices."
        action={
          <Button onClick={() => setShowAdd((v) => !v)}>
            <Plus className="h-4 w-4" /> Add Faculty Member
          </Button>
        }
      />

      {showAdd && (
        <GlassCard>
          <h2 className="font-display text-lg font-semibold mb-3">New Faculty Profile</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <Input
              placeholder="Employee ID (e.g. FAC-CSE-09)"
              value={form.employee_id}
              onChange={(e) => setForm((p) => ({ ...p, employee_id: e.target.value }))}
            />
            <Input
              placeholder="Full Name"
              value={form.name}
              onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
            />
            <Input
              placeholder="Email Address"
              value={form.email}
              onChange={(e) => setForm((p) => ({ ...p, email: e.target.value }))}
            />
            <Select
              value={form.department_id}
              onChange={(e) => setForm((p) => ({ ...p, department_id: e.target.value }))}
            >
              <option value="">Select Department</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.code}
                </option>
              ))}
            </Select>
            <Input
              placeholder="Designation"
              value={form.designation}
              onChange={(e) => setForm((p) => ({ ...p, designation: e.target.value }))}
            />
            <Input
              type="number"
              placeholder="Max Weekly Hours"
              value={form.max_weekly_hours}
              onChange={(e) => setForm((p) => ({ ...p, max_weekly_hours: Number(e.target.value) }))}
            />
          </div>
          <div className="mt-3 flex gap-2">
            <Button
              onClick={() =>
                form.department_id &&
                createMut.mutate({ ...form, department_id: Number(form.department_id) })
              }
            >
              Save Faculty
            </Button>
            <Button variant="ghost" onClick={() => setShowAdd(false)}>
              Cancel
            </Button>
          </div>
        </GlassCard>
      )}

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="h-4 w-4 text-slate-400 absolute left-3.5 top-2.5" />
          <Input
            className="pl-10"
            placeholder="Search by name, ID (FAC-CSE-01), or email..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Select className="sm:w-52" value={deptFilter} onChange={(e) => setDeptFilter(e.target.value)}>
          <option value="ALL">All Departments</option>
          {departments.map((d) => (
            <option key={d.id} value={d.code}>
              {d.code}
            </option>
          ))}
        </Select>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-3.5 content-start">
          {filtered.map((f) => {
            const pct = Math.min(100, Math.round((f.assigned_hours / Math.max(1, f.max_weekly_hours)) * 100));
            const blockedCount = f.availabilities.filter((a) => !a.is_available).length;
            return (
              <GlassCard
                key={f.id}
                hover
                className={`cursor-pointer ${selectedFac?.id === f.id ? "border-[#38BDF8]" : ""}`}
              >
                <div onClick={() => setSelectedFac(f)}>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="text-[11px] font-mono text-[#38BDF8]">{f.employee_id}</div>
                      <div className="font-semibold text-[#F8FAFC] mt-0.5">{f.name}</div>
                      <div className="text-xs text-[#94A3B8]">{f.designation}</div>
                    </div>
                    <Badge tone={f.is_available ? "sky" : "rose"}>{f.department_code}</Badge>
                  </div>
                  <div className="mt-2.5 flex items-center gap-1.5 text-xs text-slate-400">
                    <Mail className="h-3.5 w-3.5" />
                    <span className="truncate">{f.email}</span>
                  </div>
                  <div className="mt-3 space-y-1">
                    <div className="flex justify-between text-xs">
                      <span className="text-[#94A3B8]">Weekly Load</span>
                      <span className="font-medium">
                        {f.assigned_hours} / {f.max_weekly_hours}h
                      </span>
                    </div>
                    <div className="h-1.5 rounded-full bg-[#0B1220] overflow-hidden">
                      <div className="h-full bg-[#38BDF8]" style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                  <div className="mt-3 flex items-center justify-between text-[11px]">
                    <span className="text-[#94A3B8]">{blockedCount} blocked window(s)</span>
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        toggleAvailMut.mutate({ id: f.id, is_available: !f.is_available });
                      }}
                      className={`inline-flex items-center gap-1 font-medium cursor-pointer ${
                        f.is_available ? "text-[#22C55E]" : "text-[#EF4444]"
                      }`}
                    >
                      {f.is_available ? (
                        <>
                          <ShieldCheck className="h-3.5 w-3.5" /> Active
                        </>
                      ) : (
                        <>
                          <ShieldOff className="h-3.5 w-3.5" /> Unavailable
                        </>
                      )}
                    </button>
                  </div>
                </div>
              </GlassCard>
            );
          })}
        </div>

        <GlassCard className="lg:col-span-5 h-fit sticky top-20">
          {selectedFac ? (
            <div>
              <div className="flex items-center justify-between mb-3">
                <div>
                  <h2 className="font-display text-lg font-semibold">{selectedFac.name}</h2>
                  <p className="text-xs text-[#94A3B8]">
                    Click any cell to toggle availability window for CP-SAT scheduling
                  </p>
                </div>
                <Badge tone="violet">{selectedFac.employee_id}</Badge>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="text-[#94A3B8]">
                      <th className="py-1.5 text-left">Slot</th>
                      {DAYS.map((d) => (
                        <th key={d} className="py-1.5 text-center">
                          {d}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {SLOT_TIME_LABELS.slice(0, 7).map((label, sIdx) => (
                      <tr key={sIdx}>
                        <td className="py-1.5 pr-2 text-[11px] text-[#94A3B8] whitespace-nowrap">{label}</td>
                        {DAYS.map((_, dIdx) => {
                          const blocked = isSlotBlocked(selectedFac, dIdx, sIdx);
                          return (
                            <td key={dIdx} className="p-1 text-center">
                              <button
                                onClick={() => handleToggleSlot(selectedFac, dIdx, sIdx)}
                                className={`w-full rounded-lg py-1.5 text-[11px] font-medium border transition cursor-pointer ${
                                  blocked
                                    ? "bg-[#EF4444]/20 border-[#EF4444]/40 text-[#EF4444]"
                                    : "bg-[#22C55E]/10 border-[#22C55E]/30 text-[#22C55E] hover:bg-[#22C55E]/20"
                                }`}
                              >
                                {blocked ? "Blocked" : "Free"}
                              </button>
                            </td>
                          );
                        })}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <div className="text-center py-12 text-sm text-[#94A3B8]">
              Select any faculty card to inspect and edit their weekly availability windows.
            </div>
          )}
        </GlassCard>
      </div>
    </motion.div>
  );
}

