import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { ArrowRight, Bot, CalendarClock, Clock, Home, ShieldAlert, Thermometer, TrainFront, Wind } from "lucide-react";
import { LocationSelector } from "../components/LocationSelector";
import { PageHeader } from "../components/PageHeader";
import { ProvenanceBanner } from "../components/ProvenanceBanner";
import { SeverityBadge } from "../components/SeverityBadge";
import { StatusBanner } from "../components/StatusBanner";
import { useAirQualityData } from "../hooks/useAirQualityData";
import { api } from "../services/api";

export default function OverviewPage() {
  const prefsQuery = useQuery({ queryKey: ["preferences"], queryFn: api.getPreferences });
  const prefs = prefsQuery.data;
  const { aqQuery, forecastQuery } = useAirQualityData(prefs);

  const aq = aqQuery.data;
  const forecast = forecastQuery.data;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Environmental Decision Overview"
        description="Actionable winter smog protection, clean-air windows, indoor guidance, and low-emission routines."
        action={
          <Link
            to="/assistant"
            className="inline-flex items-center gap-2 rounded-xl bg-[#14452f] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#1c5a3e]"
          >
            <Bot className="h-4 w-4 text-[#14b8a6]" aria-hidden="true" />
            Ask Clean-Air Assistant
          </Link>
        }
      />

      <LocationSelector currentCity={prefs?.preferred_city ?? "Loading..."} />

      {aqQuery.isLoading && (
        <StatusBanner variant="info" className="bg-white p-6 text-sm text-[#43574c]">
          Loading environmental intelligence...
        </StatusBanner>
      )}

      {aqQuery.isError && (
        <StatusBanner variant="error" className="text-sm">
          Unable to load air-quality summary: {(aqQuery.error as Error).message}
        </StatusBanner>
      )}

      {aq && (
        <>
          <ProvenanceBanner provenance={aq.provenance} />

          <section aria-label="Current Air Quality Snapshot" className="grid gap-4 lg:grid-cols-3">
            <div className="rounded-2xl border border-[#d5dfd7] bg-white p-5 shadow-xs lg:col-span-2">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-[#43574c]">
                    {aq.location_name} · Primary Index ({aq.primary_aqi_scale})
                  </p>
                  <div className="mt-2 flex items-baseline gap-3">
                    <span className="text-4xl font-extrabold text-[#13221a]">
                      {aq.primary_aqi !== null ? aq.primary_aqi : "—"}
                    </span>
                    <SeverityBadge severity={aq.severity} label={aq.primary_aqi_label} />
                  </div>
                </div>
                <div className="text-right text-xs text-[#43574c]">
                  <p>US AQI: <strong className="text-[#13221a]">{aq.us_aqi ?? "N/A"}</strong></p>
                  <p>European AQI: <strong className="text-[#13221a]">{aq.european_aqi ?? "N/A"}</strong></p>
                  <p>Indicative CPCB: <strong className="text-[#13221a]">{aq.cpcb_indicative_aqi ?? "N/A"}</strong></p>
                </div>
              </div>

              <p className="mt-3 rounded-lg bg-[#f6f7f4] p-2.5 text-xs text-[#283a30]">
                {aq.cpcb_status_note}
              </p>

              <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3">
                {aq.pollutants.slice(0, 6).map((pol) => (
                  <div key={pol.key} className="rounded-xl border border-[#edf1ec] bg-[#fafbf9] p-3">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-semibold text-[#14452f]">{pol.label}</span>
                      {pol.exceeds_who && (
                        <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-semibold text-amber-950">
                          &gt;WHO
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-lg font-bold text-[#13221a]">
                      {pol.value !== null ? `${pol.value}` : "N/A"}{" "}
                      <span className="text-xs font-normal text-[#43574c]">{pol.unit}</span>
                    </p>
                  </div>
                ))}
              </div>
            </div>

            <div className="flex flex-col justify-between gap-4 rounded-2xl border border-[#d5dfd7] bg-white p-5 shadow-xs">
              <div>
                <h2 className="flex items-center gap-2 text-sm font-semibold text-[#14452f]">
                  <Thermometer className="h-4 w-4 text-[#0d7a72]" aria-hidden="true" />
                  Weather & Inversion Context
                </h2>
                <dl className="mt-3 grid grid-cols-3 gap-2 text-center">
                  <div className="rounded-lg bg-[#f6f7f4] p-2">
                    <dt className="text-[11px] text-[#43574c]">Temp</dt>
                    <dd className="text-sm font-bold text-[#13221a]">
                      {aq.weather.temperature_c !== null ? `${aq.weather.temperature_c}°C` : "—"}
                    </dd>
                  </div>
                  <div className="rounded-lg bg-[#f6f7f4] p-2">
                    <dt className="text-[11px] text-[#43574c]">Humidity</dt>
                    <dd className="text-sm font-bold text-[#13221a]">
                      {aq.weather.relative_humidity_pct !== null ? `${aq.weather.relative_humidity_pct}%` : "—"}
                    </dd>
                  </div>
                  <div className="rounded-lg bg-[#f6f7f4] p-2">
                    <dt className="text-[11px] text-[#43574c]">Wind</dt>
                    <dd className="text-sm font-bold text-[#13221a]">
                      {aq.weather.wind_speed_kmh !== null ? `${aq.weather.wind_speed_kmh} km/h` : "—"}
                    </dd>
                  </div>
                </dl>
                <p className="mt-3 text-xs text-[#43574c]">{aq.weather.dispersion_note}</p>
                {(aq.weather.provider_name || aq.weather.attribution) && (
                  <p className="mt-2 text-[11px] text-[#43574c]">
                    <span>Source: {aq.weather.attribution ?? aq.weather.provider_name}</span>
                    {aq.weather.license_url && (
                      <>
                        {" · "}
                        <a
                          href={aq.weather.license_url}
                          target="_blank"
                          rel="noreferrer"
                          className="font-medium text-[#0d7a72] underline hover:text-[#14452f]"
                        >
                          CC BY 4.0 License
                        </a>
                      </>
                    )}
                    {aq.weather.observation_timestamp ? ` · Obs: ${aq.weather.observation_timestamp}` : ""}
                  </p>
                )}
              </div>

              <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
                <p className="flex items-center gap-1.5 font-semibold">
                  <ShieldAlert className="h-4 w-4 shrink-0" aria-hidden="true" />
                  Health Advisory
                </p>
                <p className="mt-1">{aq.safety_advisory}</p>
              </div>
            </div>
          </section>

          <section aria-label="Immediate Family Recommendations" className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 text-base font-semibold text-[#14452f]">
                  <Clock className="h-4 w-4 text-[#0d7a72]" aria-hidden="true" />
                  Clean-Air Window Intelligence
                </h2>
                <Link to="/air-quality" className="text-xs font-semibold text-[#0d7a72] hover:underline">
                  Full Forecast →
                </Link>
              </div>
              {forecast && forecast.clean_air_windows.length > 0 ? (
                <div className="mt-3 space-y-2.5">
                  {forecast.clean_air_windows.slice(0, 2).map((win) => (
                    <div key={win.start_time} className="rounded-xl border border-[#edf1ec] bg-[#fafbf9] p-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-sm font-bold text-[#14452f]">
                          {win.start_time.slice(11, 16)} – {win.end_time.slice(11, 16)}
                        </span>
                        <span className="rounded-full bg-[#e7f6f4] px-2.5 py-0.5 text-xs font-semibold text-[#0d7a72]">
                          Est. PM2.5: {win.expected_pm2_5_avg ?? "N/A"} ug/m3
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-[#283a30]">{win.reason}</p>
                      <p className="mt-1 text-[11px] text-[#43574c]">{win.disclaimer}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="mt-3 text-xs text-[#43574c]">
                  {forecast?.window_status_message ?? "Forecast data unavailable; no clean-air window fabricated."}
                </p>
              )}
            </div>

            <div className="rounded-2xl border border-[#d5dfd7] bg-white p-5">
              <h2 className="flex items-center gap-2 text-base font-semibold text-[#14452f]">
                <Wind className="h-4 w-4 text-[#0d7a72]" aria-hidden="true" />
                Practical Actions Right Now
              </h2>
              <ul className="mt-3 space-y-2 text-sm text-[#13221a]">
                {aq.recommendations.map((rec, i) => (
                  <li key={i} className="flex items-start gap-2 rounded-lg bg-[#f6f7f4] p-2.5 text-xs">
                    <span className="mt-0.5 h-2 w-2 shrink-0 rounded-full bg-[#0d7a72]" aria-hidden="true" />
                    <span>{rec}</span>
                  </li>
                ))}
              </ul>
              <div className="mt-4 grid grid-cols-3 gap-2">
                <Link
                  to="/planner"
                  className="flex items-center justify-between rounded-xl border border-[#d5dfd7] p-2.5 text-xs font-semibold text-[#14452f] hover:bg-[#e7f6f4]"
                >
                  <span className="flex items-center gap-1.5">
                    <CalendarClock className="h-3.5 w-3.5" aria-hidden="true" />
                    Routine
                  </span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
                <Link
                  to="/indoor"
                  className="flex items-center justify-between rounded-xl border border-[#d5dfd7] p-2.5 text-xs font-semibold text-[#14452f] hover:bg-[#e7f6f4]"
                >
                  <span className="flex items-center gap-1.5">
                    <Home className="h-3.5 w-3.5" aria-hidden="true" />
                    Indoor
                  </span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
                <Link
                  to="/mobility"
                  className="flex items-center justify-between rounded-xl border border-[#d5dfd7] p-2.5 text-xs font-semibold text-[#14452f] hover:bg-[#e7f6f4]"
                >
                  <span className="flex items-center gap-1.5">
                    <TrainFront className="h-3.5 w-3.5" aria-hidden="true" />
                    Mobility
                  </span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
