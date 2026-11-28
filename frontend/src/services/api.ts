import type {
  AIStatusResponse,
  AirQualityForecastResponse,
  AirQualitySummaryResponse,
  AssistantChatResponse,
  CommunityChallengeOut,
  CommunityListResponse,
  DailyRoutineOut,
  HealthResponse,
  ImpactRecordOut,
  ImpactSummaryResponse,
  IndoorAdvisorResponse,
  LocationCandidate,
  LocationSearchResponse,
  MobilityCompareResponse,
  SavedLocationOut,
  UserPreferencePayload,
} from "../types/api";

export function resolveApiBaseUrl(
  rawBaseUrl: string | undefined = import.meta.env.VITE_API_BASE_URL,
  isProd: boolean = import.meta.env.PROD
): string {
  const trimmed = (rawBaseUrl ?? "").trim().replace(/\/+$/, "");
  if (!trimmed) {
    return "/api/v1";
  }

  let normalized = trimmed;
  const isLocalHost = /^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/i.test(normalized);
  if (isProd && !isLocalHost && normalized.startsWith("http://")) {
    normalized = "https://" + normalized.slice("http://".length);
  }
  return normalized.endsWith("/api/v1") ? normalized : `${normalized}/api/v1`;
}

const API_BASE = resolveApiBaseUrl();

export class ApiClientError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function requestJson<T>(path: string, init?: RequestInit, timeoutMs = 30000): Promise<T> {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeoutMs);

  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
        ...(init?.headers ?? {}),
      },
    });
    if (!res.ok) {
      let detail = `Request failed (${res.status})`;
      try {
        const body = (await res.json()) as { detail?: string };
        if (body.detail) detail = body.detail;
      } catch {
        // Ignore parse failure
      }
      throw new ApiClientError(detail, res.status);
    }
    if (res.status === 204) {
      return undefined as T;
    }
    return (await res.json()) as T;
  } catch (err) {
    if (err instanceof ApiClientError) throw err;
    if (err instanceof DOMException && err.name === "AbortError") {
      throw new ApiClientError("Request timed out waiting for HawaSaathi backend.", 504);
    }
    throw new ApiClientError("Cannot reach HawaSaathi backend service.", 0);
  } finally {
    window.clearTimeout(timer);
  }
}

export const api = {
  getHealth: () => requestJson<HealthResponse>("/health", undefined, 25000),
  getAIStatus: () => requestJson<AIStatusResponse>("/ai/status"),

  getAirQuality: (params?: { latitude?: number; longitude?: number; location_name?: string; country_code?: string | null }) => {
    const qs = new URLSearchParams();
    if (params?.latitude !== undefined) qs.set("latitude", String(params.latitude));
    if (params?.longitude !== undefined) qs.set("longitude", String(params.longitude));
    if (params?.location_name) qs.set("location_name", params.location_name);
    if (params?.country_code) qs.set("country_code", params.country_code);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<AirQualitySummaryResponse>(`/air-quality${suffix}`);
  },

  getForecast: (params?: { latitude?: number; longitude?: number; location_name?: string }) => {
    const qs = new URLSearchParams();
    if (params?.latitude !== undefined) qs.set("latitude", String(params.latitude));
    if (params?.longitude !== undefined) qs.set("longitude", String(params.longitude));
    if (params?.location_name) qs.set("location_name", params.location_name);
    const suffix = qs.toString() ? `?${qs.toString()}` : "";
    return requestJson<AirQualityForecastResponse>(`/air-quality/forecast${suffix}`);
  },

  searchLocations: (q: string) => requestJson<LocationSearchResponse>(`/locations/search?q=${encodeURIComponent(q)}`),
  listSavedLocations: () => requestJson<SavedLocationOut[]>("/locations/saved"),
  saveLocation: (loc: LocationCandidate & { is_preferred?: boolean }) =>
    requestJson<SavedLocationOut>("/locations/saved", { method: "POST", body: JSON.stringify(loc) }),
  deleteSavedLocation: (id: number) => requestJson<void>(`/locations/saved/${id}`, { method: "DELETE" }),

  getPreferences: () => requestJson<UserPreferencePayload>("/preferences"),
  updatePreferences: (prefs: UserPreferencePayload) =>
    requestJson<UserPreferencePayload>("/preferences", { method: "PUT", body: JSON.stringify(prefs) }),

  listRoutines: () => requestJson<DailyRoutineOut[]>("/routines"),
  generateRoutine: (payload: {
    city: string;
    latitude: number;
    longitude: number;
    country_code?: string | null;
    occupation_lifestyle?: string;
    work_schedule?: string;
    school_schedule?: string | null;
    commute_mode?: string;
    daily_distance_km?: number;
    exercise_habit?: string;
    home_ventilation?: string;
    budget_preference?: string;
    vulnerability_note?: string | null;
  }) => requestJson<DailyRoutineOut>("/routines/generate", { method: "POST", body: JSON.stringify(payload) }, 45000),
  saveRoutine: (routine: DailyRoutineOut) =>
    requestJson<DailyRoutineOut>("/routines/save", { method: "POST", body: JSON.stringify(routine) }),
  deleteRoutine: (id: number) => requestJson<void>(`/routines/${id}`, { method: "DELETE" }),

  getIndoorRecommendations: (params: { budget: string; room?: string; latitude?: number; longitude?: number; location_name?: string }) => {
    const qs = new URLSearchParams({ budget: params.budget });
    if (params.room) qs.set("room", params.room);
    if (params.latitude !== undefined) qs.set("latitude", String(params.latitude));
    if (params.longitude !== undefined) qs.set("longitude", String(params.longitude));
    if (params.location_name) qs.set("location_name", params.location_name);
    return requestJson<IndoorAdvisorResponse>(`/indoor/recommendations?${qs.toString()}`);
  },

  compareMobility: (payload: {
    distance_km: number;
    trips_per_week: number;
    baseline_mode: string;
    pm2_5?: number | null;
    aqi?: number | null;
  }) => requestJson<MobilityCompareResponse>("/mobility/compare", { method: "POST", body: JSON.stringify(payload) }),

  getImpactSummary: (period: "daily" | "weekly" | "monthly") =>
    requestJson<ImpactSummaryResponse>(`/impact/summary?period=${period}`),
  recordImpact: (payload: {
    activity_type: string;
    baseline_mode: string;
    chosen_mode: string;
    distance_km: number;
    notes?: string;
  }) => requestJson<ImpactRecordOut>("/impact/record", { method: "POST", body: JSON.stringify(payload) }),
  deleteImpactRecord: (id: number) => requestJson<void>(`/impact/record/${id}`, { method: "DELETE" }),

  listCommunityChallenges: () => requestJson<CommunityListResponse>("/community/challenges"),
  joinCommunityChallenge: (payload: {
    challenge_id: number;
    region_label: string;
    action_note: string;
    actions_count: number;
  }) => requestJson<CommunityChallengeOut>("/community/challenges/join", { method: "POST", body: JSON.stringify(payload) }),

  askAssistant: (payload: { message: string; city?: string; latitude?: number; longitude?: number }) =>
    requestJson<AssistantChatResponse>("/assistant/chat", { method: "POST", body: JSON.stringify(payload) }, 45000),
};
