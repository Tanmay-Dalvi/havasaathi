import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, ShieldAlert } from "lucide-react";
import { AirQualityCharts } from "../charts/AirQualityCharts";
import { LocationMap } from "../components/LocationMap";
import { LocationSelector } from "../components/LocationSelector";
import { ProvenanceBanner } from "../components/ProvenanceBanner";
import { SeverityBadge } from "../components/SeverityBadge";
import { api } from "../services/api";

export default function AirQualityPage() {
  const prefsQuery = useQuery({ queryKey: ["preferences"], queryFn: api.getPreferences });
  const prefs = prefsQuery.data;

  const aqQuery = useQuery({
    queryKey: ["air-quality", prefs?.preferred_city, prefs?.latitude, prefs?.longitude],
    queryFn: () =>
      api.getAirQuality({
        latitude: prefs?.latitude,
        longitude: prefs?.longitude,
        location_name: prefs?.preferred_city,
        country_code: prefs?.country_code,
      }),
    enabled: Boolean(prefs),
  });

  const forecastQuery = useQuery({
    queryKey: ["air-quality-forecast", prefs?.preferred_city, prefs?.latitude, prefs?.longitude],
    queryFn: () =>
      api.getForecast({
        latitude: prefs?.latitude,
        longitude: prefs?.longitude,
        location_name: prefs?.preferred_city,
      }),
    enabled: Boolean(prefs),
  });

  const aq = aqQuery.data;
  const forecast = forecastQuery.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-[#14452f]">Air Quality & Clean-Air Window Intelligence</h1>
        <p className="mt-1 text-sm text-[#43574c]">
          Pollutant breakdown against WHO 2021 guidelines, CPCB vs US/European AQI attribution, hourly trends, and spatial context.
        </p>
      </div>

      <LocationSelector currentCity={prefs?.preferred_city ?? "Loading..."} />

      {aq && (
        <>
          <ProvenanceBanner provenance={aq.provenance} />

          <section aria-label="Pollutant table" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-semibold text-[#14452f]">
                Pollutants & WHO 2021 Guideline Comparison — {aq.location_name}
              </h2>
              <SeverityBadge severity={aq.severity} label={aq.primary_aqi_label} />
            </div>

            <div className="mt-4 overflow-x-auto">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-[#d5dfd7] text-[#43574c]">
                    <th className="py-2 pr-4 font-semibold">Pollutant</th>
                    <th className="py-2 pr-4 font-semibold">Current Modelled Value</th>
                    <th className="py-2 pr-4 font-semibold">WHO 2021 Reference</th>
                    <th className="py-2 pr-4 font-semibold">Indicative CPCB Sub-Index</th>
                    <th className="py-2 font-semibold">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#edf1ec]">
                  {aq.pollutants.map((p) => (
                    <tr key={p.key}>
                      <td className="py-2.5 pr-4 font-semibold text-[#13221a]">{p.label}</td>
                      <td className="py-2.5 pr-4">
                        {p.value !== null ? `${p.value} ${p.unit}` : "Unavailable"}
                      </td>
                      <td className="py-2.5 pr-4 text-[#43574c]">
                        {p.who_24h_guideline !== null ? `${p.who_24h_guideline} ${p.unit}` : "—"}
                      </td>
                      <td className="py-2.5 pr-4">{p.sub_index_cpcb_indicative ?? "—"}</td>
                      <td className="py-2.5">
                        {p.exceeds_who === true ? (
                          <span className="inline-flex items-center gap-1 font-semibold text-amber-900">
                            <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                            Exceeds WHO
                          </span>
                        ) : p.exceeds_who === false ? (
                          <span className="inline-flex items-center gap-1 font-semibold text-emerald-900">
                            <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                            Within WHO
                          </span>
                        ) : (
                          "N/A"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="mt-3 text-xs text-[#43574c]">{aq.cpcb_status_note}</p>
          </section>

          {forecast && <AirQualityCharts hourly={forecast.hourly} locationName={aq.location_name} />}

          <section aria-label="Clean-air windows" className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
            <h2 className="text-base font-semibold text-[#14452f]">Clean-Air Windows (Next 24h Forecast)</h2>
            <p className="mt-1 text-xs text-[#43574c]">
              {forecast?.window_status_message ?? "Evaluating forecast windows..."}
            </p>
            <div className="mt-4 grid gap-4 md:grid-cols-3">
              {(forecast?.clean_air_windows ?? []).map((win) => (
                <article
                  key={win.start_time}
                  className="flex flex-col justify-between rounded-xl border border-[#d5dfd7] bg-[#fafbf9] p-4"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-bold text-[#14452f]">
                        {win.start_time.slice(11, 16)} – {win.end_time.slice(11, 16)}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-full bg-[#e7f6f4] px-2.5 py-0.5 text-[11px] font-semibold text-[#0d7a72]">
                        {win.suitability === "avoid_outdoor_exertion" && (
                          <ShieldAlert className="h-3 w-3 text-rose-700" aria-hidden="true" />
                        )}
                        {win.suitability.replaceAll("_", " ")}
                      </span>
                    </div>
                    <p className="mt-2 text-xs font-semibold text-[#13221a]">
                      Expected PM2.5: {win.expected_pm2_5_avg ?? "N/A"} ug/m3 · PM10: {win.expected_pm10_avg ?? "N/A"} ug/m3
                    </p>
                    <p className="mt-1.5 text-xs text-[#283a30]">{win.reason}</p>
                    <ul className="mt-2 list-disc space-y-0.5 pl-4 text-xs text-[#43574c]">
                      {win.recommended_activities.map((a, idx) => (
                        <li key={idx}>{a}</li>
                      ))}
                    </ul>
                  </div>
                  <div className="mt-3 border-t border-[#e4ebe5] pt-2 text-[11px] text-[#43574c]">
                    <p><strong>Alternative:</strong> {win.alternative_activity}</p>
                    <p className="mt-1">{win.disclaimer}</p>
                  </div>
                </article>
              ))}
            </div>
          </section>

          <LocationMap
            latitude={aq.latitude}
            longitude={aq.longitude}
            locationName={aq.location_name}
            aqiLabel={aq.primary_aqi_label}
          />
        </>
      )}
    </div>
  );
}
