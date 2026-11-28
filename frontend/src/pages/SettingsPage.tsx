import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Cpu, ShieldCheck, Trash2 } from "lucide-react";
import { LocationSelector } from "../components/LocationSelector";
import { useSystemStatus } from "../hooks/useSystemStatus";
import { api } from "../services/api";

export default function SettingsPage() {
  const queryClient = useQueryClient();
  const prefsQuery = useQuery({ queryKey: ["preferences"], queryFn: api.getPreferences });
  const savedQuery = useQuery({ queryKey: ["saved-locations"], queryFn: api.listSavedLocations });
  const { aiStatus, browserOnline, backendReachable } = useSystemStatus();

  const deleteLocationMutation = useMutation({
    mutationFn: (id: number) => api.deleteSavedLocation(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["saved-locations"] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#14452f]">Settings, Location & AI Diagnostics</h1>
        <p className="mt-1 text-sm text-[#43574c]">
          Manage preferred city, inspect independent connectivity/AI provider health, and review privacy safeguards.
        </p>
      </div>

      <LocationSelector currentCity={prefsQuery.data?.preferred_city ?? "Loading..."} />

      <section aria-label="AI Provider Health" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
        <h2 className="flex items-center gap-2 text-base font-semibold text-[#14452f]">
          <Cpu className="h-4 w-4 text-[#0d7a72]" aria-hidden="true" />
          Intelligence Provider Orchestration
        </h2>
        <p className="mt-1 text-xs text-[#43574c]">
          Browser: <strong>{browserOnline ? "Online" : "Offline"}</strong> · Backend API:{" "}
          <strong>{backendReachable ? "Connected" : "Unreachable"}</strong> · Active Mode:{" "}
          <strong>{aiStatus?.active_primary_mode ?? "deterministic"}</strong>
        </p>

        <div className="mt-4 grid gap-3 md:grid-cols-3">
          {(aiStatus?.providers ?? []).map((p) => (
            <div key={p.name} className="rounded-xl border border-[#d5dfd7] bg-[#fafbf9] p-4 text-xs">
              <div className="flex items-center justify-between">
                <strong className="uppercase text-[#14452f]">{p.name}</strong>
                <span className="rounded-full bg-[#edf1ec] px-2 py-0.5 font-semibold text-[#13221a]">
                  {p.status.replace("_", " ")}
                </span>
              </div>
              <p className="mt-2 text-[#43574c]">Configured: {p.configured ? "Yes (.env)" : "No"}</p>
              <p className="text-[#43574c]">Model: {p.model ?? "—"}</p>
              <p className="text-[#43574c]">Circuit: {p.circuit_state}</p>
              {p.last_error && <p className="mt-1 text-amber-900">Last note: {p.last_error}</p>}
            </div>
          ))}
        </div>

        {aiStatus && (
          <p className="mt-4 flex items-start gap-2 rounded-xl bg-[#edf1ec] p-3 text-xs text-[#283a30]">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#14452f]" aria-hidden="true" />
            <span>{aiStatus.privacy_note}</span>
          </p>
        )}
      </section>

      <section aria-label="Saved Locations Management" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
        <h2 className="text-base font-semibold text-[#14452f]">Saved Locations</h2>
        <div className="mt-3 space-y-2">
          {(savedQuery.data ?? []).map((loc) => (
            <div key={loc.id} className="flex items-center justify-between rounded-xl border border-[#edf1ec] bg-[#fafbf9] p-3 text-xs">
              <div>
                <strong className="text-[#13221a]">{loc.name}</strong> ({loc.country}){" "}
                {loc.is_preferred && (
                  <span className="ml-2 rounded bg-[#14452f] px-2 py-0.5 text-[10px] font-semibold text-white">
                    Preferred
                  </span>
                )}
              </div>
              {!loc.is_preferred && (
                <button
                  type="button"
                  onClick={() => deleteLocationMutation.mutate(loc.id)}
                  aria-label={`Remove ${loc.name}`}
                  className="rounded p-1 text-rose-700 hover:bg-rose-50"
                >
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                </button>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
