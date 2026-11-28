import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, PlusCircle, Trash2 } from "lucide-react";
import { ImpactTrendChart } from "../charts/ImpactMobilityCharts";
import { api } from "../services/api";
import { impactRecordSchema } from "../types/validation";

export default function ImpactPage() {
  const queryClient = useQueryClient();
  const [period, setPeriod] = useState<"daily" | "weekly" | "monthly">("weekly");
  const [activityType, setActivityType] = useState("public_transit");
  const [baselineMode, setBaselineMode] = useState("private_car");
  const [chosenMode, setChosenMode] = useState("metro");
  const [distanceKm, setDistanceKm] = useState("10");
  const [notes, setNotes] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const summaryQuery = useQuery({
    queryKey: ["impact-summary", period],
    queryFn: () => api.getImpactSummary(period),
  });

  const recordMutation = useMutation({
    mutationFn: async () => {
      const parsed = impactRecordSchema.safeParse({
        activity_type: activityType,
        baseline_mode: baselineMode,
        chosen_mode: chosenMode,
        distance_km: distanceKm,
        notes: notes.trim() || undefined,
      });
      if (!parsed.success) {
        throw new Error(parsed.error.issues[0]?.message ?? "Invalid impact record");
      }
      return api.recordImpact(parsed.data);
    },
    onSuccess: async () => {
      setFormError(null);
      setNotes("");
      await queryClient.invalidateQueries({ queryKey: ["impact-summary"] });
    },
    onError: (err) => setFormError((err as Error).message),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.deleteImpactRecord(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["impact-summary"] }),
  });

  const summary = summaryQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-[#14452f]">Personal Impact Tracker</h1>
          <p className="mt-1 text-sm text-[#43574c]">
            Log sustainable trips and household actions using transparent, baseline-referenced emission calculations.
          </p>
        </div>
        <div className="flex gap-1.5 rounded-xl border border-[#d5dfd7] bg-white p-1" role="group" aria-label="Time period">
          {(["daily", "weekly", "monthly"] as const).map((p) => (
            <button
              key={p}
              type="button"
              onClick={() => setPeriod(p)}
              aria-pressed={period === p}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold capitalize ${
                period === p ? "bg-[#14452f] text-white" : "text-[#43574c] hover:bg-[#edf1ec]"
              }`}
            >
              {p}
            </button>
          ))}
        </div>
      </div>

      {summary && (
        <>
          <section aria-label="Impact metrics" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-[#d5dfd7] bg-white p-4">
              <p className="text-xs font-medium text-[#43574c]">Estimated Avoided CO2e ({summary.period})</p>
              <p className="mt-1 text-2xl font-extrabold text-[#14452f]">{summary.total_avoided_kg_co2e} kg</p>
            </div>
            <div className="rounded-2xl border border-[#d5dfd7] bg-white p-4">
              <p className="text-xs font-medium text-[#43574c]">Avoided Private Vehicle Trips</p>
              <p className="mt-1 text-2xl font-extrabold text-[#13221a]">{summary.avoided_private_vehicle_trips}</p>
            </div>
            <div className="rounded-2xl border border-[#d5dfd7] bg-white p-4">
              <p className="text-xs font-medium text-[#43574c]">Public Transit + Carpool</p>
              <p className="mt-1 text-2xl font-extrabold text-[#0d7a72]">
                {summary.public_transit_trips_count + summary.carpool_trips_count}
              </p>
            </div>
            <div className="rounded-2xl border border-[#d5dfd7] bg-white p-4">
              <p className="text-xs font-medium text-[#43574c]">Household Clean-Air Actions</p>
              <p className="mt-1 text-2xl font-extrabold text-[#13221a]">{summary.household_actions_count}</p>
            </div>
          </section>

          <ImpactTrendChart trend={summary.trend} />

          <div className="rounded-xl border border-[#d5dfd7] bg-[#edf1ec] p-3.5 text-xs text-[#283a30]">
            <p><strong>Methodology:</strong> {summary.methodology}</p>
            <p className="mt-1"><strong>Uncertainty:</strong> {summary.uncertainty_note}</p>
            <p className="mt-1"><strong>Important Scope Note:</strong> {summary.disclaimer}</p>
          </div>
        </>
      )}

      <section aria-label="Record Sustainable Activity" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
        <h2 className="flex items-center gap-2 text-base font-semibold text-[#14452f]">
          <Activity className="h-4 w-4 text-[#0d7a72]" aria-hidden="true" />
          Log a Sustainable Trip or Household Action
        </h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label htmlFor="imp-type" className="block text-xs font-medium text-[#43574c]">
              Activity Type
            </label>
            <select
              id="imp-type"
              value={activityType}
              onChange={(e) => setActivityType(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            >
              <option value="public_transit">Public Transit</option>
              <option value="carpool">Carpool</option>
              <option value="sustainable_trip">Sustainable Trip</option>
              <option value="avoided_drive">Avoided Solo Drive</option>
              <option value="household_action">Household Action</option>
            </select>
          </div>
          <div>
            <label htmlFor="imp-base" className="block text-xs font-medium text-[#43574c]">
              Replaced Baseline
            </label>
            <select
              id="imp-base"
              value={baselineMode}
              onChange={(e) => setBaselineMode(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            >
              <option value="private_car">Private Car</option>
              <option value="two_wheeler">Two-Wheeler</option>
              <option value="none">None (Non-trip action)</option>
            </select>
          </div>
          <div>
            <label htmlFor="imp-chosen" className="block text-xs font-medium text-[#43574c]">
              Chosen Mode / Action
            </label>
            <select
              id="imp-chosen"
              value={chosenMode}
              onChange={(e) => setChosenMode(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            >
              <option value="metro">Metro / Rail</option>
              <option value="bus">Public Bus</option>
              <option value="carpool">Carpool</option>
              <option value="ev_car">Electric Car</option>
              <option value="walking">Walking</option>
              <option value="cycling">Cycling</option>
              <option value="indoor_action">Indoor Clean-Air Action</option>
            </select>
          </div>
          <div>
            <label htmlFor="imp-dist" className="block text-xs font-medium text-[#43574c]">
              Distance (km)
            </label>
            <input
              id="imp-dist"
              type="number"
              min="0"
              max="300"
              step="0.5"
              value={distanceKm}
              onChange={(e) => setDistanceKm(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="imp-notes" className="block text-xs font-medium text-[#43574c]">
              Notes (Optional)
            </label>
            <input
              id="imp-notes"
              type="text"
              placeholder="e.g., Office metro trip"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            />
          </div>
        </div>

        {formError && (
          <p className="mt-2 text-xs font-semibold text-rose-800" role="alert">
            {formError}
          </p>
        )}

        <button
          type="button"
          disabled={recordMutation.isPending}
          onClick={() => recordMutation.mutate()}
          className="mt-4 inline-flex items-center gap-2 rounded-xl bg-[#14452f] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#1c5a3e]"
        >
          <PlusCircle className="h-4 w-4" aria-hidden="true" />
          Record Activity
        </button>
      </section>

      {summary && summary.recent_records.length > 0 && (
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
                {summary.recent_records.map((rec) => (
                  <tr key={rec.id}>
                    <td className="py-2 pr-3 font-medium">{rec.activity_type.replace("_", " ")}</td>
                    <td className="py-2 pr-3">
                      {rec.baseline_mode} → {rec.chosen_mode}
                    </td>
                    <td className="py-2 pr-3">{rec.distance_km} km</td>
                    <td className="py-2 pr-3 font-semibold text-[#0d7a72]">
                      {(rec.estimated_avoided_g_co2e / 1000).toFixed(2)} kg CO2e
                    </td>
                    <td className="py-2 pr-3 text-[#43574c]">{rec.notes ?? "—"}</td>
                    <td className="py-2">
                      <button
                        type="button"
                        onClick={() => deleteMutation.mutate(rec.id)}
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
      )}
    </div>
  );
}
