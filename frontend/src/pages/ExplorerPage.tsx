import React, { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  DndContext,
  DragOverlay,
  PointerSensor,
  pointerWithin,
  type DragEndEvent,
  type DragStartEvent,
  useDraggable,
  useDroppable,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import { CSS } from "@dnd-kit/utilities";
import { motion } from "motion/react";
import {
  AlertOctagon,
  ArrowLeftRight,
  Calendar,
  CheckCircle2,
  Download,
  FlaskConical,
  GripVertical,
  X,
} from "lucide-react";
import { Link } from "react-router-dom";
import { api } from "../services/api";
import type { ManualMoveResponse, ScheduleEntry, ValidationReport } from "../types";
import {
  Badge,
  Button,
  GlassCard,
  SectionHeader,
  Select,
  SLOT_TIME_LABELS,
} from "../components/ui/GlassUI";

type ViewMode = "BATCH" | "FACULTY" | "ROOM";

function isSameBlock(a: ScheduleEntry, b: ScheduleEntry): boolean {
  if (a.id === b.id) return true;
  if (a.session_type === "LAB" && a.lab_group_id && a.lab_group_id === b.lab_group_id) return true;
  return false;
}

function ClassCardVisual({
  entry,
  isSelectedForSwap = false,
  isValidSwapTarget = false,
  isInvalidSwapTarget = false,
  onSelectSwap,
  isOverlay = false,
}: {
  entry: ScheduleEntry;
  isSelectedForSwap?: boolean;
  isValidSwapTarget?: boolean;
  isInvalidSwapTarget?: boolean;
  onSelectSwap?: (entry: ScheduleEntry) => void;
  isOverlay?: boolean;
}) {
  const isLab = entry.session_type === "LAB";
  return (
    <div
      className={`group rounded-xl border p-2.5 text-xs transition select-none ${
        isOverlay
          ? "shadow-2xl scale-[1.03] ring-2 ring-[#38BDF8] bg-[#101827] border-[#38BDF8]"
          : isSelectedForSwap
          ? "bg-[#38BDF8]/25 border-[#38BDF8] ring-2 ring-[#38BDF8]/70"
          : isValidSwapTarget
          ? "bg-[#22C55E]/15 border-[#22C55E]/80 ring-1 ring-[#22C55E]/50 hover:bg-[#22C55E]/25 cursor-pointer"
          : isInvalidSwapTarget
          ? "opacity-40 bg-slate-900/60 border-slate-800"
          : isLab
          ? "bg-[#8B5CF6]/15 border-[#8B5CF6]/40 hover:border-[#8B5CF6]"
          : "bg-[#38BDF8]/12 border-[#38BDF8]/30 hover:border-[#38BDF8]"
      }`}
    >
      <div className="flex items-start justify-between gap-1">
        <div className="flex items-center gap-1.5 min-w-0">
          <span className={`font-bold ${isLab ? "text-[#C4B5FD]" : "text-[#38BDF8]"}`}>
            {entry.subject_code}
          </span>
          {isValidSwapTarget && !isOverlay && (
            <span className="rounded bg-[#22C55E]/25 px-1 py-0.5 text-[9px] font-semibold text-[#22C55E]">
              ✓ Swap
            </span>
          )}
        </div>
        <div className="flex items-center gap-1">
          {isLab && <FlaskConical className="h-3 w-3 text-[#A78BFA]" />}
          {onSelectSwap && !isOverlay && (
            <button
              type="button"
              onPointerDown={(e) => e.stopPropagation()}
              onClick={(e) => {
                e.stopPropagation();
                onSelectSwap(entry);
              }}
              title={
                isSelectedForSwap
                  ? "Cancel swap selection"
                  : isValidSwapTarget
                  ? `Valid clash-free swap with ${entry.subject_code}`
                  : `Click to swap ${entry.subject_code} with another class`
              }
              className={`rounded p-0.5 transition cursor-pointer ${
                isSelectedForSwap
                  ? "bg-[#38BDF8] text-[#080D18]"
                  : isValidSwapTarget
                  ? "bg-[#22C55E]/30 text-[#22C55E]"
                  : "text-slate-400 hover:text-[#38BDF8] hover:bg-slate-800/80"
              }`}
            >
              <ArrowLeftRight className="h-3 w-3" />
            </button>
          )}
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

function DraggableClassCard({
  entry,
  activeHighlightEntry,
  swapSource,
  validSwapIds,
  onCardSwapClick,
}: {
  entry: ScheduleEntry;
  activeHighlightEntry: ScheduleEntry | null;
  swapSource: ScheduleEntry | null;
  validSwapIds: Set<number> | null;
  onCardSwapClick: (entry: ScheduleEntry) => void;
}) {
  const { attributes, listeners, setNodeRef, transform, isDragging } = useDraggable({
    id: `entry-${entry.id}`,
    data: { entry },
  });

  const isSelected = activeHighlightEntry ? isSameBlock(activeHighlightEntry, entry) : false;
  const isValidSwapTarget = Boolean(activeHighlightEntry && !isSelected && validSwapIds?.has(entry.id));
  const isInvalidSwapTarget = Boolean(activeHighlightEntry && !isSelected && validSwapIds && !validSwapIds.has(entry.id));

  const style = {
    transform: isDragging ? undefined : CSS.Translate.toString(transform),
    opacity: isDragging ? 0.3 : 1,
  };

  return (
    <div
      ref={setNodeRef}
      style={style}
      {...listeners}
      {...attributes}
      onClick={() => {
        if (swapSource) {
          onCardSwapClick(entry);
        }
      }}
      className="cursor-grab active:cursor-grabbing touch-none"
    >
      <ClassCardVisual
        entry={entry}
        isSelectedForSwap={isSelected}
        isValidSwapTarget={isValidSwapTarget}
        isInvalidSwapTarget={isInvalidSwapTarget}
        onSelectSwap={onCardSwapClick}
      />
    </div>
  );
}

function DroppableCell({
  dayIdx,
  slotIdx,
  cellEntries,
  activeDragEntry,
  activeHighlightEntry,
  swapSource,
  validSwapIds,
  validMoveKeys,
  onEmptyCellClick,
  children,
}: {
  dayIdx: number;
  slotIdx: number;
  cellEntries: ScheduleEntry[];
  activeDragEntry: ScheduleEntry | null;
  activeHighlightEntry: ScheduleEntry | null;
  swapSource: ScheduleEntry | null;
  validSwapIds: Set<number> | null;
  validMoveKeys: Set<string> | null;
  onEmptyCellClick: (dayIdx: number, slotIdx: number) => void;
  children: React.ReactNode;
}) {
  const { setNodeRef, isOver } = useDroppable({
    id: `cell-${dayIdx}-${slotIdx}`,
    data: { dayIdx, slotIdx, entries: cellEntries },
  });

  const swapCandidate =
    activeDragEntry && cellEntries.find((ce) => !isSameBlock(ce, activeDragEntry));
  const isSwapDrop = Boolean(isOver && swapCandidate);
  const isSwapDropValid = Boolean(swapCandidate && validSwapIds?.has(swapCandidate.id));
  const isMoveDrop = Boolean(isOver && activeDragEntry && !swapCandidate && cellEntries.length === 0);
  const isValidEmptySlot = Boolean(
    activeHighlightEntry && cellEntries.length === 0 && validMoveKeys?.has(`${dayIdx}-${slotIdx}`)
  );
  const canClickMoveHere = Boolean(swapSource && cellEntries.length === 0);

  return (
    <td
      ref={setNodeRef}
      onClick={() => {
        if (canClickMoveHere) {
          onEmptyCellClick(dayIdx, slotIdx);
        }
      }}
      className={`align-top p-1.5 border border-slate-800/80 min-w-[152px] h-[110px] transition relative ${
        isSwapDrop
          ? isSwapDropValid || !validSwapIds
            ? "bg-[#22C55E]/20 ring-2 ring-inset ring-[#22C55E]"
            : "bg-[#EF4444]/15 ring-2 ring-inset ring-[#EF4444]"
          : isMoveDrop
          ? "bg-[#38BDF8]/18 ring-2 ring-inset ring-[#38BDF8]"
          : isValidEmptySlot
          ? "bg-[#38BDF8]/8 ring-1 ring-inset ring-[#38BDF8]/40 hover:bg-[#38BDF8]/15 cursor-pointer"
          : canClickMoveHere
          ? "bg-[#0B1220]/60 hover:bg-slate-800/40 cursor-pointer"
          : "bg-[#0B1220]/60"
      }`}
    >
      <div className="space-y-1.5">{children}</div>
      {isSwapDrop && swapCandidate && (
        <div
          className={`mt-1 rounded-md border px-1.5 py-0.5 text-[10px] font-semibold text-center ${
            isSwapDropValid || !validSwapIds
              ? "bg-[#22C55E]/20 border-[#22C55E]/50 text-[#22C55E]"
              : "bg-[#EF4444]/20 border-[#EF4444]/50 text-[#EF4444]"
          }`}
        >
          {isSwapDropValid || !validSwapIds
            ? `Drop to Swap ↔ ${swapCandidate.subject_code}`
            : `Clash if Swapped with ${swapCandidate.subject_code}`}
        </div>
      )}
      {isMoveDrop && (
        <div className="flex h-full min-h-[92px] items-center justify-center text-[11px] font-medium text-[#38BDF8]">
          Drop to Move Here
        </div>
      )}
      {!isOver && isValidEmptySlot && (
        <div className="flex h-full min-h-[92px] items-center justify-center text-[10px] font-medium text-[#38BDF8]/80">
          ✓ Free Slot
        </div>
      )}
    </td>
  );
}

export default function ExplorerPage() {
  const qc = useQueryClient();
  const [viewMode, setViewMode] = useState<ViewMode>("BATCH");
  const [selectedId, setSelectedId] = useState<number | "">("");
  const [targetRoomOverride, setTargetRoomOverride] = useState<number | "">("");
  const [activeDragEntry, setActiveDragEntry] = useState<ScheduleEntry | null>(null);
  const [swapSource, setSwapSource] = useState<ScheduleEntry | null>(null);
  const [moveFeedback, setMoveFeedback] = useState<{
    accepted: boolean;
    actionLabel: string;
    message: string;
    validation?: ValidationReport;
  } | null>(null);

  const sensors = useSensors(
    useSensor(PointerSensor, {
      activationConstraint: { distance: 6 },
    })
  );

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

  const activeHighlightEntry = activeDragEntry || swapSource;

  const { data: validTargets } = useQuery({
    queryKey: ["valid-targets", activeHighlightEntry?.id, viewMode, effectiveId],
    queryFn: () => api.getValidTargets(activeHighlightEntry!.id, viewMode, effectiveId),
    enabled: Boolean(activeHighlightEntry && effectiveId > 0),
  });

  const validSwapIds = useMemo(
    () => (validTargets ? new Set(validTargets.swappable_entry_ids) : null),
    [validTargets]
  );
  const validMoveKeys = useMemo(
    () =>
      validTargets
        ? new Set(validTargets.movable_cells.map((c) => `${c.day_index}-${c.slot_index}`))
        : null,
    [validTargets]
  );

  const handleMutationSuccess = async (res: ManualMoveResponse, actionLabel: string) => {
    setSwapSource(null);
    setMoveFeedback({
      accepted: res.accepted,
      actionLabel,
      message: res.message,
      validation: res.validation,
    });
    if (res.accepted) {
      await qc.invalidateQueries({ queryKey: ["timetable"], refetchType: "all" });
      await qc.invalidateQueries({ queryKey: ["analytics"], refetchType: "all" });
      await qc.invalidateQueries({ queryKey: ["validate-active"], refetchType: "all" });
    }
  };

  const moveMut = useMutation({
    mutationFn: api.moveEntry,
    onSuccess: (res) => handleMutationSuccess(res, "Move"),
    onError: (err: Error) => {
      setSwapSource(null);
      setMoveFeedback({ accepted: false, actionLabel: "Move", message: err.message });
    },
  });

  const swapMut = useMutation({
    mutationFn: api.swapEntries,
    onSuccess: (res) => handleMutationSuccess(res, "Swap"),
    onError: (err: Error) => {
      setSwapSource(null);
      setMoveFeedback({ accepted: false, actionLabel: "Swap", message: err.message });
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

  const handleDragStart = (event: DragStartEvent) => {
    const entry = event.active.data.current?.entry as ScheduleEntry | undefined;
    if (entry) {
      setActiveDragEntry(entry);
      setSwapSource(null);
    }
  };

  const handleDragEnd = (event: DragEndEvent) => {
    const entry = event.active.data.current?.entry as ScheduleEntry | undefined;
    const drop = event.over?.data.current as
      | { dayIdx: number; slotIdx: number; entries?: ScheduleEntry[] }
      | undefined;
    setActiveDragEntry(null);
    if (!entry || !drop) return;

    // Check if the target cell contains another class -> perform validated SWAP!
    const destEntries = filteredEntries.filter(
      (e) => e.day_index === drop.dayIdx && e.slot_index === drop.slotIdx
    );
    const targetToSwap = destEntries.find((e) => !isSameBlock(e, entry));

    if (targetToSwap) {
      swapMut.mutate({
        source_entry_id: entry.id,
        target_entry_id: targetToSwap.id,
      });
      return;
    }

    // Ignore no-op drop on same cell unless room override changed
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
      auto_assign_room: targetRoomOverride === "",
    });
  };

  const handleCardSwapClick = (clickedEntry: ScheduleEntry) => {
    if (!swapSource) {
      setSwapSource(clickedEntry);
      setMoveFeedback(null);
      return;
    }
    if (isSameBlock(swapSource, clickedEntry)) {
      setSwapSource(null);
      return;
    }
    swapMut.mutate({
      source_entry_id: swapSource.id,
      target_entry_id: clickedEntry.id,
    });
  };

  const handleEmptyCellClick = (dayIdx: number, slotIdx: number) => {
    if (!swapSource) return;
    moveMut.mutate({
      entry_id: swapSource.id,
      target_day_index: dayIdx,
      target_slot_index: slotIdx,
      target_room_id: targetRoomOverride !== "" ? Number(targetRoomOverride) : undefined,
      auto_assign_room: targetRoomOverride === "",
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
        subtitle="Drag any class card onto another class to swap (row↔row, col↔col, or diagonal), drag onto an empty cell to move, or click the ↔ icon on any card for 2-click swapping."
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
                setSwapSource(null);
              }}
            >
              {mode === "BATCH" ? "Batch / Division View" : mode === "FACULTY" ? "Faculty View" : "Room / Lab View"}
            </Button>
          ))}
        </div>

        <div className="flex flex-col sm:flex-row gap-3 lg:w-[540px]">
          <Select
            value={effectiveId || ""}
            onChange={(e) => {
              setSelectedId(Number(e.target.value));
              setSwapSource(null);
            }}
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
            title="Optional target room when dropping a dragged class onto an empty slot"
          >
            <option value="">Auto Room on Move (or select room)</option>
            {rooms.map((r) => (
              <option key={r.id} value={r.id}>
                Force Room: {r.code} (Cap {r.capacity}, {r.room_type})
              </option>
            ))}
          </Select>
        </div>
      </GlassCard>

      {/* Active Click-to-Swap Banner */}
      {swapSource && (
        <div className="rounded-2xl border border-[#22C55E]/50 bg-[#22C55E]/10 p-3.5 text-xs text-[#F8FAFC] flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ArrowLeftRight className="h-4 w-4 text-[#22C55E] shrink-0" />
            <span>
              <strong>Swap Mode Active:</strong> Selected{" "}
              <span className="text-[#38BDF8] font-semibold">
                {swapSource.subject_code} ({swapSource.day_name} Slot {swapSource.slot_index + 1})
              </span>{" "}
              — click any <span className="text-[#22C55E] font-semibold">green ✓ Swap</span> class to swap cleanly, or any{" "}
              <span className="text-[#38BDF8] font-semibold">✓ Free Slot</span> to move (dimmed classes would cause a faculty/block clash).
            </span>
          </div>
          <Button size="sm" variant="ghost" onClick={() => setSwapSource(null)}>
            <X className="h-3.5 w-3.5" /> Cancel
          </Button>
        </div>
      )}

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
              {moveFeedback.accepted
                ? `${moveFeedback.actionLabel} Validated & Saved`
                : `${moveFeedback.actionLabel} Rejected — Hard Constraint Violation`}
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

      {/* Weekly Drag-and-Drop + Click-to-Swap Grid */}
      {timetable ? (
        <GlassCard className="p-3 overflow-x-auto">
          <DndContext
            sensors={sensors}
            collisionDetection={pointerWithin}
            onDragStart={handleDragStart}
            onDragCancel={() => setActiveDragEntry(null)}
            onDragEnd={handleDragEnd}
          >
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
                        <DroppableCell
                          key={sIdx}
                          dayIdx={dIdx}
                          slotIdx={sIdx}
                          cellEntries={cellEntries}
                          activeDragEntry={activeDragEntry}
                          activeHighlightEntry={activeHighlightEntry}
                          swapSource={swapSource}
                          validSwapIds={validSwapIds}
                          validMoveKeys={validMoveKeys}
                          onEmptyCellClick={handleEmptyCellClick}
                        >
                          {cellEntries.map((entry) => (
                            <DraggableClassCard
                              key={entry.id}
                              entry={entry}
                              activeHighlightEntry={activeHighlightEntry}
                              swapSource={swapSource}
                              validSwapIds={validSwapIds}
                              onCardSwapClick={handleCardSwapClick}
                            />
                          ))}
                        </DroppableCell>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>

            <DragOverlay dropAnimation={null}>
              {activeDragEntry ? <ClassCardVisual entry={activeDragEntry} isOverlay /> : null}
            </DragOverlay>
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
