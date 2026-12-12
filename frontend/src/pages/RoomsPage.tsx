import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { AlertCircle, Building2, CheckCircle2, FlaskConical, Plus, Power, Trash2, Users } from "lucide-react";
import { api } from "../services/api";
import { Badge, Button, GlassCard, Input, SectionHeader, Select } from "../components/ui/GlassUI";

export default function RoomsPage() {
  const qc = useQueryClient();
  const [filterType, setFilterType] = useState<"ALL" | "CLASSROOM" | "LAB">("ALL");
  const [showAdd, setShowAdd] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<{ ok: boolean; msg: string } | null>(null);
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
    onSuccess: () => qc.invalidateQueries({ refetchType: "all" }),
  });

  const createMut = useMutation({
    mutationFn: api.createRoom,
    onSuccess: async (created) => {
      setShowAdd(false);
      setFormError(null);
      if (filterType !== "ALL" && filterType !== created.room_type) {
        setFilterType("ALL");
      }
      setForm({ code: "", name: "", building: "Academic Block A", room_type: "CLASSROOM", lab_domain: "", capacity: 65 });
      await qc.invalidateQueries({ refetchType: "all" });
      setFeedback({ ok: true, msg: `Saved ${created.room_type.toLowerCase()} "${created.code}" (${created.name}) to database.` });
    },
    onError: (err: Error) => {
      setFormError(err.message);
    },
  });

  const deleteMut = useMutation({
    mutationFn: api.deleteRoom,
    onSuccess: async () => {
      await qc.invalidateQueries({ refetchType: "all" });
      setFeedback({ ok: true, msg: "Deleted room from database." });
    },
    onError: (err: Error) => {
      setFeedback({ ok: false, msg: err.message });
    },
  });

  const handleCreate = () => {
    const code = form.code.trim();
    const name = form.name.trim();
    if (code.length < 2) {
      setFormError("Room code must be at least 2 characters (e.g. LH-305 or CSE-LAB-4).");
      return;
    }
    if (name.length < 2) {
      setFormError("Room name must be at least 2 characters.");
      return;
    }
    if (!form.capacity || Number(form.capacity) < 1) {
      setFormError("Seating capacity must be at least 1.");
      return;
    }
    setFormError(null);
    createMut.mutate({
      code,
      name,
      building: form.building.trim() || "Academic Block A",
      room_type: form.room_type,
      lab_domain: form.room_type === "LAB" ? form.lab_domain.trim() || "GENERAL" : undefined,
      capacity: Number(form.capacity),
    });
  };

  const visible = rooms.filter((r) => filterType === "ALL" || r.room_type === filterType);

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-6">
      <SectionHeader
        title="Classroom & Laboratory Infrastructure"
        subtitle="Manage room capacities, specialized lab domains, and operational availability status."
        action={
          <Button
            onClick={() => {
              setFormError(null);
              setShowAdd((v) => !v);
            }}
          >
            <Plus className="h-4 w-4" /> Add Room / Lab
          </Button>
        }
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
              min={1}
              max={500}
              placeholder="Seating Capacity"
              value={form.capacity}
              onChange={(e) => setForm((p) => ({ ...p, capacity: Number(e.target.value) }))}
            />
          </div>
          {formError && <div className="mt-3 text-xs text-[#EF4444]">{formError}</div>}
          <div className="mt-3 flex gap-2">
            <Button onClick={handleCreate} disabled={createMut.isPending}>
              {createMut.isPending ? "Saving..." : "Save Room"}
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
            {t === "ALL"
              ? `All (${rooms.length})`
              : t === "CLASSROOM"
              ? `Classrooms (${rooms.filter((r) => r.room_type === "CLASSROOM").length})`
              : `Laboratories (${rooms.filter((r) => r.room_type === "LAB").length})`}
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

            <div className="mt-4 pt-3 border-t border-slate-800/80 flex justify-between items-center gap-2">
              <span className="text-[11px] text-slate-400">{room.room_type}</span>
              <div className="flex items-center gap-2">
                <Button
                  size="sm"
                  variant={room.is_available ? "danger" : "success"}
                  onClick={() => statusMut.mutate({ id: room.id, is_available: !room.is_available })}
                >
                  <Power className="h-3 w-3" />
                  {room.is_available ? "Take Offline" : "Restore Online"}
                </Button>
                <button
                  type="button"
                  onClick={() => deleteMut.mutate(room.id)}
                  className="text-slate-500 hover:text-[#EF4444] p-1 cursor-pointer"
                  title="Delete room"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            </div>
          </GlassCard>
        ))}
      </div>
    </motion.div>
  );
}

