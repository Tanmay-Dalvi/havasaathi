import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Home, ShieldAlert } from "lucide-react";
import { api } from "../services/api";

const ROOMS = [
  { id: "", label: "All Rooms" },
  { id: "bedroom", label: "Bedroom" },
  { id: "living_room", label: "Living Room" },
  { id: "kitchen", label: "Kitchen" },
  { id: "study_room", label: "Study Room" },
  { id: "childrens_room", label: "Children's Room" },
];

export default function IndoorAirPage() {
  const prefsQuery = useQuery({ queryKey: ["preferences"], queryFn: api.getPreferences });
  const [room, setRoom] = useState("");
  const [budget, setBudget] = useState("low");

  const indoorQuery = useQuery({
    queryKey: ["indoor-recommendations", budget, room, prefsQuery.data?.preferred_city],
    queryFn: () =>
      api.getIndoorRecommendations({
        budget,
        room: room || undefined,
        latitude: prefsQuery.data?.latitude,
        longitude: prefsQuery.data?.longitude,
        location_name: prefsQuery.data?.preferred_city,
      }),
    enabled: Boolean(prefsQuery.data),
  });

  const data = indoorQuery.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#14452f]">Indoor Air Quality Advisor</h1>
        <p className="mt-1 text-sm text-[#43574c]">
          Room-by-room source control, safe ventilation timing, and budget-aware filtration without unsafe sealing or ozone generators.
        </p>
      </div>

      <section aria-label="Indoor air filters" className="flex flex-wrap items-end justify-between gap-4 rounded-2xl border border-[#d5dfd7] bg-white p-4">
        <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter by room">
          {ROOMS.map((r) => (
            <button
              key={r.id || "all"}
              type="button"
              onClick={() => setRoom(r.id)}
              aria-pressed={room === r.id}
              className={`rounded-full border px-3 py-1.5 text-xs font-semibold ${
                room === r.id
                  ? "border-[#14452f] bg-[#14452f] text-white"
                  : "border-[#d5dfd7] bg-[#f6f7f4] text-[#13221a] hover:bg-[#e7f6f4]"
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>

        <div>
          <label htmlFor="indoor-budget-select" className="block text-xs font-medium text-[#43574c]">
            Budget Filter
          </label>
          <select
            id="indoor-budget-select"
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
            className="mt-1 rounded-lg border border-[#d5dfd7] bg-[#f6f7f4] px-3 py-1.5 text-sm"
          >
            <option value="zero_cost">Zero Cost Only</option>
            <option value="low">Low Budget</option>
            <option value="moderate">Moderate</option>
            <option value="flexible">All Options (Incl. HEPA)</option>
          </select>
        </div>
      </section>

      {data && (
        <>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-[#d5dfd7] bg-white p-4 text-xs">
              <p className="font-semibold text-[#14452f]">
                Ventilation Guidance — {data.city} (Outdoor PM2.5: {data.outdoor_pm2_5 ?? "N/A"} ug/m3)
              </p>
              <p className="mt-1 text-[#283a30]">{data.ventilation_verdict}</p>
            </div>
            <div className="rounded-xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950">
              <p className="flex items-center gap-1.5 font-semibold">
                <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
                Public-Health Safety Guardrail
              </p>
              <p className="mt-1">{data.safety_warning}</p>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {data.recommendations.map((item, idx) => (
              <article key={`${item.room}-${idx}`} className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-[#0d7a72]">
                    <Home className="h-3.5 w-3.5" aria-hidden="true" />
                    {item.room.replace("_", " ")}
                  </span>
                  <div className="flex gap-1.5 text-[11px] font-semibold">
                    <span className="rounded bg-[#edf1ec] px-2 py-0.5 text-[#14452f]">
                      Cost: {item.cost_category.replace("_", " ")}
                    </span>
                    <span className="rounded bg-[#edf1ec] px-2 py-0.5 text-[#43574c]">
                      Difficulty: {item.difficulty}
                    </span>
                  </div>
                </div>
                <h2 className="mt-2 text-base font-bold text-[#13221a]">{item.title}</h2>
                <p className="mt-1.5 text-sm text-[#13221a]">{item.action}</p>
                <dl className="mt-3 space-y-1.5 border-t border-[#edf1ec] pt-3 text-xs text-[#43574c]">
                  <div>
                    <dt className="inline font-semibold text-[#14452f]">Why it matters: </dt>
                    <dd className="inline">{item.why_it_matters}</dd>
                  </div>
                  <div>
                    <dt className="inline font-semibold text-[#14452f]">Mechanism: </dt>
                    <dd className="inline">{item.mechanism}</dd>
                  </div>
                  <div>
                    <dt className="inline font-semibold text-[#14452f]">Expected benefit: </dt>
                    <dd className="inline">{item.expected_benefit}</dd>
                  </div>
                  <div>
                    <dt className="inline font-semibold text-amber-900">Limitations: </dt>
                    <dd className="inline">{item.limitations}</dd>
                  </div>
                </dl>
              </article>
            ))}
          </div>
        </>
      )}
    </div>
  );
}
