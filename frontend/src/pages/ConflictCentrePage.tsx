import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { AlertTriangle, CheckCircle2, RefreshCw, ShieldAlert, Trash2 } from "lucide-react";
import { api } from "../services/api";
import { Badge, Button, GlassCard, SectionHeader } from "../components/ui/GlassUI";

export default function ConflictCentrePage() {
  const qc = useQueryClient();

  const { data: report, refetch, isFetching } = useQuery({
    queryKey: ["validate-active"],
    queryFn: () => api.validateMove(),
  });
  const { data: outages = [] } = useQuery({ queryKey: ["outages"], queryFn: api.getOutages });

  const clearOutageMut = useMutation({
    mutationFn: api.clearOutage,
    onSuccess: () => qc.invalidateQueries(),
  });

  const hardConflicts = report?.conflicts.filter((c) => c.severity === "HARD") || [];
  const softWarnings = report?.conflicts.filter((c) => c.severity === "SOFT") || [];

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <SectionHeader
        title="Conflict & Integrity Centre"
        subtitle="Independent constraint verification across all active schedule entries, resource outages, and soft fatigue warnings."
        action={
          <Button variant="secondary" onClick={() => refetch()} disabled={isFetching}>
            <RefreshCw className={`h-4 w-4 ${isFetching ? "animate-spin" : ""}`} />
            Re-Run Constraint Audit
          </Button>
        }
      />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <GlassCard>
          <div className="text-xs uppercase text-[#94A3B8]">Audit Status</div>
          <div className="mt-2 flex items-center gap-2">
            {report?.valid ? (
              <>
                <CheckCircle2 className="h-6 w-6 text-[#22C55E]" />
                <span className="font-display text-2xl font-bold text-[#22C55E]">ZERO CLASHES</span>
              </>
            ) : (
              <>
                <ShieldAlert className="h-6 w-6 text-[#EF4444]" />
                <span className="font-display text-2xl font-bold text-[#EF4444]">
                  {hardConflicts.length} VIOLATIONS
                </span>
              </>
            )}
          </div>
          <div className="text-xs text-slate-400 mt-1">
            {report?.checked_entries ?? 0} class entries audited
          </div>
        </GlassCard>

        <GlassCard>
          <div className="text-xs uppercase text-[#94A3B8]">Soft Fatigue Warnings</div>
          <div className="mt-2 font-display text-3xl font-bold text-[#F59E0B]">
            {softWarnings.length}
          </div>
          <div className="text-xs text-slate-400 mt-1">3+ consecutive faculty teaching slots</div>
        </GlassCard>

        <GlassCard>
          <div className="text-xs uppercase text-[#94A3B8]">Active Resource Outages</div>
          <div className="mt-2 font-display text-3xl font-bold text-[#38BDF8]">{outages.length}</div>
          <div className="text-xs text-slate-400 mt-1">Faculty or rooms marked offline via swaps</div>
        </GlassCard>
      </div>

      {/* Active Outages */}
      <GlassCard>
        <h2 className="font-display text-lg font-semibold mb-3">Active Resource Outages</h2>
        {outages.length === 0 ? (
          <div className="text-sm text-[#94A3B8] py-4">
            All faculty and classrooms/labs are currently online. Use Swap Assistant to simulate an outage.
          </div>
        ) : (
          <div className="space-y-2.5">
            {outages.map((o: any) => (
              <div
                key={o.id}
                className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-xl bg-[#0B1220] border border-slate-800 p-3.5"
              >
                <div>
                  <div className="flex items-center gap-2">
                    <Badge tone="amber">{o.resource_type}</Badge>
                    <span className="font-semibold text-sm">{o.resource_label}</span>
                  </div>
                  <div className="text-xs text-[#94A3B8] mt-1">
                    Reason: {o.reason} • Scope:{" "}
                    {o.day_index === null ? "Entire Week" : `Day ${o.day_index + 1}`}{" "}
                    {o.slot_index !== null ? `Slot ${o.slot_index + 1}` : ""}
                  </div>
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => clearOutageMut.mutate(o.id)}
                >
                  <Trash2 className="h-3.5 w-3.5" /> Restore Online
                </Button>
              </div>
            ))}
          </div>
        )}
      </GlassCard>

      {/* Conflicts List */}
      <GlassCard>
        <h2 className="font-display text-lg font-semibold mb-3">Detected Violations & Warnings</h2>
        {report && report.conflicts.length === 0 ? (
          <div className="flex items-center gap-2 text-sm text-[#22C55E] py-4">
            <CheckCircle2 className="h-4 w-4" />
            All hard and soft constraints passed cleanly!
          </div>
        ) : (
          <div className="space-y-2.5">
            {report?.conflicts.map((c, idx) => (
              <div
                key={idx}
                className={`rounded-xl border p-3.5 flex items-start justify-between gap-3 ${
                  c.severity === "HARD"
                    ? "bg-[#EF4444]/10 border-[#EF4444]/40"
                    : "bg-[#F59E0B]/10 border-[#F59E0B]/30"
                }`}
              >
                <div className="flex items-start gap-2.5">
                  <AlertTriangle
                    className={`h-4 w-4 mt-0.5 shrink-0 ${
                      c.severity === "HARD" ? "text-[#EF4444]" : "text-[#F59E0B]"
                    }`}
                  />
                  <div>
                    <div className="text-sm font-medium text-[#F8FAFC]">{c.message}</div>
                    <div className="text-xs text-[#94A3B8] mt-0.5">{c.conflict_type}</div>
                  </div>
                </div>
                <Badge tone={c.severity === "HARD" ? "rose" : "amber"}>{c.severity}</Badge>
              </div>
            ))}
          </div>
        )}
      </GlassCard>
    </motion.div>
  );
}

