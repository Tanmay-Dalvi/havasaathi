import { CheckCircle2, Trash2 } from "lucide-react";
import type { DailyRoutineOut } from "../../types/api";

interface SavedRoutinesListProps {
  routines: DailyRoutineOut[];
  onLoad: (routine: DailyRoutineOut) => void;
  onDelete: (id: number) => void;
}

export function SavedRoutinesList({ routines, onLoad, onDelete }: SavedRoutinesListProps) {
  return (
    <section aria-label="Saved Routines" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
      <h2 className="text-base font-semibold text-[#14452f]">Saved Family Routines</h2>
      {routines.length > 0 ? (
        <div className="mt-3 space-y-2">
          {routines.map((r) => (
            <div
              key={r.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#edf1ec] bg-[#fafbf9] p-3"
            >
              <div>
                <p className="flex items-center gap-1.5 text-sm font-semibold text-[#13221a]">
                  <CheckCircle2 className="h-4 w-4 text-[#0d7a72]" aria-hidden="true" />
                  {r.title}
                </p>
                <p className="text-xs text-[#43574c]">
                  {r.city} · {r.activities.length} time slots · Mode: {r.intelligence_mode}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => onLoad(r)}
                  className="rounded-lg border border-[#d5dfd7] bg-white px-3 py-1.5 text-xs font-semibold text-[#14452f] hover:bg-[#e7f6f4]"
                >
                  Load & Edit
                </button>
                {r.id !== undefined && (
                  <button
                    type="button"
                    onClick={() => onDelete(r.id!)}
                    aria-label={`Delete routine ${r.title}`}
                    className="rounded-lg border border-rose-200 p-1.5 text-rose-700 hover:bg-rose-50"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden="true" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <p className="mt-2 text-xs text-[#43574c]">No saved routines yet. Generate and save a plan above.</p>
      )}
    </section>
  );
}
