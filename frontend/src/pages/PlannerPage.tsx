import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { PageHeader } from "../components/PageHeader";
import {
  HouseholdProfileForm,
  type HouseholdFormState,
} from "../components/planner/HouseholdProfileForm";
import { RoutineEditorSection } from "../components/planner/RoutineEditorSection";
import { SavedRoutinesList } from "../components/planner/SavedRoutinesList";
import { api } from "../services/api";
import type { DailyRoutineOut, RoutineActivity } from "../types/api";
import { preferenceFormSchema } from "../types/validation";

const INITIAL_FORM: HouseholdFormState = {
  lifestyle: "office_commuter",
  workSchedule: "09:00-18:00",
  schoolSchedule: "",
  commuteMode: "private_car",
  distanceKm: "12",
  exerciseHabit: "morning_walk",
  ventilation: "natural_windows",
  budget: "low",
  vulnerability: "",
};

export default function PlannerPage() {
  const queryClient = useQueryClient();
  const prefsQuery = useQuery({ queryKey: ["preferences"], queryFn: api.getPreferences });
  const savedRoutinesQuery = useQuery({ queryKey: ["routines"], queryFn: api.listRoutines });

  const [form, setForm] = useState<HouseholdFormState>(INITIAL_FORM);
  const [formError, setFormError] = useState<string | null>(null);
  const [activeRoutine, setActiveRoutine] = useState<DailyRoutineOut | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  useEffect(() => {
    const p = prefsQuery.data;
    if (!p) return;
    setForm({
      lifestyle: p.occupation_lifestyle,
      workSchedule: p.work_schedule,
      schoolSchedule: p.school_schedule ?? "",
      commuteMode: p.commute_mode,
      distanceKm: String(p.daily_distance_km),
      exerciseHabit: p.exercise_habit,
      ventilation: p.home_ventilation,
      budget: p.budget_preference,
      vulnerability: p.vulnerability_note ?? "",
    });
  }, [prefsQuery.data]);

  const updateFormField = <K extends keyof HouseholdFormState>(field: K, value: HouseholdFormState[K]) => {
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const generateMutation = useMutation({
    mutationFn: async () => {
      const p = prefsQuery.data;
      if (!p) throw new Error("Preferences not loaded yet.");
      const parsed = preferenceFormSchema.safeParse({
        preferred_city: p.preferred_city,
        occupation_lifestyle: form.lifestyle,
        work_schedule: form.workSchedule,
        school_schedule: form.schoolSchedule.trim() || null,
        commute_mode: form.commuteMode,
        daily_distance_km: form.distanceKm,
        exercise_habit: form.exerciseHabit,
        home_ventilation: form.ventilation,
        budget_preference: form.budget,
        vulnerability_note: form.vulnerability.trim() || null,
      });
      if (!parsed.success) {
        throw new Error(parsed.error.issues[0]?.message ?? "Invalid routine inputs");
      }
      await api.updatePreferences({ ...p, ...parsed.data });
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
    setActiveRoutine((prev) =>
      prev
        ? {
            ...prev,
            activities: prev.activities.map((a, i) => (i === idx ? { ...a, [field]: value } : a)),
          }
        : null
    );
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Smart Family Routine Planner"
        description="Tailors morning, afternoon, and evening smog-protection plans to your schedule, commute, and household needs. Sensitive notes are optional."
      />

      <HouseholdProfileForm
        cityName={prefsQuery.data?.preferred_city ?? "Loading..."}
        values={form}
        onChange={updateFormField}
        onSubmit={() => generateMutation.mutate()}
        isSubmitting={generateMutation.isPending}
        formError={formError}
        feedback={feedback}
      />

      {activeRoutine && (
        <RoutineEditorSection
          routine={activeRoutine}
          isSaving={saveMutation.isPending}
          onChangeTitle={(title) => setActiveRoutine({ ...activeRoutine, title })}
          onUpdateActivity={updateActivityField}
          onSave={() => saveMutation.mutate(activeRoutine)}
        />
      )}

      <SavedRoutinesList
        routines={savedRoutinesQuery.data ?? []}
        onLoad={setActiveRoutine}
        onDelete={(id) => deleteMutation.mutate(id)}
      />
    </div>
  );
}
