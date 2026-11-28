import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Info, ShieldCheck, Users } from "lucide-react";
import { PageHeader } from "../components/PageHeader";
import { StatusBanner } from "../components/StatusBanner";
import { api } from "../services/api";
import { communityJoinSchema } from "../types/validation";

export default function CommunityPage() {
  const queryClient = useQueryClient();
  const communityQuery = useQuery({
    queryKey: ["community-challenges"],
    queryFn: api.listCommunityChallenges,
  });

  const [selectedId, setSelectedId] = useState<number>(1);
  const [regionLabel, setRegionLabel] = useState("South Neighborhood");
  const [actionNote, setActionNote] = useState("");
  const [actionsCount, setActionsCount] = useState("1");
  const [formError, setFormError] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);

  const data = communityQuery.data;
  const activeChallengeId =
    data?.challenges.some((ch) => ch.id === selectedId) ? selectedId : (data?.challenges[0]?.id ?? selectedId);

  const joinMutation = useMutation({
    mutationFn: async () => {
      const parsed = communityJoinSchema.safeParse({
        challenge_id: activeChallengeId,
        region_label: regionLabel,
        action_note: actionNote,
        actions_count: actionsCount,
      });
      if (!parsed.success) {
        throw new Error(parsed.error.issues[0]?.message ?? "Invalid participation entry");
      }
      return api.joinCommunityChallenge(parsed.data);
    },
    onSuccess: async (updated) => {
      setFormError(null);
      setActionNote("");
      setSuccessMsg(`Action recorded under '${updated.title}'.`);
      await queryClient.invalidateQueries({ queryKey: ["community-challenges"] });
    },
    onError: (err) => setFormError((err as Error).message),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Community Clean-Air Action Center"
        description="Participate in neighborhood smog-reduction challenges and collective clean-commute goals without exposing precise household locations."
      />

      {data && (
        <>
          <div className="flex items-start gap-2.5 rounded-xl border border-[#d5dfd7] bg-[#edf1ec] p-3.5 text-xs text-[#283a30]">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#14452f]" aria-hidden="true" />
            <span>{data.privacy_notice}</span>
          </div>

          <section aria-label="Community Challenges" className="grid gap-4 md:grid-cols-3">
            {data.challenges.map((ch) => {
              const pct = Math.min(100, Math.round((ch.current_actions / Math.max(1, ch.target_actions)) * 100));
              const isSelected = activeChallengeId === ch.id;
              return (
                <article
                  key={ch.id}
                  className={`flex flex-col justify-between rounded-2xl border bg-white p-5 ${
                    isSelected ? "border-[#0d7a72] ring-1 ring-[#0d7a72]" : "border-[#d5dfd7]"
                  }`}
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded bg-[#e7f6f4] px-2 py-0.5 text-[11px] font-semibold text-[#0d7a72]">
                        {ch.category.replaceAll("_", " ")}
                      </span>
                      {ch.is_sample && (
                        <span className="rounded bg-amber-100 px-2 py-0.5 text-[10px] font-semibold text-amber-950">
                          Sample Template
                        </span>
                      )}
                    </div>
                    <h2 className="mt-2 text-base font-bold text-[#14452f]">{ch.title}</h2>
                    <p className="mt-1.5 text-xs text-[#283a30]">{ch.description}</p>
                    {ch.sample_notice && (
                      <p className="mt-2 flex items-start gap-1 text-[11px] text-[#43574c]">
                        <Info className="mt-0.5 h-3 w-3 shrink-0" aria-hidden="true" />
                        <span>{ch.sample_notice}</span>
                      </p>
                    )}
                  </div>

                  <div className="mt-4">
                    <div className="flex justify-between text-xs font-semibold tabular-nums">
                      <span>{ch.current_actions} recorded actions</span>
                      <span>Goal: {ch.target_actions}</span>
                    </div>
                    <div
                      role="progressbar"
                      aria-valuenow={pct}
                      aria-valuemin={0}
                      aria-valuemax={100}
                      aria-label={`${ch.title} completion progress`}
                      className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-[#edf1ec]"
                    >
                      <div className="h-full bg-[#0d7a72]" style={{ width: `${pct}%` }} />
                    </div>
                    <button
                      type="button"
                      aria-pressed={isSelected}
                      onClick={() => setSelectedId(ch.id)}
                      className="mt-3 w-full rounded-xl border border-[#d5dfd7] bg-[#f6f7f4] py-2 text-xs font-semibold text-[#14452f] hover:bg-[#e7f6f4]"
                    >
                      {isSelected ? "Selected for Logging" : "Select Challenge"}
                    </button>
                  </div>
                </article>
              );
            })}
          </section>

          <section aria-label="Join Challenge Form" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
            <h2 className="flex items-center gap-2 text-base font-semibold text-[#14452f]">
              <Users className="h-4 w-4 text-[#0d7a72]" aria-hidden="true" />
              Log Neighborhood Clean-Air Participation
            </h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-3">
              <div>
                <label htmlFor="com-challenge" className="block text-xs font-medium text-[#43574c]">
                  Challenge
                </label>
                <select
                  id="com-challenge"
                  value={activeChallengeId}
                  onChange={(e) => setSelectedId(Number(e.target.value))}
                  className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
                >
                  {data.challenges.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.title}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="com-region" className="block text-xs font-medium text-[#43574c]">
                  Coarse Neighborhood / Zone
                </label>
                <input
                  id="com-region"
                  type="text"
                  value={regionLabel}
                  onChange={(e) => setRegionLabel(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
                />
              </div>
              <div>
                <label htmlFor="com-count" className="block text-xs font-medium text-[#43574c]">
                  Actions Count
                </label>
                <input
                  id="com-count"
                  type="number"
                  min="1"
                  max="20"
                  value={actionsCount}
                  onChange={(e) => setActionsCount(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
                />
              </div>
            </div>
            <div className="mt-3">
              <label htmlFor="com-note" className="block text-xs font-medium text-[#43574c]">
                Action Note
              </label>
              <input
                id="com-note"
                type="text"
                placeholder="e.g., Shared school carpool with 2 neighboring families"
                value={actionNote}
                onChange={(e) => setActionNote(e.target.value)}
                className="mt-1 w-full rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-2 text-sm"
              />
            </div>

            {formError && (
              <StatusBanner variant="error" className="mt-3 font-semibold">
                {formError}
              </StatusBanner>
            )}
            {successMsg && (
              <StatusBanner variant="success" className="mt-3 font-semibold">
                {successMsg}
              </StatusBanner>
            )}

            <button
              type="button"
              disabled={joinMutation.isPending}
              onClick={() => joinMutation.mutate()}
              className="mt-4 rounded-xl bg-[#14452f] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#1c5a3e]"
            >
              Submit Collective Action
            </button>
          </section>

          <section aria-label="Recent Neighborhood Logs" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
            <h2 className="text-base font-semibold text-[#14452f]">Recent Recorded Participation</h2>
            {data.recent_local_actions.length > 0 ? (
              <ul className="mt-3 space-y-2 text-xs">
                {data.recent_local_actions.map((item) => (
                  <li key={item.id} className="rounded-lg bg-[#f6f7f4] p-3">
                    <span className="font-semibold text-[#14452f]">{item.region_label}</span> · {item.action_note} (
                    {item.actions_count} action{item.actions_count > 1 ? "s" : ""})
                  </li>
                ))}
              </ul>
            ) : (
              <p className="mt-2 text-xs text-[#43574c]">
                No local actions recorded yet. Submit your first participation entry above.
              </p>
            )}
          </section>
        </>
      )}
    </div>
  );
}
