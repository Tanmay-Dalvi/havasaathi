import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { ImpactTrendPoint, MobilityOptionOut } from "../types/api";

export function MobilityEmissionsChart({ options }: { options: MobilityOptionOut[] }) {
  const data = options.map((o) => ({
    name: o.label.split(" (")[0],
    tailpipe: o.tailpipe_g_co2e_per_pkm,
    upstream_wtw: Math.max(0, (o.wtw_g_co2e_per_pkm ?? o.tailpipe_g_co2e_per_pkm) - o.tailpipe_g_co2e_per_pkm),
  }));

  return (
    <figure className="rounded-xl border border-[#d5dfd7] bg-white p-4">
      <h3 className="text-sm font-semibold text-[#14452f]">Tailpipe vs Well-to-Wheel Emissions (g CO2e / passenger-km)</h3>
      <div className="mt-3 h-64 w-full" role="img" aria-label="Transport emissions comparison bar chart">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data} layout="vertical" margin={{ top: 6, right: 16, left: 20, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e4ebe5" />
            <XAxis type="number" unit=" g" tick={{ fontSize: 11, fill: "#43574c" }} />
            <YAxis dataKey="name" type="category" width={130} tick={{ fontSize: 11, fill: "#13221a" }} />
            <Tooltip />
            <Legend wrapperStyle={{ fontSize: "12px" }} />
            <Bar dataKey="tailpipe" stackId="a" name="Direct Tailpipe (g/pkm)" fill="#14452f" />
            <Bar dataKey="upstream_wtw" stackId="a" name="Upstream / Grid WTW (g/pkm)" fill="#0d7a72" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-2 text-xs text-[#43574c]">
        Summary: Stacked bars distinguish direct tailpipe emissions from upstream electricity/fuel Well-to-Wheel emissions per passenger-km.
      </figcaption>
    </figure>
  );
}

export function ImpactTrendChart({ trend }: { trend: ImpactTrendPoint[] }) {
  if (!trend.length) {
    return (
      <div className="rounded-xl border border-[#d5dfd7] bg-white p-6 text-sm text-[#43574c]">
        No impact trips recorded in this period yet. Log a sustainable trip below to populate your personal trend chart.
      </div>
    );
  }

  return (
    <figure className="rounded-xl border border-[#d5dfd7] bg-white p-4">
      <h3 className="text-sm font-semibold text-[#14452f]">Estimated Avoided Transport Emissions Over Time (kg CO2e)</h3>
      <div className="mt-3 h-56 w-full" role="img" aria-label="Personal avoided CO2e trend chart">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={trend} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e4ebe5" />
            <XAxis dataKey="date" tick={{ fontSize: 11, fill: "#43574c" }} />
            <YAxis unit=" kg" tick={{ fontSize: 11, fill: "#43574c" }} width={48} />
            <Tooltip />
            <Bar dataKey="avoided_kg_co2e" name="Estimated Avoided kg CO2e" fill="#0d7a72" radius={[4, 4, 0, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <figcaption className="mt-2 text-xs text-[#43574c]">
        Summary: Daily cumulative estimated avoided CO2e (kg) from recorded sustainable trips compared against selected baseline travel modes.
      </figcaption>
    </figure>
  );
}
