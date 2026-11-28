import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type { HourlyAirPoint } from "../types/api";

interface Props {
  hourly: HourlyAirPoint[];
  locationName: string;
}

export function AirQualityCharts({ hourly, locationName }: Props) {
  if (!hourly.length) {
    return (
      <div className="rounded-xl border border-[#d5dfd7] bg-white p-6 text-sm text-[#43574c]">
        Hourly trend and forecast data are currently unavailable.
      </div>
    );
  }

  const formatted = hourly.map((p) => ({
    time: p.timestamp.slice(11, 16),
    pm25_past: !p.is_forecast ? p.pm2_5 : null,
    pm25_forecast: p.is_forecast ? p.pm2_5 : null,
    pm10: p.pm10,
    us_aqi: p.us_aqi,
    eu_aqi: p.european_aqi,
  }));

  const pmValues = hourly.map((h) => h.pm2_5).filter((v): v is number => v !== null);
  const minPm = pmValues.length ? Math.min(...pmValues).toFixed(1) : "N/A";
  const maxPm = pmValues.length ? Math.max(...pmValues).toFixed(1) : "N/A";

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <figure className="rounded-xl border border-[#d5dfd7] bg-white p-4">
        <h3 className="text-sm font-semibold text-[#14452f]">PM2.5 Hourly History vs Forecast (ug/m3)</h3>
        <div className="mt-3 h-64 w-full" role="img" aria-label={`PM2.5 hourly chart for ${locationName}`}>
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={formatted} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e4ebe5" />
              <XAxis dataKey="time" tick={{ fontSize: 11, fill: "#43574c" }} />
              <YAxis unit=" ug" tick={{ fontSize: 11, fill: "#43574c" }} width={52} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              <Area
                type="monotone"
                dataKey="pm25_past"
                name="Trailing Modelled PM2.5"
                stroke="#14452f"
                fill="#14452f"
                fillOpacity={0.22}
                connectNulls={false}
              />
              <Area
                type="monotone"
                dataKey="pm25_forecast"
                name="Forecast PM2.5"
                stroke="#0d7a72"
                strokeDasharray="4 4"
                fill="#0d7a72"
                fillOpacity={0.14}
                connectNulls={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <figcaption className="mt-2 text-xs text-[#43574c]">
          Summary: {locationName} PM2.5 ranges from {minPm} to {maxPm} ug/m3 across the trailing 12h and 24h CAMS forecast window (solid = trailing modelled, dashed = forecast).
        </figcaption>
      </figure>

      <figure className="rounded-xl border border-[#d5dfd7] bg-white p-4">
        <h3 className="text-sm font-semibold text-[#14452f]">PM10 & US AQI Hourly Trend</h3>
        <div className="mt-3 h-64 w-full" role="img" aria-label={`PM10 and US AQI chart for ${locationName}`}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={formatted.filter((_, idx) => idx % 2 === 0)} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#e4ebe5" />
              <XAxis dataKey="time" tick={{ fontSize: 11, fill: "#43574c" }} />
              <YAxis tick={{ fontSize: 11, fill: "#43574c" }} width={46} />
              <Tooltip />
              <Legend wrapperStyle={{ fontSize: "12px" }} />
              <Bar dataKey="pm10" name="PM10 (ug/m3)" fill="#1c5a3e" radius={[3, 3, 0, 0]} />
              <Bar dataKey="us_aqi" name="US AQI (0-500)" fill="#d97706" radius={[3, 3, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <figcaption className="mt-2 text-xs text-[#43574c]">
          Summary: Sampled 2-hour bars comparing coarse particulates (PM10 in ug/m3) against the Open-Meteo US AQI index.
        </figcaption>
      </figure>
    </div>
  );
}
