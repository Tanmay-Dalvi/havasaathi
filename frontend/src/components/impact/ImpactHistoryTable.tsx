import { Trash2 } from "lucide-react";
import type { ImpactRecordOut } from "../../types/api";

interface ImpactHistoryTableProps {
  records: ImpactRecordOut[];
  onDelete: (id: number) => void;
}

export function ImpactHistoryTable({ records, onDelete }: ImpactHistoryTableProps) {
  if (!records.length) {
    return null;
  }

  return (
    <section aria-label="Recent Impact Records" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
      <h2 className="text-base font-semibold text-[#14452f]">Recorded History</h2>
      <div className="mt-3 overflow-x-auto">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-[#d5dfd7] text-[#43574c]">
              <th className="py-2 pr-3 font-semibold">Activity</th>
              <th className="py-2 pr-3 font-semibold">Switch</th>
              <th className="py-2 pr-3 font-semibold">Distance</th>
              <th className="py-2 pr-3 font-semibold">Est. Avoided</th>
              <th className="py-2 pr-3 font-semibold">Notes</th>
              <th className="py-2 font-semibold">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-[#edf1ec]">
            {records.map((rec) => (
              <tr key={rec.id}>
                <td className="py-2 pr-3 font-medium">{rec.activity_type.replaceAll("_", " ")}</td>
                <td className="py-2 pr-3">
                  {rec.baseline_mode} → {rec.chosen_mode}
                </td>
                <td className="py-2 pr-3 tabular-nums">{rec.distance_km} km</td>
                <td className="py-2 pr-3 font-semibold tabular-nums text-[#0d7a72]">
                  {(rec.estimated_avoided_g_co2e / 1000).toFixed(2)} kg CO2e
                </td>
                <td className="py-2 pr-3 text-[#43574c]">{rec.notes ?? "—"}</td>
                <td className="py-2">
                  <button
                    type="button"
                    onClick={() => onDelete(rec.id)}
                    aria-label={`Delete record ${rec.id}`}
                    className="rounded p-1 text-rose-700 hover:bg-rose-50"
                  >
                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
