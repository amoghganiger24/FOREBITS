import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Building2,
  CalendarCheck2,
  CheckCircle2,
  Clock,
  Cpu,
  GraduationCap,
  Layers,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../services/api";
import { Badge, Button, GlassCard, SectionHeader } from "../components/ui/GlassUI";

export default function DashboardPage() {
  const { data, isLoading } = useQuery({
    queryKey: ["analytics"],
    queryFn: api.getAnalytics,
  });

  if (isLoading || !data) {
    return (
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 animate-pulse">
        {Array.from({ length: 8 }).map((_, i) => (
          <div key={i} className="h-28 rounded-2xl bg-[#151F30]/60" />
        ))}
      </div>
    );
  }

  const { kpis, department_breakdown, room_utilization, recent_activities } = data;
  const deptCodesSummary = department_breakdown.map((d) => d.code).join(", ") || "No departments yet";
  const batchBreakdownSummary =
    department_breakdown
      .filter((d) => d.batches > 0)
      .map((d) => `${d.batches} ${d.code}`)
      .join(" • ") || "No divisions yet";

  const statCards = [
    { label: "Departments", value: kpis.total_departments, sub: deptCodesSummary, icon: Layers, tone: "text-[#38BDF8]" },
    { label: "Student Batches", value: kpis.total_batches, sub: batchBreakdownSummary, icon: GraduationCap, tone: "text-[#8B5CF6]" },
    { label: "Faculty Roster", value: kpis.total_faculty, sub: `Avg ${kpis.avg_faculty_hours}h/wk load`, icon: Users, tone: "text-[#22C55E]" },
    { label: "Rooms & Labs", value: kpis.total_rooms, sub: `${kpis.room_utilization_pct}% avg utilization`, icon: Building2, tone: "text-[#F59E0B]" },
    { label: "Scheduled Slots", value: kpis.total_scheduled_classes, sub: "Weekly lecture + 2h lab blocks", icon: CalendarCheck2, tone: "text-[#38BDF8]" },
    {
      label: "Constraint Clashes",
      value: kpis.constraint_violations,
      sub: kpis.constraint_violations === 0 ? "100% Hard-Constraint Verified" : "Action Required",
      icon: ShieldCheck,
      tone: kpis.constraint_violations === 0 ? "text-[#22C55E]" : "text-[#EF4444]",
    },
    { label: "Quality Score", value: `${kpis.quality_score}%`, sub: `Soft warnings: ${kpis.soft_warnings}`, icon: Sparkles, tone: "text-[#8B5CF6]" },
    { label: "Solver Runtime", value: `${Math.round(kpis.solve_time_ms)} ms`, sub: `Status: ${kpis.solver_status}`, icon: Cpu, tone: "text-[#38BDF8]" },
  ];

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.25 }}
      className="space-y-6"
    >
      <SectionHeader
        title="Institutional Scheduling Command"
        subtitle="Real-time CP-SAT constraint telemetry, multi-department capacity, and conflict-free grid orchestration."
        action={
          <>
            <Link to="/explorer">
              <Button variant="secondary">Open Timetable Grid</Button>
            </Link>
            <Link to="/reschedule">
              <Button variant="primary">
                <Sparkles className="h-4 w-4" />
                Dynamic Swap Assistant
              </Button>
            </Link>
          </>
        }
      />

      {/* Bento KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        {statCards.map((card) => {
          const Icon = card.icon;
          return (
            <GlassCard key={card.label} hover className="flex items-start justify-between">
              <div>
                <div className="text-xs font-medium uppercase tracking-wider text-[#94A3B8]">
                  {card.label}
                </div>
                <div className="mt-2 font-display text-3xl font-bold text-[#F8FAFC]">
                  {card.value}
                </div>
                <div className="mt-1 text-xs text-slate-400">{card.sub}</div>
              </div>
              <div className={`rounded-xl bg-[#0B1220] p-2.5 border border-slate-800 ${card.tone}`}>
                <Icon className="h-5 w-5" />
              </div>
            </GlassCard>
          );
        })}
      </div>

      {/* Bento Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <GlassCard className="lg:col-span-7">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-display text-lg font-semibold">Departmental Teaching Hours</h2>
              <p className="text-xs text-[#94A3B8]">Scheduled weekly lecture vs consecutive laboratory hours</p>
            </div>
            <Badge tone="sky">{kpis.total_departments} Departments</Badge>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={department_breakdown}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="code" stroke="#94A3B8" fontSize={12} />
                <YAxis stroke="#94A3B8" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#101827",
                    borderColor: "#334155",
                    borderRadius: "12px",
                    color: "#F8FAFC",
                  }}
                />
                <Bar dataKey="lecture_hours" name="Lecture Hours" fill="#38BDF8" radius={[6, 6, 0, 0]} />
                <Bar dataKey="lab_hours" name="Lab Hours" fill="#8B5CF6" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard className="lg:col-span-5 flex flex-col">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-display text-lg font-semibold">Top Room & Lab Utilization</h2>
              <p className="text-xs text-[#94A3B8]">Percentage of 35 weekly slots occupied</p>
            </div>
            <Badge tone="violet">{kpis.room_utilization_pct}% Avg</Badge>
          </div>
          <div className="space-y-3 flex-1 overflow-y-auto pr-1 max-h-72">
            {room_utilization.map((room) => (
              <div key={room.id} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-[#F8FAFC]">
                    {room.code}{" "}
                    <span className="text-[11px] text-[#94A3B8]">({room.room_type}, cap {room.capacity})</span>
                  </span>
                  <span className="text-[#38BDF8] font-semibold">{room.utilization_pct}%</span>
                </div>
                <div className="h-2 rounded-full bg-[#0B1220] overflow-hidden border border-slate-800/80">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#38BDF8] to-[#8B5CF6]"
                    style={{ width: `${Math.min(100, room.utilization_pct)}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </GlassCard>
      </div>

      {/* Recent Activities + Engine Status */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <GlassCard className="lg:col-span-8">
          <div className="flex items-center justify-between mb-4">
            <h2 className="font-display text-lg font-semibold">Recent Scheduling Activity</h2>
            <Clock className="h-4 w-4 text-[#94A3B8]" />
          </div>
          <div className="divide-y divide-slate-800/70">
            {recent_activities.map((act) => (
              <div key={act.id} className="py-3 flex items-start justify-between gap-4">
                <div className="flex items-start gap-3">
                  <CheckCircle2
                    className={`h-4 w-4 mt-0.5 shrink-0 ${
                      act.severity === "ERROR"
                        ? "text-[#EF4444]"
                        : act.severity === "WARNING"
                        ? "text-[#F59E0B]"
                        : "text-[#22C55E]"
                    }`}
                  />
                  <div>
                    <div className="text-sm text-[#F8FAFC]">{act.message}</div>
                    <div className="text-[11px] text-[#94A3B8] mt-0.5">
                      {act.category} • {act.action}
                    </div>
                  </div>
                </div>
                <Badge
                  tone={
                    act.severity === "ERROR"
                      ? "rose"
                      : act.severity === "WARNING"
                      ? "amber"
                      : "emerald"
                  }
                >
                  {act.severity}
                </Badge>
              </div>
            ))}
          </div>
        </GlassCard>

        <GlassCard className="lg:col-span-4 flex flex-col justify-between">
          <div>
            <h2 className="font-display text-lg font-semibold">Quick Workflows</h2>
            <p className="text-xs text-[#94A3B8] mt-1">
              Demonstrate core PS03 hackathon evaluation criteria directly from here.
            </p>
            <div className="mt-4 space-y-2.5">
              <Link
                to="/generator"
                className="block rounded-xl bg-[#0B1220] border border-slate-800 p-3.5 hover:border-[#38BDF8]/50 transition"
              >
                <div className="text-sm font-semibold text-[#38BDF8]">1. Re-Solve with CP-SAT Weights</div>
                <div className="text-xs text-[#94A3B8] mt-0.5">
                  Adjust idle gap & fatigue penalties and inspect OPTIMAL / FEASIBLE telemetry.
                </div>
              </Link>
              <Link
                to="/explorer"
                className="block rounded-xl bg-[#0B1220] border border-slate-800 p-3.5 hover:border-[#8B5CF6]/50 transition"
              >
                <div className="text-sm font-semibold text-[#A78BFA]">2. Drag & Drop Violation Test</div>
                <div className="text-xs text-[#94A3B8] mt-0.5">
                  Drag a class onto a busy slot or smaller room to see instant backend clash rejection.
                </div>
              </Link>
              <Link
                to="/reschedule"
                className="block rounded-xl bg-[#0B1220] border border-slate-800 p-3.5 hover:border-[#22C55E]/50 transition"
              >
                <div className="text-sm font-semibold text-[#22C55E]">3. Simulate Outage & Ripple Swap</div>
                <div className="text-xs text-[#94A3B8] mt-0.5">
                  Take any faculty or lab offline and rank minimal-disruption replacement plans.
                </div>
              </Link>
            </div>
          </div>
        </GlassCard>
      </div>
    </motion.div>
  );
}

