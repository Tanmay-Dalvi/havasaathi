export type IntelligenceMode = "gemini" | "cloudflare" | "deterministic";

export type SeverityLevel =
  | "good"
  | "satisfactory"
  | "moderate"
  | "poor"
  | "very_poor"
  | "severe"
  | "unavailable";

export interface ProvenanceMetadata {
  source_name: string;
  source_type: "modelled_grid" | "official_station" | "indicative_estimate" | "sample_fallback" | "unavailable";
  scale: string;
  observation_timestamp: string | null;
  fetched_at: string;
  is_stale: boolean;
  freshness_label: string;
  methodology: string;
  limitations: string;
}

export interface HealthResponse {
  status: "ok" | "degraded";
  app: string;
  version: string;
  database_ready: boolean;
  timestamp: string;
}

export interface PollutantReading {
  key: string;
  label: string;
  value: number | null;
  unit: string;
  who_24h_guideline: number | null;
  exceeds_who: boolean | null;
  sub_index_cpcb_indicative: number | null;
}

export interface WeatherSnapshot {
  temperature_c: number | null;
  relative_humidity_pct: number | null;
  wind_speed_kmh: number | null;
  dispersion_note: string;
  provider?: "open_meteo" | "met_norway" | "unavailable" | null;
  provider_name?: string | null;
  attribution?: string | null;
  license_url?: string | null;
  observation_timestamp?: string | null;
}

export interface AirQualitySummaryResponse {
  location_name: string;
  country_code: string | null;
  latitude: number;
  longitude: number;
  primary_aqi: number | null;
  primary_aqi_label: string;
  primary_aqi_scale: string;
  us_aqi: number | null;
  european_aqi: number | null;
  cpcb_indicative_aqi: number | null;
  cpcb_status_note: string;
  severity: SeverityLevel;
  dominant_pollutant: string | null;
  pollutants: PollutantReading[];
  weather: WeatherSnapshot;
  recommendations: string[];
  safety_advisory: string;
  provenance: ProvenanceMetadata;
}

export interface HourlyAirPoint {
  timestamp: string;
  pm2_5: number | null;
  pm10: number | null;
  no2: number | null;
  o3: number | null;
  us_aqi: number | null;
  european_aqi: number | null;
  is_forecast: boolean;
}

export interface CleanAirWindow {
  start_time: string;
  end_time: string;
  expected_pm2_5_avg: number | null;
  expected_pm10_avg: number | null;
  expected_aqi_avg: number | null;
  suitability: "relatively_better" | "caution_only" | "avoid_outdoor_exertion";
  reason: string;
  recommended_activities: string[];
  alternative_activity: string;
  disclaimer: string;
}

export interface AirQualityForecastResponse {
  location_name: string;
  hourly: HourlyAirPoint[];
  clean_air_windows: CleanAirWindow[];
  window_status_message: string;
  provenance: ProvenanceMetadata;
}

export interface LocationCandidate {
  name: string;
  admin1?: string | null;
  country: string;
  country_code?: string | null;
  latitude: number;
  longitude: number;
  timezone: string;
}

export interface LocationSearchResponse {
  query: string;
  results: LocationCandidate[];
  source: string;
  message?: string | null;
}

export interface SavedLocationOut extends LocationCandidate {
  id: number;
  is_preferred: boolean;
}

export interface UserPreferencePayload {
  preferred_city: string;
  latitude: number;
  longitude: number;
  country_code: string;
  occupation_lifestyle: string;
  work_schedule: string;
  school_schedule: string | null;
  commute_mode: string;
  daily_distance_km: number;
  exercise_habit: string;
  home_ventilation: string;
  household_equipment: string[];
  budget_preference: "zero_cost" | "low" | "moderate" | "flexible";
  vulnerability_note: string | null;
}

