import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { AlertTriangle, CheckCircle2, Cpu, Play, ShieldCheck, Sliders } from "lucide-react";
import { api } from "../services/api";
import type { SoftConstraintWeights, TimetableResponse } from "../types";
import { Badge, Button, GlassCard, Input, SectionHeader } from "../components/ui/GlassUI";

const ALL_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

export default function GeneratorPage() {
  const qc = useQueryClient();
  const [name, setName] = useState("Master Academic Timetable — Sem 5");
  const [workingDays, setWorkingDays] = useState<string[]>(["Mon", "Tue", "Wed", "Thu", "Fri"]);
  const [slotsPerDay, setSlotsPerDay] = useState(7);
  const [lunchAfterSlot, setLunchAfterSlot] = useState(3);
  const [maxTimeSeconds, setMaxTimeSeconds] = useState(10);
  const [weights, setWeights] = useState<SoftConstraintWeights>({
    student_idle_gap: 10,
    faculty_idle_gap: 8,
    consecutive_lecture_fatigue: 12,
    undesirable_late_slot: 5,
    room_capacity_waste: 3,
  });
  const [lastResult, setLastResult] = useState<TimetableResponse | null>(null);

  const { data: currentTimetable } = useQuery({
    queryKey: ["timetable"],
    queryFn: api.getTimetable,
    retry: false,
  });

  const generateMut = useMutation({
    mutationFn: api.generateTimetable,
    onSuccess: (res) => {
      setLastResult(res);
      qc.invalidateQueries();
    },
  });

  const active = lastResult || currentTimetable;

  const toggleDay = (d: string) => {
    setWorkingDays((prev) => (prev.includes(d) ? prev.filter((x) => x !== d) : [...prev, d]));
  };

  const weightFields: { key: keyof SoftConstraintWeights; label: string; desc: string }[] = [
    { key: "student_idle_gap", label: "Minimize Student Idle Gaps", desc: "Avoids isolated free hours between classes" },
    { key: "faculty_idle_gap", label: "Minimize Faculty Idle Gaps", desc: "Compacts faculty daily teaching windows" },
    { key: "consecutive_lecture_fatigue", label: "Prevent Faculty Fatigue (3+ Back-to-Back)", desc: "Penalizes 3+ consecutive teaching slots" },
    { key: "undesirable_late_slot", label: "Avoid Late Evening Slot", desc: "Reduces classes placed in the final slot of the day" },
    { key: "room_capacity_waste", label: "Optimize Room Capacity Fit", desc: "Prefers tight-fit classrooms over oversized halls" },
  ];

  const statusTone =
    active?.solver_status === "OPTIMAL"
      ? "emerald"
      : active?.solver_status === "FEASIBLE"
      ? "sky"
      : active?.solver_status === "INFEASIBLE"
      ? "rose"
      : "amber";

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <SectionHeader
        title="OR-Tools CP-SAT Timetable Generator"
        subtitle="Deterministic Constraint Satisfaction Programming with configurable soft-constraint weights and independent post-solve validation."
        action={
          <Button
            size="lg"
            onClick={() =>
              generateMut.mutate({
                name,
                working_days: workingDays,
                slots_per_day: slotsPerDay,
                lunch_after_slot: lunchAfterSlot,
                max_time_seconds: maxTimeSeconds,
                weights,
              })
            }
            disabled={generateMut.isPending || workingDays.length === 0}
          >
            <Play className="h-4 w-4" />
            {generateMut.isPending ? "Solving CP-SAT Model..." : "Generate Conflict-Free Timetable"}
          </Button>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Configuration Panel */}
        <GlassCard className="lg:col-span-5 space-y-5">
          <div className="flex items-center gap-2">
            <Sliders className="h-5 w-5 text-[#38BDF8]" />
            <h2 className="font-display text-lg font-semibold">Scheduling & Objective Configuration</h2>
          </div>

          <div>
            <label className="text-xs text-[#94A3B8] block mb-1.5">Schedule Title</label>
            <Input value={name} onChange={(e) => setName(e.target.value)} />
          </div>

          <div>
            <label className="text-xs text-[#94A3B8] block mb-2">Working Days</label>
            <div className="flex flex-wrap gap-2">
              {ALL_DAYS.map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => toggleDay(d)}
                  className={`rounded-xl px-3 py-1.5 text-xs font-semibold border transition cursor-pointer ${
                    workingDays.includes(d)
                      ? "bg-[#38BDF8]/20 border-[#38BDF8]/50 text-[#38BDF8]"
                      : "bg-[#0B1220] border-slate-800 text-[#94A3B8]"
                  }`}
                >
                  {d}
                </button>
              ))}
            </div>
          </div>

          <div className="grid grid-cols-3 gap-3">
            <div>
              <label className="text-xs text-[#94A3B8] block mb-1">Slots / Day</label>
              <Input
                type="number"
                min={5}
                max={8}
                value={slotsPerDay}
                onChange={(e) => setSlotsPerDay(Number(e.target.value))}
              />
            </div>
            <div>
              <label className="text-xs text-[#94A3B8] block mb-1">Lunch After Slot</label>
              <Input
                type="number"
                min={1}
                max={6}
                value={lunchAfterSlot}
                onChange={(e) => setLunchAfterSlot(Number(e.target.value))}
              />
            </div>
            <div>
              <label className="text-xs text-[#94A3B8] block mb-1">Max Time (sec)</label>
              <Input
                type="number"
                min={3}
                max={30}
                value={maxTimeSeconds}
                onChange={(e) => setMaxTimeSeconds(Number(e.target.value))}
              />
            </div>
          </div>

          <div className="pt-2 border-t border-slate-800 space-y-3.5">
            <div className="text-xs font-semibold uppercase tracking-wider text-[#94A3B8]">
              Soft-Constraint Objective Weights
            </div>
            {weightFields.map((wf) => (
              <div key={wf.key}>
                <div className="flex justify-between text-xs mb-1">
                  <span className="font-medium text-[#F8FAFC]">{wf.label}</span>
                  <span className="text-[#38BDF8] font-mono">{weights[wf.key]}</span>
                </div>
                <input
                  type="range"
                  min={0}
                  max={30}
                  value={weights[wf.key]}
                  onChange={(e) => setWeights((p) => ({ ...p, [wf.key]: Number(e.target.value) }))}
                  className="w-full accent-[#38BDF8] cursor-pointer"
                />
                <div className="text-[11px] text-slate-500">{wf.desc}</div>
              </div>
            ))}
          </div>
        </GlassCard>

        {/* Solver Telemetry & Validation */}
        <div className="lg:col-span-7 space-y-5">
          <GlassCard>
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2.5">
                <Cpu className="h-5 w-5 text-[#8B5CF6]" />
                <h2 className="font-display text-lg font-semibold">Solver Telemetry & Verification</h2>
              </div>
              {active && <Badge tone={statusTone}>{active.solver_status}</Badge>}
            </div>

            {active ? (
              <div className="space-y-4">
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="rounded-xl bg-[#0B1220] border border-slate-800 p-3">
                    <div className="text-[11px] text-[#94A3B8]">Solve Time</div>
                    <div className="text-xl font-display font-bold text-[#F8FAFC] mt-0.5">
                      {Math.round(active.solve_time_ms)} ms
                    </div>
                  </div>
                  <div className="rounded-xl bg-[#0B1220] border border-slate-800 p-3">
                    <div className="text-[11px] text-[#94A3B8]">Quality Score</div>
                    <div className="text-xl font-display font-bold text-[#22C55E] mt-0.5">
                      {active.quality_score}%
                    </div>
                  </div>
                  <div className="rounded-xl bg-[#0B1220] border border-slate-800 p-3">
                    <div className="text-[11px] text-[#94A3B8]">Objective Penalty</div>
                    <div className="text-xl font-display font-bold text-[#38BDF8] mt-0.5">
                      {active.objective_score}
                    </div>
                  </div>
                  <div className="rounded-xl bg-[#0B1220] border border-slate-800 p-3">
                    <div className="text-[11px] text-[#94A3B8]">Scheduled Slots</div>
                    <div className="text-xl font-display font-bold text-[#F8FAFC] mt-0.5">
                      {active.entries.length}
                    </div>
                  </div>
                </div>

                {active.infeasibility_reasons.length > 0 && (
                  <div className="rounded-xl border border-[#EF4444]/40 bg-[#EF4444]/10 p-4 text-sm text-[#EF4444]">
                    <div className="flex items-center gap-2 font-semibold">
                      <AlertTriangle className="h-4 w-4" />
                      Solver Reported Infeasibility / Diagnostic Reasons
                    </div>
                    <ul className="mt-2 list-disc list-inside text-xs space-y-1">
                      {active.infeasibility_reasons.map((r, i) => (
                        <li key={i}>{r}</li>
                      ))}
                    </ul>
                  </div>
                )}

                <div
                  className={`rounded-xl border p-4 ${
                    active.validation_passed
                      ? "border-[#22C55E]/40 bg-[#22C55E]/10"
                      : "border-[#EF4444]/40 bg-[#EF4444]/10"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2 font-semibold text-sm">
                      {active.validation_passed ? (
                        <CheckCircle2 className="h-4 w-4 text-[#22C55E]" />
                      ) : (
                        <AlertTriangle className="h-4 w-4 text-[#EF4444]" />
                      )}
                      Independent Post-Solve Constraint Audit
                    </div>
                    <Badge tone={active.validation_passed ? "emerald" : "rose"}>
                      {active.validation_report.hard_violation_count} Hard • {active.validation_report.soft_warning_count} Soft
                    </Badge>
                  </div>
                  <p className="text-xs text-[#94A3B8] mt-1.5">
                    Checked {active.validation_report.checked_entries} scheduled slots independently against all 10 hard constraints (double-bookings, room capacities, lab consecutiveness & lunch boundary, faculty availability, and weekly hour totals).
                  </p>
                </div>
              </div>
            ) : (
              <div className="py-12 text-center text-sm text-[#94A3B8]">
                Click "Generate Conflict-Free Timetable" to run the OR-Tools CP-SAT solver.
              </div>
            )}
          </GlassCard>

          <GlassCard>
            <div className="flex items-center gap-2 mb-3">
              <ShieldCheck className="h-5 w-5 text-[#22C55E]" />
              <h3 className="font-display text-base font-semibold">Enforced Hard Constraints (100% Deterministic)</h3>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 text-xs text-[#94A3B8]">
              {[
                "Zero faculty simultaneous double-bookings",
                "Zero classroom / lab simultaneous double-bookings",
                "Zero student batch simultaneous double-bookings",
                "Batch student count <= assigned room capacity",
                "Lab sessions strictly use domain-compatible LAB rooms",
                "2-hour labs occupy consecutive slots without crossing lunch",
                "Respects faculty blocked availability windows & outages",
                "Exact weekly lecture & lab hours satisfied per division",
              ].map((rule) => (
                <div key={rule} className="flex items-center gap-2 rounded-lg bg-[#0B1220] px-3 py-2 border border-slate-800/80">
                  <span className="h-1.5 w-1.5 rounded-full bg-[#22C55E] shrink-0" />
                  <span>{rule}</span>
                </div>
              ))}
            </div>
          </GlassCard>
        </div>
      </div>
    </motion.div>
  );
}

