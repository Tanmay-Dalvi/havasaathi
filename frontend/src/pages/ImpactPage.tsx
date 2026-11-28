import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ImpactTrendChart } from "../charts/ImpactMobilityCharts";
import { PageHeader } from "../components/PageHeader";
import { ImpactHistoryTable } from "../components/impact/ImpactHistoryTable";
import { ImpactKpiGrid } from "../components/impact/ImpactKpiGrid";
import { ImpactRecordForm, type ImpactFormValues } from "../components/impact/ImpactRecordForm";
import { api } from "../services/api";
import { impactRecordSchema } from "../types/validation";

const INITIAL_FORM: ImpactFormValues = {
  activityType: "public_transit",
  baselineMode: "private_car",
  chosenMode: "metro",
  distanceKm: "10",
  notes: "",
};

export default function ImpactPage() {
  const queryClient = useQueryClient();
  const [period, setPeriod] = useState<"daily" | "weekly" | "monthly">("weekly");
  const [form, setForm] = useState<ImpactFormValues>(INITIAL_FORM);
  const [formError, setFormError] = useState<string | null>(null);

  const summaryQuery = useQuery({
    queryKey: ["impact-summary", period],
    queryFn: () => api.getImpactSummary(period),
  });

  const updateFormField = <K extends keyof ImpactFormValues>(field: K, value: ImpactFormValues[K]) => {
    setForm((prev) => ({ ...prev, [field]: value }));
  };

  const recordMutation = useMutation({
    mutationFn: async () => {
      const parsed = impactRecordSchema.safeParse({
        activity_type: form.activityType,
        baseline_mode: form.baselineMode,
        chosen_mode: form.chosenMode,
        distance_km: form.distanceKm,
        notes: form.notes.trim() || undefined,
      });
      if (!parsed.success) {
        throw new Error(parsed.error.issues[0]?.message ?? "Invalid impact record");
      }
      return api.recordImpact(parsed.data);
    },
    onSuccess: async () => {
      setFormError(null);
      updateFormField("notes", "");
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
      <PageHeader
        title="Personal Impact Tracker"
        description="Log sustainable trips and household actions using transparent, baseline-referenced emission calculations."
        action={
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
        }
      />

      {summary && (
        <>
          <ImpactKpiGrid summary={summary} />
          <ImpactTrendChart trend={summary.trend} />
          <div className="rounded-xl border border-[#d5dfd7] bg-[#edf1ec] p-3.5 text-xs text-[#283a30]">
            <p><strong>Methodology:</strong> {summary.methodology}</p>
            <p className="mt-1"><strong>Uncertainty:</strong> {summary.uncertainty_note}</p>
            <p className="mt-1"><strong>Important Scope Note:</strong> {summary.disclaimer}</p>
          </div>
        </>
      )}

      <ImpactRecordForm
        values={form}
        onChange={updateFormField}
        onSubmit={() => recordMutation.mutate()}
        isSubmitting={recordMutation.isPending}
        formError={formError}
      />

      {summary && (
        <ImpactHistoryTable
          records={summary.recent_records}
          onDelete={(id) => deleteMutation.mutate(id)}
        />
      )}
    </div>
  );
}
