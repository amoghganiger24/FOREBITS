import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { Building2, FlaskConical, Plus, Power, Users } from "lucide-react";
import { api } from "../services/api";
import { Badge, Button, GlassCard, Input, SectionHeader, Select } from "../components/ui/GlassUI";

export default function RoomsPage() {
  const qc = useQueryClient();
  const [filterType, setFilterType] = useState<"ALL" | "CLASSROOM" | "LAB">("ALL");
  const [showAdd, setShowAdd] = useState(false);
  const [form, setForm] = useState({
    code: "",
    name: "",
    building: "Academic Block A",
    room_type: "CLASSROOM" as "CLASSROOM" | "LAB",
    lab_domain: "",
    capacity: 65,
  });

  const { data: rooms = [] } = useQuery({ queryKey: ["rooms"], queryFn: api.getRooms });

  const statusMut = useMutation({
    mutationFn: ({ id, is_available }: { id: number; is_available: boolean }) =>
      api.updateRoomStatus(id, is_available),
    onSuccess: () => qc.invalidateQueries(),
  });

  const createMut = useMutation({
    mutationFn: api.createRoom,
    onSuccess: () => {
      setShowAdd(false);
      setForm({ code: "", name: "", building: "Academic Block A", room_type: "CLASSROOM", lab_domain: "", capacity: 65 });
      qc.invalidateQueries();
    },
  });

  const visible = rooms.filter((r) => filterType === "ALL" || r.room_type === filterType);

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <SectionHeader
        title="Classroom & Laboratory Infrastructure"
        subtitle="Manage room capacities, specialized lab domains, and operational availability status."
        action={
          <Button onClick={() => setShowAdd((v) => !v)}>
            <Plus className="h-4 w-4" /> Add Room / Lab
          </Button>
        }
      />

      {showAdd && (
        <GlassCard>
          <h2 className="font-display text-lg font-semibold mb-3">Register Room or Laboratory</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <Input
              placeholder="Code (e.g. LH-305 or CSE-LAB-4)"
              value={form.code}
              onChange={(e) => setForm((p) => ({ ...p, code: e.target.value }))}
            />
            <Input
              placeholder="Room Name"
              value={form.name}
              onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
            />
            <Input
              placeholder="Building"
              value={form.building}
              onChange={(e) => setForm((p) => ({ ...p, building: e.target.value }))}
            />
            <Select
              value={form.room_type}
              onChange={(e) => setForm((p) => ({ ...p, room_type: e.target.value as "CLASSROOM" | "LAB" }))}
            >
              <option value="CLASSROOM">CLASSROOM</option>
              <option value="LAB">LAB</option>
            </Select>
            <Input
              placeholder="Lab Domain (if LAB: CSE, ECE, GENERAL...)"
              value={form.lab_domain}
              onChange={(e) => setForm((p) => ({ ...p, lab_domain: e.target.value }))}
            />
            <Input
              type="number"
              placeholder="Seating Capacity"
              value={form.capacity}
              onChange={(e) => setForm((p) => ({ ...p, capacity: Number(e.target.value) }))}
            />
          </div>
          <div className="mt-3 flex gap-2">
            <Button
              onClick={() =>
                createMut.mutate({
                  ...form,
                  lab_domain: form.room_type === "LAB" ? form.lab_domain || "GENERAL" : undefined,
                })
              }
            >
              Save Room
            </Button>
            <Button variant="ghost" onClick={() => setShowAdd(false)}>
              Cancel
            </Button>
          </div>
        </GlassCard>
      )}

      <div className="flex gap-2">
        {(["ALL", "CLASSROOM", "LAB"] as const).map((t) => (
          <Button key={t} size="sm" variant={filterType === t ? "primary" : "secondary"} onClick={() => setFilterType(t)}>
            {t === "ALL" ? `All (${rooms.length})` : t === "CLASSROOM" ? "Classrooms" : "Laboratories"}
          </Button>
        ))}
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
        {visible.map((room) => (
          <GlassCard key={room.id} hover>
            <div className="flex items-start justify-between">
              <div className="flex items-center gap-2.5">
                <div
                  className={`p-2 rounded-xl border ${
                    room.room_type === "LAB"
                      ? "bg-[#8B5CF6]/15 border-[#8B5CF6]/30 text-[#A78BFA]"
                      : "bg-[#38BDF8]/15 border-[#38BDF8]/30 text-[#38BDF8]"
                  }`}
                >
                  {room.room_type === "LAB" ? <FlaskConical className="h-4 w-4" /> : <Building2 className="h-4 w-4" />}
                </div>
                <div>
                  <div className="font-display font-bold text-[#F8FAFC]">{room.code}</div>
                  <div className="text-[11px] text-[#94A3B8]">{room.building}</div>
                </div>
              </div>
              <Badge tone={room.is_available ? "emerald" : "rose"}>
                {room.is_available ? "Online" : "Outage"}
              </Badge>
            </div>

            <div className="mt-3 text-sm text-[#F8FAFC] font-medium truncate">{room.name}</div>

            <div className="mt-3 flex items-center justify-between text-xs text-[#94A3B8]">
              <span className="inline-flex items-center gap-1">
                <Users className="h-3.5 w-3.5 text-[#38BDF8]" /> Cap: {room.capacity}
              </span>
              {room.lab_domain && <Badge tone="violet">{room.lab_domain}</Badge>}
            </div>

            <div className="mt-4 pt-3 border-t border-slate-800/80 flex justify-between items-center">
              <span className="text-[11px] text-slate-400">{room.room_type}</span>
              <Button
                size="sm"
                variant={room.is_available ? "danger" : "success"}
                onClick={() => statusMut.mutate({ id: room.id, is_available: !room.is_available })}
              >
                <Power className="h-3 w-3" />
                {room.is_available ? "Take Offline" : "Restore Online"}
              </Button>
            </div>
          </GlassCard>
        ))}
      </div>
    </motion.div>
  );
}

