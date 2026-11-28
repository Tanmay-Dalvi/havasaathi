import { Save, ShieldAlert } from "lucide-react";
import type { DailyRoutineOut, RoutineActivity } from "../../types/api";

interface RoutineEditorSectionProps {
  routine: DailyRoutineOut;
  isSaving: boolean;
  onChangeTitle: (title: string) => void;
  onUpdateActivity: (idx: number, field: keyof RoutineActivity, value: string | boolean) => void;
  onSave: () => void;
}

export function RoutineEditorSection({
  routine,
  isSaving,
  onChangeTitle,
  onUpdateActivity,
  onSave,
}: RoutineEditorSectionProps) {
  return (
    <section aria-label="Generated Routine Editor" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex-1">
          <label htmlFor="routine-title-edit" className="sr-only">
            Routine Title
          </label>
          <input
            id="routine-title-edit"
            type="text"
            value={routine.title}
            onChange={(e) => onChangeTitle(e.target.value)}
            className="w-full max-w-md rounded-lg border border-[#d5dfd7] px-3 py-1.5 text-base font-bold text-[#14452f]"
          />
          <p className="mt-1 text-xs text-[#43574c]">{routine.summary}</p>
        </div>
        <div className="flex items-center gap-2">
          <span className="rounded-full bg-[#edf1ec] px-3 py-1 text-xs font-semibold text-[#14452f]">
            Mode: {routine.intelligence_mode}
          </span>
          <button
            type="button"
            disabled={isSaving}
            onClick={onSave}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#0d7a72] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#095c56] disabled:opacity-60"
          >
            <Save className="h-3.5 w-3.5" aria-hidden="true" />
            Save Routine
          </button>
        </div>
      </div>

      {routine.safety_override_applied && (
        <p className="mt-3 flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-medium text-amber-950">
          <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
          Deterministic health safety rules adjusted outdoor exposure suggestions for current air quality.
        </p>
      )}

      <div className="mt-4 space-y-3">
        {routine.activities.map((act, idx) => (
          <div key={idx} className="rounded-xl border border-[#d5dfd7] bg-[#fafbf9] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="rounded-lg bg-[#14452f] px-2.5 py-1 text-xs font-bold text-white">
                  {act.time_slot}
                </span>
                <span className="text-xs font-semibold uppercase text-[#43574c]">{act.period}</span>
                <span className="text-sm font-bold text-[#13221a]">{act.title}</span>
              </div>
              <label className="inline-flex items-center gap-1.5 text-xs font-medium text-[#14452f]">
                <input
                  type="checkbox"
                  checked={act.completed}
                  onChange={(e) => onUpdateActivity(idx, "completed", e.target.checked)}
                  className="h-4 w-4 accent-[#14452f]"
                />
                Completed
              </label>
            </div>

            <label htmlFor={`rec-${idx}`} className="mt-2 block text-[11px] font-semibold text-[#43574c]">
              Actionable Recommendation (Editable)
            </label>
            <textarea
              id={`rec-${idx}`}
              rows={2}
              value={act.recommendation}
              onChange={(e) => onUpdateActivity(idx, "recommendation", e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-white p-2 text-xs text-[#13221a]"
            />
            <div className="mt-2 grid gap-2 text-xs text-[#43574c] sm:grid-cols-2">
              <p><strong>Why:</strong> {act.rationale}</p>
              <p><strong>Indoor Alternative:</strong> {act.indoor_alternative}</p>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
