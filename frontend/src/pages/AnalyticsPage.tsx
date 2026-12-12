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
import { Calendar, Download, FileText } from "lucide-react";
import { api } from "../services/api";
import { Badge, Button, GlassCard, SectionHeader } from "../components/ui/GlassUI";

export default function AnalyticsPage() {
  const { data } = useQuery({ queryKey: ["analytics"], queryFn: api.getAnalytics });

  if (!data) {
    return <div className="text-sm text-[#94A3B8]">Loading institutional analytics...</div>;
  }

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <SectionHeader
        title="Institutional Analytics & Export Hub"
        subtitle="Evaluate faculty workload balance, room utilization efficiency, and export printable PDF or calendar (.ics) schedules."
        action={
          <>
            <a href={api.exportPdfUrl()} target="_blank" rel="noreferrer">
              <Button variant="primary">
                <Download className="h-4 w-4" /> Download Master PDF
              </Button>
            </a>
            <a href={api.exportIcsUrl()} target="_blank" rel="noreferrer">
              <Button variant="secondary">
                <Calendar className="h-4 w-4" /> Download Master .ICS
              </Button>
            </a>
          </>
        }
      />

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <GlassCard>
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-display text-lg font-semibold">Faculty Weekly Workload Balance</h2>
              <p className="text-xs text-[#94A3B8]">Assigned teaching hours vs max weekly threshold</p>
            </div>
            <Badge tone="sky">Avg {data.kpis.avg_faculty_hours}h / wk</Badge>
          </div>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.faculty_workload.slice(0, 16)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="employee_id" stroke="#94A3B8" fontSize={10} angle={-25} textAnchor="end" height={50} />
                <YAxis stroke="#94A3B8" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#101827",
                    borderColor: "#334155",
                    borderRadius: "12px",
                    color: "#F8FAFC",
                  }}
                />
                <Bar dataKey="assigned_hours" name="Assigned Hours" fill="#38BDF8" radius={[4, 4, 0, 0]} />
                <Bar dataKey="max_weekly_hours" name="Max Limit" fill="#334155" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>

        <GlassCard>
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="font-display text-lg font-semibold">Classroom & Lab Utilization (%)</h2>
              <p className="text-xs text-[#94A3B8]">Room occupancy across 35 weekly time slots</p>
            </div>
            <Badge tone="violet">{data.kpis.room_utilization_pct}% Overall</Badge>
          </div>
          <div className="h-80">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.room_utilization.slice(0, 14)}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="code" stroke="#94A3B8" fontSize={10} angle={-25} textAnchor="end" height={50} />
                <YAxis stroke="#94A3B8" fontSize={12} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#101827",
                    borderColor: "#334155",
                    borderRadius: "12px",
                    color: "#F8FAFC",
                  }}
                />
                <Bar dataKey="utilization_pct" name="Utilization %" fill="#8B5CF6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </GlassCard>
      </div>

      <GlassCard>
        <div className="flex items-center gap-2 mb-4">
          <FileText className="h-5 w-5 text-[#22C55E]" />
          <h2 className="font-display text-lg font-semibold">Departmental Scheduling Summary</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-800 text-left text-xs uppercase text-[#94A3B8]">
                <th className="py-2.5 pr-4">Department</th>
                <th className="py-2.5 pr-4">Divisions</th>
                <th className="py-2.5 pr-4">Faculty</th>
                <th className="py-2.5 pr-4">Subjects</th>
                <th className="py-2.5 pr-4">Lecture Hrs</th>
                <th className="py-2.5 pr-4">Lab Hrs</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {data.department_breakdown.map((d) => (
                <tr key={d.code}>
                  <td className="py-2.5 pr-4 font-semibold text-[#38BDF8]">
                    {d.code} <span className="text-[#94A3B8] font-normal">— {d.name}</span>
                  </td>
                  <td className="py-2.5 pr-4">{d.batches}</td>
                  <td className="py-2.5 pr-4">{d.faculty}</td>
                  <td className="py-2.5 pr-4">{d.subjects}</td>
                  <td className="py-2.5 pr-4">{d.lecture_hours}h</td>
                  <td className="py-2.5 pr-4">{d.lab_hours}h</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </GlassCard>
    </motion.div>
  );
}

