import React, { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { DndContext, type DragEndEvent, useDraggable, useDroppable } from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { motion } from "motion/react";
import {
  AlertOctagon,
  Calendar,
  CheckCircle2,
  Download,
  FlaskConical,
  GripVertical,
} from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../services/api";
import type { ScheduleEntry, ValidationReport } from "../types";
import {
  Badge,
  Button,
  GlassCard,
  SectionHeader,
  Select,
  SLOT_TIME_LABELS,
} from "../components/ui/GlassUI";

type ViewMode = "BATCH" | "FACULTY" | "ROOM";

function DraggableClassCard({ entry }: { entry: ScheduleEntry }) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: `entry-${entry.id}`,
    data: { entry },
  });
  const style = {
    transform: CSS.Translate.toString(transform),
    opacity: isDragging ? 0.55 : 1,
    zIndex: isDragging ? 50 : undefined,
  };

  const isLab = entry.session_type === "LAB";
  return (
    <div
      ref={setNodeRef}
      style={style}
      {...listeners}
      {...attributes}
      className={`group rounded-xl border p-2.5 text-xs transition cursor-grab active:cursor-grabbing ${
        isLab
          ? "bg-[#8B5CF6]/15 border-[#8B5CF6]/40 hover:border-[#8B5CF6]"
          : "bg-[#38BDF8]/12 border-[#38BDF8]/30 hover:border-[#38BDF8]"
      }`}
    >
      <div className="flex items-start justify-between gap-1">
        <span className={`font-bold ${isLab ? "text-[#C4B5FD]" : "text-[#38BDF8]"}`}>
          {entry.subject_code}
        </span>
        <div className="flex items-center gap-1">
          {isLab && <FlaskConical className="h-3 w-3 text-[#A78BFA]" />}
          <GripVertical className="h-3 w-3 text-slate-500 group-hover:text-slate-300" />
        </div>
      </div>
      <div className="font-medium text-[#F8FAFC] truncate mt-0.5" title={entry.subject_name}>
        {entry.subject_name}
      </div>
      <div className="mt-1.5 flex items-center justify-between text-[11px] text-[#94A3B8]">
        <span className="font-mono text-slate-300">{entry.room_code}</span>
        <span>{entry.batch_code}</span>
      </div>
      <div className="text-[10px] text-slate-400 truncate mt-0.5">{entry.faculty_name}</div>
    </div>
  );
}

function DroppableCell({
  dayIdx,
  slotIdx,
  children,
}: {
  dayIdx: number;
  slotIdx: number;
  children: React.ReactNode;
}) {
  const { setNodeRef, isOver } = useDroppable({
    id: `cell-${dayIdx}-${slotIdx}`,
    data: { dayIdx, slotIdx },
  });
  return (
    <td
      ref={setNodeRef}
      className={`align-top p-1.5 border border-slate-800/80 min-w-[148px] h-[106px] transition ${
        isOver ? "bg-[#38BDF8]/15 ring-2 ring-[#38BDF8]/60" : "bg-[#0B1220]/60"
      }`}
    >
      <div className="space-y-1.5">{children}</div>
    </td>
  );
}

