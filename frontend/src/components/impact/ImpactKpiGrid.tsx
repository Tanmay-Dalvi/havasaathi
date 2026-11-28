import type { ImpactSummaryResponse } from "../../types/api";

export function ImpactKpiGrid({ summary }: { summary: ImpactSummaryResponse }) {
  const cards = [
    {
      label: `Estimated Avoided CO2e (${summary.period})`,
      value: `${summary.total_avoided_kg_co2e} kg`,
      tone: "text-[#14452f]",
    },
    {
      label: "Avoided Private Vehicle Trips",
      value: String(summary.avoided_private_vehicle_trips),
      tone: "text-[#13221a]",
    },
    {
      label: "Public Transit + Carpool",
      value: String(summary.public_transit_trips_count + summary.carpool_trips_count),
      tone: "text-[#0d7a72]",
    },
    {
      label: "Household Clean-Air Actions",
      value: String(summary.household_actions_count),
      tone: "text-[#13221a]",
    },
  ];

  return (
    <section aria-label="Impact metrics" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {cards.map((card) => (
        <div key={card.label} className="rounded-2xl border border-[#d5dfd7] bg-white p-4">
          <p className="text-xs font-medium text-[#43574c]">{card.label}</p>
          <p className={`mt-1 text-2xl font-extrabold tabular-nums ${card.tone}`}>{card.value}</p>
        </div>
      ))}
    </section>
  );
}
