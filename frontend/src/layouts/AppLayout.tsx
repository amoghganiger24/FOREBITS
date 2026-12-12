import React from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Building2,
  CalendarClock,
  Cpu,
  Database,
  LayoutDashboard,
  RefreshCw,
  ShieldAlert,
  Sparkles,
  Users,
} from "lucide-react";
import { api } from "../services/api";
import { Badge, Button, cn } from "../components/ui/GlassUI";

const NAV_GROUPS = [
  {
    label: "Command",
    items: [{ to: "/", label: "Dashboard", icon: LayoutDashboard }],
  },
  {
    label: "Institutional Data",
    items: [
      { to: "/data", label: "Data Ingestion", icon: Database },
      { to: "/faculty", label: "Faculty Roster", icon: Users },
      { to: "/rooms", label: "Rooms & Labs", icon: Building2 },
    ],
  },
  {
    label: "CP-SAT Engine",
    items: [
      { to: "/generator", label: "Timetable Generator", icon: Cpu },
      { to: "/explorer", label: "Timetable Explorer", icon: CalendarClock },
    ],
  },
  {
    label: "Conflict & Swap Ops",
    items: [
      { to: "/conflicts", label: "Conflict Centre", icon: ShieldAlert },
      { to: "/reschedule", label: "Swap Assistant", icon: Sparkles },
      { to: "/analytics", label: "Analytics & Reports", icon: BarChart3 },
    ],
  },
];

export default function AppLayout() {
  const queryClient = useQueryClient();
  const { data: analytics } = useQuery({
    queryKey: ["analytics"],
    queryFn: api.getAnalytics,
    refetchInterval: 15000,
  });
  const { data: health } = useQuery({
    queryKey: ["health"],
    queryFn: api.getHealth,
    refetchInterval: 30000,
  });

  const resetMutation = useMutation({
    mutationFn: api.resetSeed,
    onSuccess: () => {
      queryClient.invalidateQueries();
    },
  });

  const kpis = analytics?.kpis;
  const statusTone =
    kpis?.solver_status === "OPTIMAL"
      ? "emerald"
      : kpis?.solver_status === "FEASIBLE"
      ? "sky"
      : kpis?.solver_status === "INFEASIBLE"
      ? "rose"
      : "amber";

  return (
    <div className="flex min-h-screen bg-[#080D18] text-[#F8FAFC]">
      {/* Sidebar */}
      <aside className="hidden lg:flex w-68 shrink-0 flex-col border-r border-slate-800/80 bg-[#101827]/95 backdrop-blur-xl">
        <div className="flex items-center gap-3 px-6 py-5 border-b border-slate-800/80">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#38BDF8] to-[#8B5CF6] text-[#080D18] font-bold shadow-[0_0_24px_-4px_rgba(56,189,248,0.65)]">
            NX
          </div>
          <div>
            <div className="font-display text-lg font-bold tracking-wider text-[#F8FAFC]">NEXUS</div>
            <div className="text-[11px] text-[#94A3B8]">Scheduling Intelligence</div>
          </div>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
          {NAV_GROUPS.map((group) => (
            <div key={group.label}>
              <div className="px-3 mb-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
                {group.label}
              </div>
              <div className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === "/"}
                      className={({ isActive }) =>
                        cn(
                          "flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition-all",
                          isActive
                            ? "bg-[#38BDF8]/15 text-[#38BDF8] border border-[#38BDF8]/30 shadow-[0_0_20px_-8px_rgba(56,189,248,0.6)]"
                            : "text-[#94A3B8] hover:text-[#F8FAFC] hover:bg-slate-800/40 border border-transparent"
                        )
                      }
                    >
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{item.label}</span>
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="p-4 border-t border-slate-800/80 space-y-3">
          <div className="rounded-xl bg-[#0B1220] border border-slate-800 p-3 space-y-2">
            <div className="flex items-center justify-between text-xs">
              <span className="text-[#94A3B8]">OR-Tools CP-SAT</span>
              <Badge tone={statusTone}>{kpis?.solver_status || "READY"}</Badge>
            </div>
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Database</span>
              <Badge tone={health?.database?.connected ? "emerald" : "rose"}>
                {health?.database?.connected
                  ? `${health.database.dialect.toUpperCase()} Live`
                  : "Offline"}
              </Badge>
            </div>
            <div className="flex items-center justify-between text-xs text-slate-400">
              <span>Quality Score</span>
              <span className="font-semibold text-[#F8FAFC]">{kpis?.quality_score ?? 0}%</span>
            </div>
          </div>
          <Button
            variant="secondary"
            size="sm"
            className="w-full"
            onClick={() => resetMutation.mutate()}
            disabled={resetMutation.isPending}
          >
            <RefreshCw className={cn("h-3.5 w-3.5", resetMutation.isPending && "animate-spin")} />
            {resetMutation.isPending ? "Re-seeding..." : "Reset Demo Dataset"}
          </Button>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Topbar */}
        <header className="sticky top-0 z-30 flex items-center justify-between gap-4 border-b border-slate-800/80 bg-[#080D18]/85 px-6 py-3.5 backdrop-blur-xl">
          <div className="flex items-center gap-3">
            <div className="lg:hidden font-display font-bold text-[#38BDF8]">NEXUS</div>
            <div className="hidden sm:flex items-center gap-2 text-xs text-[#94A3B8]">
              <Activity className="h-3.5 w-3.5 text-[#22C55E]" />
              <span>Beyond Timetables. Intelligent Institutional Scheduling.</span>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            {kpis && kpis.constraint_violations > 0 ? (
              <Badge tone="rose">
                <AlertTriangle className="h-3 w-3" />
                {kpis.constraint_violations} Hard Clashes
              </Badge>
            ) : (
              <Badge tone="emerald">0 Hard Clashes</Badge>
            )}
            {kpis && kpis.active_outages > 0 && (
              <Badge tone="amber">{kpis.active_outages} Active Outage(s)</Badge>
            )}
            <Badge tone="violet">
              {kpis?.total_batches ?? 16} Divisions • {kpis?.total_departments ?? 6} Depts
            </Badge>
          </div>
        </header>

        {/* Mobile Nav */}
        <div className="flex lg:hidden overflow-x-auto gap-2 px-4 py-2 border-b border-slate-800 bg-[#101827]">
          {NAV_GROUPS.flatMap((g) => g.items).map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                cn(
                  "shrink-0 rounded-lg px-3 py-1.5 text-xs font-medium",
                  isActive ? "bg-[#38BDF8]/20 text-[#38BDF8]" : "text-[#94A3B8]"
                )
              }
            >
              {item.label}
            </NavLink>
          ))}
        </div>

        <main className="flex-1 p-5 sm:p-7 max-w-[1600px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