export default function ExplorerPage() {
  const qc = useQueryClient();
  const [viewMode, setViewMode] = useState<ViewMode>("BATCH");
  const [selectedId, setSelectedId] = useState<number | "">("");
  const [targetRoomOverride, setTargetRoomOverride] = useState<number | "">("");
  const [moveFeedback, setMoveFeedback] = useState<{
    accepted: boolean;
    message: string;
    validation?: ValidationReport;
  } | null>(null);

  const { data: timetable } = useQuery({ queryKey: ["timetable"], queryFn: api.getTimetable });
  const { data: batches = [] } = useQuery({ queryKey: ["batches"], queryFn: api.getBatches });
  const { data: faculty = [] } = useQuery({ queryKey: ["faculty"], queryFn: api.getFaculty });
  const { data: rooms = [] } = useQuery({ queryKey: ["rooms"], queryFn: api.getRooms });

  // Default selected item once loaded (and fall back cleanly if previously selected item was deleted)
  const effectiveId = useMemo(() => {
    if (viewMode === "BATCH") {
      if (selectedId !== "" && batches.some((b) => b.id === Number(selectedId))) return Number(selectedId);
      return batches[0]?.id ?? 0;
    }
    if (viewMode === "FACULTY") {
      if (selectedId !== "" && faculty.some((f) => f.id === Number(selectedId))) return Number(selectedId);
      return faculty[0]?.id ?? 0;
    }
    if (selectedId !== "" && rooms.some((r) => r.id === Number(selectedId))) return Number(selectedId);
    return rooms[0]?.id ?? 0;
  }, [selectedId, viewMode, batches, faculty, rooms]);

  const moveMut = useMutation({
    mutationFn: api.moveEntry,
    onSuccess: (res) => {
      setMoveFeedback({
        accepted: res.accepted,
        message: res.message,
        validation: res.validation,
      });
      if (res.accepted) {
        qc.invalidateQueries({ queryKey: ["timetable"] });
        qc.invalidateQueries({ queryKey: ["analytics"] });
      }
    },
  });

  const filteredEntries = useMemo(() => {
    if (!timetable) return [];
    return timetable.entries.filter((e) => {
      if (viewMode === "BATCH") return e.batch_id === effectiveId;
      if (viewMode === "FACULTY") return e.faculty_id === effectiveId;
      return e.room_id === effectiveId;
    });
  }, [timetable, viewMode, effectiveId]);

  const handleDragEnd = (event: DragEndEvent) => {
    const entry = event.active.data.current?.entry as ScheduleEntry | undefined;
    const drop = event.over?.data.current as { dayIdx: number; slotIdx: number } | undefined;
    if (!entry || !drop) return;
    if (
      entry.day_index === drop.dayIdx &&
      entry.slot_index === drop.slotIdx &&
      targetRoomOverride === ""
    ) {
      return;
    }
    moveMut.mutate({
      entry_id: entry.id,
      target_day_index: drop.dayIdx,
      target_slot_index: drop.slotIdx,
      target_room_id: targetRoomOverride !== "" ? Number(targetRoomOverride) : undefined,
    });
  };

  const exportParams =
    viewMode === "BATCH"
      ? { batch_id: effectiveId }
      : viewMode === "FACULTY"
      ? { faculty_id: effectiveId }
      : { room_id: effectiveId };

  return (
    <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="space-y-5">
      <SectionHeader
        title="Interactive Multi-View Timetable Grid"
        subtitle="Switch between Batch, Faculty, and Room views. Drag and drop any class card to test live backend conflict validation."
        action={
          <>
            <a href={api.exportPdfUrl(exportParams)} target="_blank" rel="noreferrer">
              <Button variant="secondary" size="sm">
                <Download className="h-3.5 w-3.5" /> Export PDF
              </Button>
            </a>
            <a href={api.exportIcsUrl(exportParams)} target="_blank" rel="noreferrer">
              <Button variant="secondary" size="sm">
                <Calendar className="h-3.5 w-3.5" /> Export .ICS
              </Button>
            </a>
          </>
        }
      />

      {/* Filter & Room Override Toolbar */}
      <GlassCard className="flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-2">
          {(["BATCH", "FACULTY", "ROOM"] as ViewMode[]).map((mode) => (
            <Button
              key={mode}
              size="sm"
              variant={viewMode === mode ? "primary" : "secondary"}
              onClick={() => {
                setViewMode(mode);
                setSelectedId("");
              }}
            >
              {mode === "BATCH" ? "Batch / Division View" : mode === "FACULTY" ? "Faculty View" : "Room / Lab View"}
            </Button>
          ))}
        </div>

        <div className="flex flex-col sm:flex-row gap-3 lg:w-[540px]">
          <Select
            value={effectiveId || ""}
            onChange={(e) => setSelectedId(Number(e.target.value))}
          >
            {viewMode === "BATCH" &&
              batches.map((b) => (
                <option key={b.id} value={b.id}>
                  {b.code} — {b.name} ({b.student_count} students)
                </option>
              ))}
            {viewMode === "FACULTY" &&
              faculty.map((f) => (
                <option key={f.id} value={f.id}>
                  {f.employee_id} • {f.name} ({f.department_code})
                </option>
              ))}
            {viewMode === "ROOM" &&
              rooms.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.code} — {r.room_type} (Cap {r.capacity})
                </option>
              ))}
          </Select>

          <Select
            value={targetRoomOverride}
            onChange={(e) => setTargetRoomOverride(e.target.value ? Number(e.target.value) : "")}
            title="Optional target room when dropping a dragged class"
          >
            <option value="">Keep Room on Drop (or select room)</option>
            {rooms.map((r) => (
              <option key={r.id} value={r.id}>
                Move to {r.code} (Cap {r.capacity}, {r.room_type})
              </option>
            ))}
          </Select>
        </div>
      </GlassCard>

      {/* Immediate Conflict Detection Alert */}
      {moveFeedback && (
        <div
          className={`rounded-2xl border p-4 ${
            moveFeedback.accepted
              ? "bg-[#22C55E]/10 border-[#22C55E]/40 text-[#22C55E]"
              : "bg-[#EF4444]/12 border-[#EF4444]/50 text-[#EF4444]"
          }`}
        >
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 font-semibold text-sm">
              {moveFeedback.accepted ? <CheckCircle2 className="h-4 w-4" /> : <AlertOctagon className="h-4 w-4" />}
              {moveFeedback.accepted ? "Manual Edit Validated & Applied" : "Manual Edit Rejected — Hard Constraint Violation"}
            </div>
            <button
              onClick={() => setMoveFeedback(null)}
              className="text-xs underline opacity-80 cursor-pointer"
            >
              Dismiss
            </button>
          </div>
          <div className="mt-1 text-xs text-[#F8FAFC]">{moveFeedback.message}</div>
          {!moveFeedback.accepted && moveFeedback.validation && moveFeedback.validation.conflicts.length > 0 && (
            <ul className="mt-2 space-y-1 text-xs">
              {moveFeedback.validation.conflicts
                .filter((c) => c.severity === "HARD")
                .map((c, idx) => (
                  <li key={idx} className="flex items-center gap-2">
                    <Badge tone="rose">{c.conflict_type}</Badge>
                    <span>{c.message}</span>
                  </li>
                ))}
            </ul>
          )}
        </div>
      )}

      {/* Helpful callout when viewing a newly added Batch/Faculty/Room not yet in the generated timetable */}
      {timetable && effectiveId > 0 && filteredEntries.length === 0 && (
        <div className="rounded-2xl border border-[#38BDF8]/35 bg-[#38BDF8]/10 p-4 text-xs text-[#E2E8F0] flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <span>
            No classes are scheduled yet for this {viewMode.toLowerCase()} in the current timetable. If you just added
            it, assign subjects under{" "}
            <Link to="/data" className="text-[#38BDF8] underline font-medium">
              Data Ingestion → Faculty Mapping
            </Link>{" "}
            and re-run{" "}
            <Link to="/generator" className="text-[#38BDF8] underline font-medium">
              Timetable Generator
            </Link>
            .
          </span>
        </div>
      )}

      {/* Weekly Drag-and-Drop Grid */}
      {timetable ? (
        <GlassCard className="p-3 overflow-x-auto">
          <DndContext onDragEnd={handleDragEnd}>
            <table className="w-full border-collapse">
              <thead>
                <tr>
                  <th className="p-2.5 text-left text-xs font-semibold uppercase tracking-wider text-[#94A3B8] border border-slate-800 bg-[#101827] w-24">
                    Day / Slot
                  </th>
                  {Array.from({ length: timetable.slots_per_day }).map((_, sIdx) => (
                    <th
                      key={sIdx}
                      className="p-2.5 text-center text-xs font-semibold text-[#F8FAFC] border border-slate-800 bg-[#101827]"
                    >
                      <div>Slot {sIdx + 1}</div>
                      <div className="text-[10px] font-normal text-[#94A3B8]">
                        {SLOT_TIME_LABELS[sIdx] || ""}
                      </div>
                      {sIdx === timetable.lunch_after_slot && (
                        <div className="mt-0.5 text-[9px] text-[#F59E0B] uppercase tracking-wider">
                          Lunch After
                        </div>
                      )}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {timetable.working_days.map((dayName, dIdx) => (
                  <tr key={dayName}>
                    <td className="p-3 font-display font-bold text-sm text-[#38BDF8] border border-slate-800 bg-[#101827]/80">
                      {dayName}
                    </td>
                    {Array.from({ length: timetable.slots_per_day }).map((_, sIdx) => {
                      const cellEntries = filteredEntries.filter(
                        (e) => e.day_index === dIdx && e.slot_index === sIdx
                      );
                      return (
                        <DroppableCell key={sIdx} dayIdx={dIdx} slotIdx={sIdx}>
                          {cellEntries.map((entry) => (
                            <DraggableClassCard key={entry.id} entry={entry} />
                          ))}
                        </DroppableCell>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </DndContext>
        </GlassCard>
      ) : (
        <GlassCard className="py-12 text-center text-sm text-[#94A3B8]">
          No active timetable found. Generate one in Timetable Generator.
        </GlassCard>
      )}
    </motion.div>
  );
}

