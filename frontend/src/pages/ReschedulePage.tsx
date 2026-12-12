import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import {
  AlertTriangle,
  ArrowRight,
  Check,
  History,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import { api } from "../services/api";
import type {
  ConflictSimulationResponse,
  RescheduleOption,
  RescheduleResponse,
} from "../types";
import {
  Badge,
  Button,
  GlassCard,
  Input,
  SectionHeader,
  Select,
  SLOT_TIME_LABELS,
} from "../components/ui/GlassUI";

const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"];

export default function ReschedulePage() {
  const qc = useQueryClient();
  const [resourceType, setResourceType] = useState<"FACULTY" | "ROOM">("ROOM");
  const [resourceId, setResourceId] = useState<string>("");
  const [dayIndex, setDayIndex] = useState<string>(""); // "" = all days
  const [slotIndex, setSlotIndex] = useState<string>(""); // "" = all slots
  const [reason, setReason] = useState("Emergency maintenance / faculty leave");

  const [simResult, setSimResult] = useState<ConflictSimulationResponse | null>(null);
  const [reschedResult, setReschedResult] = useState<RescheduleResponse | null>(null);
  const [banner, setBanner] = useState<string | null>(null);

  const { data: faculty = [] } = useQuery({ queryKey: ["faculty"], queryFn: api.getFaculty });
  const { data: rooms = [] } = useQuery({ queryKey: ["rooms"], queryFn: api.getRooms });
  const { data: history = [] } = useQuery({ queryKey: ["resched-history"], queryFn: api.getRescheduleHistory });
  const { data: versions = [] } = useQuery({ queryKey: ["versions"], queryFn: api.getVersions });

  const effectiveResId =
    resourceId !== ""
      ? Number(resourceId)
      : resourceType === "ROOM"
      ? rooms[0]?.id || 0
      : faculty[0]?.id || 0;

  const simMut = useMutation({
    mutationFn: api.simulateConflict,
    onSuccess: (res) => {
      setSimResult(res);
      setReschedResult(null);
      setBanner(null);
    },
  });

  const reschedMut = useMutation({
    mutationFn: api.computeReschedule,
    onSuccess: (res) => {
      setReschedResult(res);
      setBanner(null);
    },
  });

  const approveMut = useMutation({
    mutationFn: api.approveReschedule,
    onSuccess: (res) => {
      setBanner(
        res.applied
          ? "Swap plan approved and applied! All hard constraints verified at 0 clashes and version snapshot saved."
          : "Swap recommendation rejected and logged."
      );
      setSimResult(null);
      setReschedResult(null);
      qc.invalidateQueries();
    },
  });

  const payloadBase = {
    resource_type: resourceType,
    resource_id: effectiveResId,
    day_index: dayIndex === "" ? null : Number(dayIndex),
    slot_index: slotIndex === "" ? null : Number(slotIndex),
    reason,
  };

  const handleDecision = (option: RescheduleOption, decision: "APPROVED" | "REJECTED") => {
    approveMut.mutate({
      ...payloadBase,
      option,
      decision,
    });
  };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <SectionHeader
        title="Dynamic Conflict & Minimal-Ripple Swap Assistant"
        subtitle="Simulate faculty unavailability or room outages, analyze cascading ripple effects, and apply ranked zero-clash replacements."
      />

      {banner && (
        <div className="rounded-2xl border border-[#22C55E]/40 bg-[#22C55E]/10 p-4 text-sm text-[#22C55E] flex items-center justify-between">
          <span>{banner}</span>
          <button onClick={() => setBanner(null)} className="text-xs underline cursor-pointer">
            Close
          </button>
        </div>
      )}

      {/* Outage Simulator Controls */}
      <GlassCard>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-3">
          <div>
            <label className="text-xs text-[#94A3B8] block mb-1">Outage Resource Type</label>
            <Select
              value={resourceType}
              onChange={(e) => {
                setResourceType(e.target.value as "FACULTY" | "ROOM");
                setResourceId("");
                setSimResult(null);
                setReschedResult(null);
              }}
            >
              <option value="ROOM">Room / Laboratory Outage</option>
              <option value="FACULTY">Faculty Unavailability</option>
            </Select>
          </div>

          <div>
            <label className="text-xs text-[#94A3B8] block mb-1">
              Select {resourceType === "ROOM" ? "Room / Lab" : "Faculty"}
            </label>
            <Select value={effectiveResId || ""} onChange={(e) => setResourceId(e.target.value)}>
              {resourceType === "ROOM"
                ? rooms.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.code} — {r.room_type} (Cap {r.capacity})
                    </option>
                  ))
                : faculty.map((f) => (
                    <option key={f.id} value={f.id}>
                      {f.employee_id} • {f.name} ({f.assigned_hours}h)
                    </option>
                  ))}
            </Select>
          </div>

          <div>
            <label className="text-xs text-[#94A3B8] block mb-1">Day Scope</label>
            <Select value={dayIndex} onChange={(e) => setDayIndex(e.target.value)}>
              <option value="">Entire Week (All Days)</option>
              {DAYS.map((d, i) => (
                <option key={d} value={i}>
                  {d} Only
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label className="text-xs text-[#94A3B8] block mb-1">Slot Scope</label>
            <Select value={slotIndex} onChange={(e) => setSlotIndex(e.target.value)}>
              <option value="">All Slots on Day</option>
              {SLOT_TIME_LABELS.slice(0, 7).map((lbl, i) => (
                <option key={i} value={i}>
                  Slot {i + 1} ({lbl})
                </option>
              ))}
            </Select>
          </div>

          <div>
            <label className="text-xs text-[#94A3B8] block mb-1">Outage Reason</label>
            <Input value={reason} onChange={(e) => setReason(e.target.value)} />
          </div>
        </div>

        <div className="mt-4 flex flex-wrap gap-3">
          <Button
            variant="secondary"
            onClick={() => effectiveResId && simMut.mutate(payloadBase)}
            disabled={simMut.isPending || !effectiveResId}
          >
            <Search className="h-4 w-4" />
            {simMut.isPending ? "Scanning Impact..." : "1. Simulate Impact"}
          </Button>
          <Button
            variant="primary"
            onClick={() => effectiveResId && reschedMut.mutate({ ...payloadBase, max_options: 3 })}
            disabled={reschedMut.isPending || !effectiveResId}
          >
            <Sparkles className="h-4 w-4" />
            {reschedMut.isPending ? "Computing Minimal-Disruption Swaps..." : "2. Compute Minimal-Disruption Swaps (CP-SAT)"}
          </Button>
        </div>
      </GlassCard>

      {/* Affected Classes Preview */}
      {simResult && (
        <GlassCard>
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <AlertTriangle className="h-5 w-5 text-[#F59E0B]" />
              <h2 className="font-display text-lg font-semibold">
                Impact Analysis: {simResult.resource_label}
              </h2>
            </div>
            <Badge tone={simResult.affected_count > 0 ? "amber" : "emerald"}>
              {simResult.affected_count} Affected Slot(s)
            </Badge>
          </div>
          <p className="text-sm text-[#94A3B8] mb-3">{simResult.explanation}</p>
          {simResult.affected_classes.length > 0 && (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
              {simResult.affected_classes.map((ac) => (
                <div key={ac.entry_id} className="rounded-xl bg-[#0B1220] border border-slate-800 p-3 text-xs">
                  <div className="flex justify-between font-semibold">
                    <span className="text-[#38BDF8]">
                      {ac.batch_code} • {ac.subject_code}
                    </span>
                    <Badge tone={ac.session_type === "LAB" ? "violet" : "slate"}>{ac.session_type}</Badge>
                  </div>
                  <div className="text-[#F8FAFC] mt-1">{ac.subject_name}</div>
                  <div className="text-[#94A3B8] mt-1">
                    {ac.day_name} Slot {ac.slot_index + 1} • {ac.room_code} • {ac.faculty_name}
                  </div>
                </div>
              ))}
            </div>
          )}
        </GlassCard>
      )}

      {/* Ranked Swap Recommendations */}
      {reschedResult && (
        <div className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-display text-xl font-semibold">
              Ranked Rescheduling Recommendations ({reschedResult.options.length})
            </h2>
            <Badge tone={reschedResult.feasible ? "emerald" : "rose"}>{reschedResult.message}</Badge>
          </div>

          {reschedResult.options.map((opt) => (
            <GlassCard key={opt.rank} hover className="border-l-4 border-l-[#38BDF8]">
              <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone="sky">Rank #{opt.rank}</Badge>
                    <span className="font-display text-lg font-bold text-[#F8FAFC]">
                      {opt.strategy_label}
                    </span>
                    <Badge tone={opt.ripple_count === 0 ? "emerald" : "amber"}>
                      {opt.ripple_count} Ripple Move(s)
                    </Badge>
                    <Badge tone="violet">Disruption Score: {opt.disruption_score}</Badge>
                  </div>
                  <p className="text-sm text-[#94A3B8] mt-2">{opt.ai_narrative || opt.explanation}</p>
                  <div className="mt-2 flex flex-wrap gap-4 text-xs text-slate-400">
                    <span>Classes Moved: <strong className="text-[#F8FAFC]">{opt.classes_moved}</strong></span>
                    <span>Batches Impacted: <strong className="text-[#F8FAFC]">{opt.batches_affected}</strong></span>
                    <span>Rooms Changed: <strong className="text-[#F8FAFC]">{opt.rooms_changed}</strong></span>
                    <span>Time Slots Shifted: <strong className="text-[#F8FAFC]">{opt.slots_changed}</strong></span>
                  </div>
                </div>

                <div className="flex gap-2 shrink-0">
                  <Button
                    variant="success"
                    size="sm"
                    onClick={() => handleDecision(opt, "APPROVED")}
                    disabled={approveMut.isPending}
                  >
                    <Check className="h-4 w-4" /> Approve & Apply
                  </Button>
                  <Button
                    variant="danger"
                    size="sm"
                    onClick={() => handleDecision(opt, "REJECTED")}
                    disabled={approveMut.isPending}
                  >
                    <X className="h-4 w-4" /> Reject
                  </Button>
                </div>
              </div>

              {/* Before -> After Diff */}
              <div className="mt-4 overflow-x-auto rounded-xl border border-slate-800 bg-[#0B1220]">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-slate-800 text-left text-[#94A3B8]">
                      <th className="p-2.5">Batch</th>
                      <th className="p-2.5">Subject</th>
                      <th className="p-2.5">Type</th>
                      <th className="p-2.5">Original Allocation</th>
                      <th className="p-2.5"></th>
                      <th className="p-2.5">Recommended Allocation</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/70">
                    {opt.changes.map((ch) => (
                      <tr key={ch.entry_id}>
                        <td className="p-2.5 font-semibold">{ch.batch_code}</td>
                        <td className="p-2.5 text-[#38BDF8]">{ch.subject_code}</td>
                        <td className="p-2.5">
                          {ch.is_ripple ? (
                            <Badge tone="amber">RIPPLE MOVE</Badge>
                          ) : (
                            <Badge tone="sky">DIRECT</Badge>
                          )}
                        </td>
                        <td className="p-2.5 text-[#94A3B8]">
                          {ch.from_day_name} Slot {ch.from_slot_index + 1} • {ch.from_room_code}
                        </td>
                        <td className="p-2.5 text-[#38BDF8]">
                          <ArrowRight className="h-3.5 w-3.5" />
                        </td>
                        <td className="p-2.5 font-semibold text-[#22C55E]">
                          {ch.to_day_name} Slot {ch.to_slot_index + 1} • {ch.to_room_code}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </GlassCard>
          ))}
        </div>
      )}

      {/* History & Versions */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <GlassCard>
          <div className="flex items-center gap-2 mb-3">
            <History className="h-4 w-4 text-[#38BDF8]" />
            <h3 className="font-display text-base font-semibold">Rescheduling Decision Log</h3>
          </div>
          {history.length === 0 ? (
            <div className="text-xs text-[#94A3B8] py-4">No dynamic swaps recorded yet.</div>
          ) : (
            <div className="space-y-2.5 max-h-64 overflow-y-auto">
              {history.map((h: any) => (
                <div key={h.id} className="rounded-xl bg-[#0B1220] border border-slate-800 p-3 text-xs">
                  <div className="flex justify-between">
                    <span className="font-semibold text-[#F8FAFC]">{h.trigger_label}</span>
                    <Badge tone={h.status === "APPROVED" ? "emerald" : "rose"}>{h.status}</Badge>
                  </div>
                  <div className="text-[#94A3B8] mt-1">{h.summary}</div>
                </div>
              ))}
            </div>
          )}
        </GlassCard>

        <GlassCard>
          <h3 className="font-display text-base font-semibold mb-3">Timetable Version Snapshots</h3>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {versions.map((v: any) => (
              <div key={v.id} className="rounded-xl bg-[#0B1220] border border-slate-800 p-3 flex items-center justify-between text-xs">
                <div>
                  <span className="font-mono text-[#38BDF8] mr-2">v{v.version_number}</span>
                  <span className="text-[#F8FAFC]">{v.label}</span>
                </div>
                <Badge tone="slate">Saved</Badge>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>
    </motion.div>
  );
}

