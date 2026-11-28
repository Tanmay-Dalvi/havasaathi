import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { QueryClient, QueryClientProvider, onlineManager } from "@tanstack/react-query";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AppRoutes } from "../src/App";
import { AppErrorBoundary } from "../src/components/AppErrorBoundary";
import { LocationMap } from "../src/components/LocationMap";
import { resolveApiBaseUrl } from "../src/services/api";

function mockFetchImplementation(url: string, init?: RequestInit) {
  if (url.endsWith("/api/v1/health")) {
    return Promise.resolve(
      new Response(JSON.stringify({ status: "ok", app: "HawaSaathi API", version: "1.0.0", database_ready: true, timestamp: "2026-11-28T06:00:00Z" }), {
        status: 200,
      })
    );
  }
  if (url.endsWith("/api/v1/ai/status")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          active_primary_mode: "deterministic",
          providers: [
            { name: "gemini", configured: false, circuit_state: "closed", status: "unconfigured", model: null, last_error: null },
            { name: "cloudflare", configured: false, circuit_state: "closed", status: "unconfigured", model: null, last_error: null },
            { name: "deterministic", configured: true, circuit_state: "closed", status: "always_available", model: "hawasaathi-rule-engine-v1", last_error: null },
          ],
          privacy_note: "Minimal non-sensitive context only.",
        }),
        { status: 200 }
      )
    );
  }
  if (url.endsWith("/api/v1/preferences")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          preferred_city: "Delhi",
          latitude: 28.6139,
          longitude: 77.209,
          country_code: "IN",
          occupation_lifestyle: "office_commuter",
          work_schedule: "09:00-18:00",
          school_schedule: null,
          commute_mode: "private_car",
          daily_distance_km: 12,
          exercise_habit: "morning_walk",
          home_ventilation: "natural_windows",
          household_equipment: ["exhaust_fan"],
          budget_preference: "low",
          vulnerability_note: null,
        }),
        { status: 200 }
      )
    );
  }
  if (url.startsWith("/api/v1/locations/saved")) {
    return Promise.resolve(
      new Response(
        JSON.stringify([{ id: 1, name: "Delhi", admin1: "Delhi", country: "India", country_code: "IN", latitude: 28.61, longitude: 77.21, timezone: "Asia/Kolkata", is_preferred: true }]),
        { status: 200 }
      )
    );
  }
  if (url.startsWith("/api/v1/air-quality/forecast")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          location_name: "Delhi",
          hourly: [
            { timestamp: "2026-11-28T13:00", pm2_5: 130, pm10: 170, no2: 40, o3: 30, us_aqi: 190, european_aqi: 95, is_forecast: true },
            { timestamp: "2026-11-28T14:00", pm2_5: 125, pm10: 165, no2: 38, o3: 32, us_aqi: 185, european_aqi: 92, is_forecast: true },
          ],
          clean_air_windows: [
            {
              start_time: "2026-11-28T13:00",
              end_time: "2026-11-28T14:00",
              expected_pm2_5_avg: 127.5,
              expected_pm10_avg: 167.5,
              expected_aqi_avg: 188,
              suitability: "avoid_outdoor_exertion",
              reason: "Forecast PM2.5 remains high.",
              recommended_activities: ["Essential sheltered transit only"],
              alternative_activity: "Indoor stretching.",
              disclaimer: "Relative planning suggestion, not a safety guarantee.",
            },
          ],
          window_status_message: "Identified 1 lowest-PM2.5 window.",
          provenance: {
            source_name: "Open-Meteo Air Quality API (CAMS Model)",
            source_type: "modelled_grid",
            scale: "us_aqi",
            observation_timestamp: "2026-11-28T12:00",
            fetched_at: "2026-11-28T12:00:00Z",
            is_stale: false,
            freshness_label: "Cached/live within 15m TTL",
            methodology: "CAMS modelled grid",
            limitations: "Not a station measurement.",
          },
        }),
        { status: 200 }
      )
    );
  }
  if (url.startsWith("/api/v1/air-quality")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          location_name: "Delhi",
          country_code: "IN",
          latitude: 28.61,
          longitude: 77.21,
          primary_aqi: 245,
          primary_aqi_label: "Poor (Indicative CPCB-scale)",
          primary_aqi_scale: "indicative_modelled_cpcb",
          us_aqi: 220,
          european_aqi: 105,
          cpcb_indicative_aqi: 245,
          cpcb_status_note: "Indicative CPCB-scale estimate from Open-Meteo CAMS.",
          severity: "poor",
          dominant_pollutant: "pm2_5",
          pollutants: [
            { key: "pm2_5", label: "PM2.5", value: 165, unit: "ug/m3", who_24h_guideline: 15, exceeds_who: true, sub_index_cpcb_indicative: 245 },
          ],
          weather: {
            temperature_c: 13,
            relative_humidity_pct: 74,
            wind_speed_kmh: 4.5,
            dispersion_note: "Low winter wind.",
            provider: "met_norway",
            provider_name: "MET Norway Locationforecast 2.0",
            attribution: "Weather forecast data from MET Norway (CC BY 4.0)",
            license_url: "https://creativecommons.org/licenses/by/4.0/",
            observation_timestamp: "2026-11-28T12:00:00Z",
          },
          recommendations: ["Avoid outdoor jogging."],
          safety_advisory: "High health risk for sensitive groups.",
          provenance: {
            source_name: "Open-Meteo Air Quality API (CAMS Model)",
            source_type: "modelled_grid",
            scale: "indicative_modelled_cpcb",
            observation_timestamp: "2026-11-28T12:00",
            fetched_at: "2026-11-28T12:00:00Z",
            is_stale: false,
            freshness_label: "Cached/live within 15m TTL",
            methodology: "Gridded CAMS model",
            limitations: "Not a physical CPCB monitoring station.",
          },
        }),
        { status: 200 }
      )
    );
  }
  if (url.endsWith("/api/v1/routines") && (!init || init.method !== "POST")) {
    return Promise.resolve(new Response(JSON.stringify([]), { status: 200 }));
  }
  if (url.endsWith("/api/v1/routines/generate")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          title: "Delhi Clean-Air Family Plan",
          city: "Delhi",
          aqi_context: 245,
          aqi_scale: "indicative_modelled_cpcb",
          intelligence_mode: "deterministic",
          safety_override_applied: true,
          summary: "Deterministic plan for Delhi.",
          activities: [
            {
              time_slot: "06:30",
              period: "morning",
              title: "Morning Adjustment",
              recommendation: "Stay indoors for mobility exercises.",
              rationale: "PM2.5 is elevated.",
              indoor_alternative: "Indoor stretching.",
              safety_priority: "high_alert",
              completed: false,
            },
          ],
        }),
        { status: 200 }
      )
    );
  }
  if (url.endsWith("/api/v1/mobility/compare")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          distance_km: 12,
          trips_per_week: 10,
          baseline_mode: "private_car",
          smog_safety_override: true,
          safety_banner: "Health Safety Priority Active: Outdoor walking and cycling are NOT recommended.",
          formula_explanation: "Distance x WTW Factor",
          options: [
            {
              mode: "metro",
              label: "Metro / Urban Rail",
              tailpipe_g_co2e_per_pkm: 0,
              wtw_g_co2e_per_pkm: 15.5,
              trip_emissions_g_co2e: 186,
              weekly_avoided_vs_baseline_g_co2e: 23220,
              estimated_travel_minutes: 23,
              health_safety_status: "recommended",
              safety_note: "Enclosed cabin.",
              factor_source: "UK DESNZ/DEFRA",
              assumptions: "Urban rail",
              uncertainty: "+-35%",
            },
          ],
        }),
        { status: 200 }
      )
    );
  }
  if (url.startsWith("/api/v1/impact/summary")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          period: "weekly",
          total_avoided_kg_co2e: 1.935,
          sustainable_trips_count: 1,
          carpool_trips_count: 0,
          public_transit_trips_count: 1,
          avoided_private_vehicle_trips: 1,
          household_actions_count: 0,
          methodology: "Baseline minus Alternative",
          uncertainty_note: "+-30%",
          disclaimer: "Does not equate to citywide AQI change.",
          trend: [{ date: "2026-11-28", avoided_kg_co2e: 1.935, trips_count: 1 }],
          recent_records: [],
        }),
        { status: 200 }
      )
    );
  }
  if (url.endsWith("/api/v1/community/challenges")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          challenges: [
            {
              id: 1,
              slug: "school-carpool-week",
              title: "School Carpool Clean-Air Challenge",
              category: "clean_commute",
              description: "Share rides safely during winter smog episodes.",
              target_actions: 50,
              current_actions: 10,
              is_sample: true,
              sample_notice: "Seeded starter template.",
            },
          ],
          recent_local_actions: [],
          privacy_notice: "Coarse zone labels only.",
        }),
        { status: 200 }
      )
    );
  }
  if (url.endsWith("/api/v1/assistant/chat")) {
    return Promise.resolve(
      new Response(
        JSON.stringify({
          reply: "In Delhi, PM2.5 is 165 ug/m3. Outdoor walks are NOT recommended right now.",
          action_items: ["Move exercise indoors."],
          intelligence_mode: "deterministic",
          safety_override_applied: true,
          data_freshness: "Open-Meteo CAMS | Cached/live",
          sources: ["WHO (2021)"],
          disclaimer: "Not medical advice.",
        }),
        { status: 200 }
      )
    );
  }
  return Promise.resolve(new Response(JSON.stringify({}), { status: 200 }));
}

