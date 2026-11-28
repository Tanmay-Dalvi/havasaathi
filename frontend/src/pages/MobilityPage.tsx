import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, ShieldAlert, TrainFront } from "lucide-react";
import { MobilityEmissionsChart } from "../charts/ImpactMobilityCharts";
import { api } from "../services/api";
import { mobilityCompareSchema } from "../types/validation";

export default function MobilityPage() {
  const prefsQuery = useQuery({ queryKey: ["preferences"], queryFn: api.getPreferences });
  const [distanceKm, setDistanceKm] = useState("10");
  const [tripsPerWeek, setTripsPerWeek] = useState("10");
  const [baseline, setBaseline] = useState("private_car");
  const [formError, setFormError] = useState<string | null>(null);

  const initialQuery = useQuery({
    queryKey: ["mobility-initial", prefsQuery.data?.preferred_city],
    queryFn: () =>
      api.compareMobility({
        distance_km: prefsQuery.data?.daily_distance_km || 10,
        trips_per_week: 10,
        baseline_mode: "private_car",
      }),
    enabled: Boolean(prefsQuery.data),
  });

  const compareMutation = useMutation({
    mutationFn: async () => {
      const parsed = mobilityCompareSchema.safeParse({
        distance_km: distanceKm,
        trips_per_week: tripsPerWeek,
        baseline_mode: baseline,
      });
      if (!parsed.success) {
        throw new Error(parsed.error.issues[0]?.message ?? "Invalid mobility parameters");
      }
      return api.compareMobility(parsed.data);
    },
    onSuccess: () => setFormError(null),
    onError: (err) => setFormError((err as Error).message),
  });

  const result = compareMutation.data ?? initialQuery.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#14452f]">Low-Emission Mobility Advisor</h1>
        <p className="mt-1 text-sm text-[#43574c]">
          Compare tailpipe and Well-to-Wheel emissions alongside smog health safety rules. Personal safety overrides active travel during severe pollution.
        </p>
      </div>

      <section aria-label="Trip Comparison Inputs" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
        <div className="grid gap-4 sm:grid-cols-4">
          <div>
            <label htmlFor="mob-dist" className="block text-xs font-medium text-[#43574c]">
              One-way / Trip Distance (km)
            </label>
            <input
              id="mob-dist"
              type="number"
              min="0.5"
              max="300"
              step="0.5"
              value={distanceKm}
              onChange={(e) => setDistanceKm(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="mob-trips" className="block text-xs font-medium text-[#43574c]">
              Trips per Week
            </label>
            <input
              id="mob-trips"
              type="number"
              min="1"
              max="50"
              value={tripsPerWeek}
              onChange={(e) => setTripsPerWeek(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label htmlFor="mob-baseline" className="block text-xs font-medium text-[#43574c]">
              Current Baseline Mode
            </label>
            <select
              id="mob-baseline"
              value={baseline}
              onChange={(e) => setBaseline(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            >
              <option value="private_car">Private Petrol/Diesel Car</option>
              <option value="two_wheeler">Petrol Two-Wheeler</option>
              <option value="bus">Public Bus</option>
              <option value="carpool">Carpool</option>
              <option value="ev_car">Electric Car</option>
              <option value="metro">Metro</option>
            </select>
          </div>
          <div className="flex items-end">
            <button
              type="button"
              onClick={() => compareMutation.mutate()}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#14452f] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#1c5a3e]"
            >
              <TrainFront className="h-4 w-4" aria-hidden="true" />
              Compare Modes
            </button>
          </div>
        </div>
        {formError && (
          <p className="mt-2 text-xs font-semibold text-rose-800" role="alert">
            {formError}
          </p>
        )}
      </section>

      {result && (
        <>
          <div
            role="status"
            className={`rounded-xl border p-4 text-xs ${
              result.smog_safety_override
                ? "border-rose-300 bg-rose-50 text-rose-950"
                : "border-[#d5dfd7] bg-[#e7f6f4] text-[#14452f]"
            }`}
          >
            <p className="flex items-center gap-2 font-semibold">
              {result.smog_safety_override ? (
                <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
              ) : (
                <CheckCircle2 className="h-4 w-4 shrink-0" aria-hidden="true" />
              )}
              {result.safety_banner}
            </p>
            <p className="mt-1">{result.formula_explanation}</p>
          </div>

          <MobilityEmissionsChart options={result.options} />

          <div className="grid gap-4 md:grid-cols-2">
            {result.options.map((opt) => (
              <article key={opt.mode} className="rounded-2xl border border-[#d5dfd7] bg-white p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-base font-bold text-[#14452f]">{opt.label}</h2>
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                      opt.health_safety_status === "avoid_due_to_smog"
                        ? "bg-rose-100 text-rose-950"
                        : opt.health_safety_status === "caution"
                          ? "bg-amber-100 text-amber-950"
                          : "bg-emerald-100 text-emerald-900"
                    }`}
                  >
                    {opt.health_safety_status === "avoid_due_to_smog" && (
                      <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                    )}
                    {opt.health_safety_status.replaceAll("_", " ")}
                  </span>
                </div>
                <div className="mt-2 grid grid-cols-3 gap-2 rounded-lg bg-[#f6f7f4] p-2.5 text-xs">
                  <div>
                    <span className="block text-[10px] text-[#43574c]">Per Trip (WTW)</span>
                    <strong>{(opt.trip_emissions_g_co2e / 1000).toFixed(2)} kg CO2e</strong>
                  </div>
                  <div>
                    <span className="block text-[10px] text-[#43574c]">Weekly Avoided</span>
                    <strong className="text-[#0d7a72]">
                      {opt.weekly_avoided_vs_baseline_g_co2e !== null
                        ? `${(opt.weekly_avoided_vs_baseline_g_co2e / 1000).toFixed(2)} kg`
                        : "N/A"}
                    </strong>
                  </div>
                  <div>
                    <span className="block text-[10px] text-[#43574c]">Est. Time</span>
                    <strong>{opt.estimated_travel_minutes} min</strong>
                  </div>
                </div>
                <p className="mt-2 text-xs text-[#13221a]">{opt.safety_note}</p>
                <p className="mt-1.5 text-[11px] text-[#43574c]">
                  <strong>Source:</strong> {opt.factor_source} · <strong>Uncertainty:</strong> {opt.uncertainty}
                </p>
              </article>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