export interface RoutineActivity {
  id?: number;
  time_slot: string;
  period: "morning" | "afternoon" | "evening";
  title: string;
  recommendation: string;
  rationale: string;
  indoor_alternative: string;
  safety_priority: "normal" | "caution" | "high_alert";
  completed: boolean;
}

export interface DailyRoutineOut {
  id?: number;
  title: string;
  city: string;
  aqi_context: number | null;
  aqi_scale: string;
  intelligence_mode: IntelligenceMode;
  safety_override_applied: boolean;
  summary: string;
  activities: RoutineActivity[];
  created_at?: string | null;
}

export interface IndoorRecommendationItem {
  room: "bedroom" | "living_room" | "kitchen" | "study_room" | "childrens_room";
  title: string;
  action: string;
  why_it_matters: string;
  mechanism: string;
  cost_category: "zero_cost" | "low" | "moderate" | "investment";
  difficulty: "easy" | "moderate" | "technical";
  limitations: string;
  expected_benefit: string;
}

export interface IndoorAdvisorResponse {
  city: string;
  outdoor_pm2_5: number | null;
  outdoor_aqi: number | null;
  ventilation_verdict: string;
  safety_warning: string;
  recommendations: IndoorRecommendationItem[];
  sources: string[];
}

export interface MobilityOptionOut {
  mode: string;
  label: string;
  tailpipe_g_co2e_per_pkm: number;
  wtw_g_co2e_per_pkm: number | null;
  trip_emissions_g_co2e: number;
  weekly_avoided_vs_baseline_g_co2e: number | null;
  estimated_travel_minutes: number;
  health_safety_status: "recommended" | "caution" | "avoid_due_to_smog";
  safety_note: string;
  factor_source: string;
  assumptions: string;
  uncertainty: string;
}

export interface MobilityCompareResponse {
  distance_km: number;
  trips_per_week: number;
  baseline_mode: string;
  smog_safety_override: boolean;
  safety_banner: string;
  formula_explanation: string;
  options: MobilityOptionOut[];
}

export interface ImpactRecordOut {
  id: number;
  activity_type: string;
  baseline_mode: string;
  chosen_mode: string;
  distance_km: number;
  estimated_avoided_g_co2e: number;
  notes: string | null;
  recorded_at: string;
}

export interface ImpactTrendPoint {
  date: string;
  avoided_kg_co2e: number;
  trips_count: number;
}

export interface ImpactSummaryResponse {
  period: "daily" | "weekly" | "monthly";
  total_avoided_kg_co2e: number;
  sustainable_trips_count: number;
  carpool_trips_count: number;
  public_transit_trips_count: number;
  avoided_private_vehicle_trips: number;
  household_actions_count: number;
  methodology: string;
  uncertainty_note: string;
  disclaimer: string;
  trend: ImpactTrendPoint[];
  recent_records: ImpactRecordOut[];
}

export interface CommunityChallengeOut {
  id: number;
  slug: string;
  title: string;
  category: string;
  description: string;
  target_actions: number;
  current_actions: number;
  is_sample: boolean;
  sample_notice: string | null;
}

export interface CommunityLocalAction {
  id: number;
  challenge_id: number;
  region_label: string;
  action_note: string;
  actions_count: number;
  created_at: string;
}

export interface CommunityListResponse {
  challenges: CommunityChallengeOut[];
  recent_local_actions: CommunityLocalAction[];
  privacy_notice: string;
}

export interface AssistantChatResponse {
  reply: string;
  action_items: string[];
  intelligence_mode: IntelligenceMode;
  safety_override_applied: boolean;
  data_freshness: string;
  sources: string[];
  disclaimer: string;
}

export interface ProviderHealthOut {
  name: IntelligenceMode;
  configured: boolean;
  circuit_state: string;
  status: "ready" | "unconfigured" | "degraded" | "open_circuit" | "always_available";
  model: string | null;
  last_error: string | null;
}

export interface AIStatusResponse {
  active_primary_mode: IntelligenceMode;
  providers: ProviderHealthOut[];
  privacy_note: string;
}
