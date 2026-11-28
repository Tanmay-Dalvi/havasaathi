import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, RefreshCw, Save, ShieldAlert, Trash2 } from "lucide-react";
import { api } from "../services/api";
import type { DailyRoutineOut, RoutineActivity } from "../types/api";
import { preferenceFormSchema } from "../types/validation";

export default function PlannerPage() {
  const queryClient = useQueryClient();
  const prefsQuery = useQuery({ queryKey: ["preferences"], queryFn: api.getPreferences });
  const savedRoutinesQuery = useQuery({ queryKey: ["routines"], queryFn: api.listRoutines });

  const [lifestyle, setLifestyle] = useState("office_commuter");
  const [workSchedule, setWorkSchedule] = useState("09:00-18:00");
  const [schoolSchedule, setSchoolSchedule] = useState("");
  const [commuteMode, setCommuteMode] = useState("private_car");
  const [distanceKm, setDistanceKm] = useState("12");
  const [exerciseHabit, setExerciseHabit] = useState("morning_walk");
  const [ventilation, setVentilation] = useState("natural_windows");
  const [budget, setBudget] = useState<"zero_cost" | "low" | "moderate" | "flexible">("low");
  const [vulnerability, setVulnerability] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [activeRoutine, setActiveRoutine] = useState<DailyRoutineOut | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    const p = prefsQuery.data;
    if (!p) return;
    setLifestyle(p.occupation_lifestyle);
    setWorkSchedule(p.work_schedule);
    setSchoolSchedule(p.school_schedule ?? "");
    setCommuteMode(p.commute_mode);
    setDistanceKm(String(p.daily_distance_km));
    setExerciseHabit(p.exercise_habit);
    setVentilation(p.home_ventilation);
    setBudget(p.budget_preference);
    setVulnerability(p.vulnerability_note ?? "");
  }, [prefsQuery.data]);

  const generateMutation = useMutation({
    mutationFn: async () => {
      const p = prefsQuery.data;
      if (!p) throw new Error("Preferences not loaded yet.");
      const parsed = preferenceFormSchema.safeParse({
        preferred_city: p.preferred_city,
        occupation_lifestyle: lifestyle,
        work_schedule: workSchedule,
        school_schedule: schoolSchedule.trim() || null,
        commute_mode: commuteMode,
        daily_distance_km: distanceKm,
        exercise_habit: exerciseHabit,
        home_ventilation: ventilation,
        budget_preference: budget,
        vulnerability_note: vulnerability.trim() || null,
      });
      if (!parsed.success) {
        throw new Error(parsed.error.issues[0]?.message ?? "Invalid routine inputs");
      }
      await api.updatePreferences({
        ...p,
        ...parsed.data,
      });
      return api.generateRoutine({
        city: p.preferred_city,
        latitude: p.latitude,
        longitude: p.longitude,
        country_code: p.country_code,
        ...parsed.data,
      });
    },
    onSuccess: (routine) => {
      setFormError(null);
      setActiveRoutine(routine);
      setFeedback(`Generated personalized routine using ${routine.intelligence_mode} mode.`);
      queryClient.invalidateQueries({ queryKey: ["preferences"] });
    },
    onError: (err) => setFormError((err as Error).message),
  });

  const saveMutation = useMutation({
    mutationFn: (routine: DailyRoutineOut) => api.saveRoutine(routine),
    onSuccess: (saved) => {
      setActiveRoutine(saved);
      setFeedback("Routine saved to local database.");
      queryClient.invalidateQueries({ queryKey: ["routines"] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.deleteRoutine(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["routines"] });
      setFeedback("Saved routine deleted.");
    },
  });

  const updateActivityField = (idx: number, field: keyof RoutineActivity, value: string | boolean) => {
    if (!activeRoutine) return;
    const updated = activeRoutine.activities.map((a, i) => (i === idx ? { ...a, [field]: value } : a));
    setActiveRoutine({ ...activeRoutine, activities: updated });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#14452f]">Smart Family Routine Planner</h1>
        <p className="mt-1 text-sm text-[#43574c]">
          Tailors morning, afternoon, and evening smog-protection plans to your schedule, commute, and household needs. Sensitive notes are optional.
        </p>
      </div>

      <section aria-label="Lifestyle Onboarding Form" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
        <h2 className="text-base font-semibold text-[#14452f]">
          Household Profile — {prefsQuery.data?.preferred_city ?? "Loading..."}
        </h2>
        <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <label htmlFor="lifestyle-select" className="block text-xs font-medium text-[#43574c]">
              Occupation / Lifestyle
            </label>
            <select
              id="lifestyle-select"
              value={lifestyle}
              onChange={(e) => setLifestyle(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            >
              <option value="office_commuter">Office Commuter</option>
              <option value="remote_worker">Work from Home</option>
              <option value="family_with_school_kids">Family with School Children</option>
              <option value="outdoor_worker">Frequent Outdoor Worker</option>
              <option value="senior_household">Older Adult Household</option>
            </select>
          </div>

          <div>
            <label htmlFor="work-hours-input" className="block text-xs font-medium text-[#43574c]">
              Typical Work Schedule
            </label>
            <input
              id="work-hours-input"
              type="text"
              value={workSchedule}
              onChange={(e) => setWorkSchedule(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="school-hours-input" className="block text-xs font-medium text-[#43574c]">
              School Schedule (Optional)
            </label>
            <input
              id="school-hours-input"
              type="text"
              placeholder="e.g., 07:30-14:00"
              value={schoolSchedule}
              onChange={(e) => setSchoolSchedule(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="commute-select" className="block text-xs font-medium text-[#43574c]">
              Primary Commute Mode
            </label>
            <select
              id="commute-select"
              value={commuteMode}
              onChange={(e) => setCommuteMode(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            >
              <option value="private_car">Private Car</option>
              <option value="two_wheeler">Two-Wheeler</option>
              <option value="metro">Metro / Rail</option>
              <option value="bus">Public Bus</option>
              <option value="carpool">Carpool</option>
              <option value="walking">Walking</option>
              <option value="cycling">Cycling</option>
            </select>
          </div>

          <div>
            <label htmlFor="distance-input" className="block text-xs font-medium text-[#43574c]">
              Daily Travel Distance (km)
            </label>
            <input
              id="distance-input"
              type="number"
              min={0}
              max={300}
              step="0.5"
              value={distanceKm}
              onChange={(e) => setDistanceKm(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            />
          </div>

          <div>
            <label htmlFor="exercise-select" className="block text-xs font-medium text-[#43574c]">
              Outdoor Exercise Habit
            </label>
            <select
              id="exercise-select"
              value={exerciseHabit}
              onChange={(e) => setExerciseHabit(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            >
              <option value="morning_walk">Morning Walk</option>
              <option value="evening_jog">Evening Jog</option>
              <option value="outdoor_cycling">Outdoor Cycling</option>
              <option value="indoor_only">Indoor Workouts Only</option>
            </select>
          </div>

          <div>
            <label htmlFor="ventilation-select" className="block text-xs font-medium text-[#43574c]">
              Home Ventilation Type
            </label>
            <select
              id="ventilation-select"
              value={ventilation}
              onChange={(e) => setVentilation(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            >
              <option value="natural_windows">Natural Windows</option>
              <option value="exhaust_assisted">Exhaust Fan Assisted</option>
              <option value="hepa_equipped">HEPA Air Purifier Equipped</option>
            </select>
          </div>

          <div>
            <label htmlFor="budget-select" className="block text-xs font-medium text-[#43574c]">
              Budget Preference
            </label>
            <select
              id="budget-select"
              value={budget}
              onChange={(e) => setBudget(e.target.value as typeof budget)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            >
              <option value="zero_cost">Zero Cost Only</option>
              <option value="low">Low Budget</option>
              <option value="moderate">Moderate Budget</option>
              <option value="flexible">Flexible</option>
            </select>
          </div>

          <div>
            <label htmlFor="vuln-input" className="block text-xs font-medium text-[#43574c]">
              Optional Sensitivity Consideration
            </label>
            <input
              id="vuln-input"
              type="text"
              placeholder="Optional (e.g., young kids, mild asthma)"
              value={vulnerability}
              onChange={(e) => setVulnerability(e.target.value)}
              className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
            />
          </div>
        </div>

        {formError && (
          <p className="mt-3 text-xs font-semibold text-rose-800" role="alert">
            {formError}
          </p>
        )}

        <div className="mt-4 flex flex-wrap items-center gap-3">
          <button
            type="button"
            disabled={generateMutation.isPending}
            onClick={() => generateMutation.mutate()}
            className="inline-flex items-center gap-2 rounded-xl bg-[#14452f] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#1c5a3e] disabled:opacity-60"
          >
            <RefreshCw className={`h-4 w-4 ${generateMutation.isPending ? "animate-spin" : ""}`} aria-hidden="true" />
            {generateMutation.isPending ? "Generating Plan..." : "Generate Personalized Routine"}
          </button>
          {feedback && (
            <span className="text-xs font-medium text-[#0d7a72]" role="status">
              {feedback}
            </span>
          )}
        </div>
      </section>

      {activeRoutine && (
        <section aria-label="Generated Routine Editor" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex-1">
              <label htmlFor="routine-title-edit" className="sr-only">
                Routine Title
              </label>
              <input
                id="routine-title-edit"
                type="text"
                value={activeRoutine.title}
                onChange={(e) => setActiveRoutine({ ...activeRoutine, title: e.target.value })}
                className="w-full max-w-md rounded-lg border border-[#d5dfd7] px-3 py-1.5 text-base font-bold text-[#14452f]"
              />
              <p className="mt-1 text-xs text-[#43574c]">{activeRoutine.summary}</p>
            </div>
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-[#edf1ec] px-3 py-1 text-xs font-semibold text-[#14452f]">
                Mode: {activeRoutine.intelligence_mode}
              </span>
              <button
                type="button"
                disabled={saveMutation.isPending}
                onClick={() => saveMutation.mutate(activeRoutine)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#0d7a72] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#095c56]"
              >
                <Save className="h-3.5 w-3.5" aria-hidden="true" />
                Save Routine
              </button>
            </div>
          </div>

          {activeRoutine.safety_override_applied && (
            <p className="mt-3 flex items-center gap-2 rounded-xl border border-amber-300 bg-amber-50 p-3 text-xs font-medium text-amber-950">
              <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
              Deterministic health safety rules adjusted outdoor exposure suggestions for current air quality.
            </p>
          )}

          <div className="mt-4 space-y-3">
            {activeRoutine.activities.map((act, idx) => (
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
                      onChange={(e) => updateActivityField(idx, "completed", e.target.checked)}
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
                  onChange={(e) => updateActivityField(idx, "recommendation", e.target.value)}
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
      )}

      <section aria-label="Saved Routines" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
        <h2 className="text-base font-semibold text-[#14452f]">Saved Family Routines</h2>
        {savedRoutinesQuery.data && savedRoutinesQuery.data.length > 0 ? (
          <div className="mt-3 space-y-2">
            {savedRoutinesQuery.data.map((r) => (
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
                    onClick={() => setActiveRoutine(r)}
                    className="rounded-lg border border-[#d5dfd7] bg-white px-3 py-1.5 text-xs font-semibold text-[#14452f] hover:bg-[#e7f6f4]"
                  >
                    Load & Edit
                  </button>
                  {r.id !== undefined && (
                    <button
                      type="button"
                      onClick={() => deleteMutation.mutate(r.id!)}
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
    </div>
  );
}