function renderApp(initialRoute = "/") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[initialRoute]}>
        <AppRoutes />
      </MemoryRouter>
    </QueryClientProvider>
  );
}

describe("HawaSaathi Frontend", () => {
  beforeEach(() => {
    onlineManager.setOnline(true);
    window.dispatchEvent(new Event("online"));
    vi.stubGlobal("fetch", vi.fn((input: RequestInfo | URL, init?: RequestInit) => mockFetchImplementation(String(input), init)));
  });

  it("renders dashboard provenance, AQI severity, weather attribution, and accessibility landmarks", async () => {
    renderApp("/");
    expect(screen.getByText("Skip to main content")).toBeInTheDocument();
    expect(await screen.findByText(/Open-Meteo Air Quality API/i)).toBeInTheDocument();
    expect(await screen.findByText(/Poor \(Indicative CPCB-scale\)/i)).toBeInTheDocument();
    expect(await screen.findByText(/Weather forecast data from MET Norway/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /CC BY 4\.0 License/i })).toHaveAttribute(
      "href",
      "https://creativecommons.org/licenses/by/4.0/"
    );
    expect(screen.getByText(/AI Mode: Deterministic Local/i)).toBeInTheDocument();
  });

  it("supports generating and editing a personalized routine on Daily Planner", async () => {
    const user = userEvent.setup();
    renderApp("/planner");
    const btn = await screen.findByRole("button", { name: /Generate Personalized Routine/i });
    await user.click(btn);
    expect(await screen.findByDisplayValue("Delhi Clean-Air Family Plan")).toBeInTheDocument();
    const textarea = screen.getByLabelText(/Actionable Recommendation/i);
    await user.clear(textarea);
    await user.type(textarea, "Edited indoor yoga session.");
    expect(textarea).toHaveValue("Edited indoor yoga session.");
  });

  it("displays smog safety override on Smart Mobility and validates inputs", async () => {
    const user = userEvent.setup();
    renderApp("/mobility");
    expect(await screen.findByText(/Health Safety Priority Active/i)).toBeInTheDocument();
    const distInput = screen.getByLabelText(/Distance \(km\)/i);
    await user.clear(distInput);
    await user.type(distInput, "0");
    await user.click(screen.getByRole("button", { name: /Compare Modes/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/greater than 0/i);
  });

  it("validates Impact Tracker form and renders methodology", async () => {
    const user = userEvent.setup();
    renderApp("/impact");
    expect(await screen.findByText(/1.935 kg/i)).toBeInTheDocument();
    const dist = screen.getByLabelText(/Distance \(km\)/i);
    await user.clear(dist);
    await user.type(dist, "-5");
    await user.click(screen.getByRole("button", { name: /Record Activity/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/cannot be negative/i);
  });

  it("runs contextual AI Assistant and shows deterministic mode + safety rule", async () => {
    const user = userEvent.setup();
    renderApp("/assistant");
    const starter = await screen.findByRole("button", { name: /Is it a good time to go for a morning walk\?/i });
    await user.click(starter);
    await waitFor(() => {
      expect(screen.getByText(/Outdoor walks are NOT recommended right now/i)).toBeInTheDocument();
    });
    expect(screen.getByText(/Intelligence Mode: deterministic/i)).toBeInTheDocument();
  });

  it("shows independent Browser Offline status when offline event fires", async () => {
    renderApp("/");
    expect(await screen.findByText(/Browser Online/i)).toBeInTheDocument();
    await act(async () => {
      window.dispatchEvent(new Event("offline"));
    });
    expect(await screen.findByText(/Browser Offline/i)).toBeInTheDocument();
  });

  it("renders accessible Community challenge progress bars and validates submissions", async () => {
    const user = userEvent.setup();
    renderApp("/community");
    const bar = await screen.findByRole(
      "progressbar",
      { name: /School Carpool Clean-Air Challenge completion progress/i },
      { timeout: 3000 }
    );
    expect(bar).toHaveAttribute("aria-valuenow", "20");
    expect(bar).toHaveAttribute("aria-valuemin", "0");
    expect(bar).toHaveAttribute("aria-valuemax", "100");
    await user.click(screen.getByRole("button", { name: /Submit Collective Action/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/Describe your clean-air action/i);
  });

  it("toggles mobile navigation drawer and closes it on Escape", async () => {
    const user = userEvent.setup();
    renderApp("/");
    const toggle = await screen.findByRole("button", { name: /Open navigation menu/i });
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    await user.click(toggle);
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    await user.keyboard("{Escape}");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
  });

  it("renders LocationMap zone safely without HTML injection in Leaflet popup", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <LocationMap
        latitude={28.61}
        longitude={77.21}
        locationName={'<img src=x onerror="alert(1)">'}
        aqiLabel="Poor <script>bad</script>"
      />
    );
    expect(screen.getByRole("region", { name: /Approximate modelled air-quality zone map/i })).toBeInTheDocument();
    const zonePath = container.querySelector("path.leaflet-interactive");
    expect(zonePath).not.toBeNull();
    await user.click(zonePath!);
    const popup = await screen.findByText(/Approximate modelled grid zone/i);
    expect(popup.textContent).toContain('<img src=x onerror="alert(1)">');
    expect(popup.textContent).toContain("Poor <script>bad</script>");
    expect(popup.querySelector('img[src="x"]')).toBeNull();
    expect(popup.querySelector("script")).toBeNull();
  });

  it("renders accessible error boundary recovery UI when a child throws", () => {
    const errSpy = vi.spyOn(console, "error").mockImplementation(() => {});
    const Broken = () => {
      throw new Error("Chunk failure");
    };
    render(
      <AppErrorBoundary>
        <Broken />
      </AppErrorBoundary>
    );
    expect(screen.getByRole("alert")).toHaveTextContent(/Unable to load this view/i);
    expect(screen.getByRole("button", { name: /Reload Application/i })).toBeInTheDocument();
    errSpy.mockRestore();
  });

  it("resolves local proxy and HTTPS production API base URLs properly", () => {
    expect(resolveApiBaseUrl(undefined, false)).toBe("/api/v1");
    expect(resolveApiBaseUrl("", true)).toBe("/api/v1");
    expect(resolveApiBaseUrl("http://hawasaathi-api.onrender.com/", true)).toBe(
      "https://hawasaathi-api.onrender.com/api/v1"
    );
    expect(resolveApiBaseUrl("https://hawasaathi-api.onrender.com", true)).toBe(
      "https://hawasaathi-api.onrender.com/api/v1"
    );
    expect(resolveApiBaseUrl("http://127.0.0.1:8000", false)).toBe("http://127.0.0.1:8000/api/v1");
  });
});
