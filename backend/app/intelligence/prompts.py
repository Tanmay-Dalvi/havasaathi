import json

from app.schemas.air_quality import AirQualityForecastResponse, AirQualitySummaryResponse
from app.schemas.features import UserPreferencePayload

ROUTINE_SYSTEM_PROMPT = """You are HawaSaathi's environmental planning engine.
Return ONLY valid JSON matching:
{
  "title": "string",
  "summary": "string",
  "activities": [
    {
      "time_slot": "HH:MM",
      "period": "morning|afternoon|evening",
      "title": "string",
      "recommendation": "string",
      "rationale": "string",
      "indoor_alternative": "string",
      "safety_priority": "normal|caution|high_alert"
    }
  ]
}
Rules:
- Never diagnose medical conditions or prescribe medication.
- Never recommend ozone generators or sealing gas/fuel combustion vents.
- Never recommend outdoor running or cycling when PM2.5 >= 120 ug/m3 or AQI >= 200.
- Ground all air-quality numbers strictly in the provided JSON context; do not invent AQI or weather readings."""

ASSISTANT_SYSTEM_PROMPT = """You are HawaSaathi, a clean-air & winter smog decision-support assistant.
Return ONLY valid JSON matching:
{
  "reply": "concise factual guidance referencing the provided AQ numbers and data freshness",
  "action_items": ["action 1", "action 2", "action 3"]
}
Rules:
- Use ONLY the environmental readings supplied in the context; never fabricate AQI, weather, or emission savings.
- Never give medical diagnoses, prescriptions, or guaranteed safety promises.
- Never recommend ozone generators or sealing combustion appliances.
- If PM2.5 >= 120 ug/m3 or AQI >= 200, advise against outdoor exertion."""


def build_minimal_routine_prompt(
    prefs: UserPreferencePayload,
    aq: AirQualitySummaryResponse,
    forecast: AirQualityForecastResponse | None,
) -> str:
    # Privacy minimization: omit exact lat/lon and personal vulnerability free-text if sensitive.
    pm25 = next((p.value for p in aq.pollutants if p.key == "pm2_5"), None)
    pm10 = next((p.value for p in aq.pollutants if p.key == "pm10"), None)
    best_win = forecast.clean_air_windows[0].model_dump() if forecast and forecast.clean_air_windows else None
    context = {
        "city": prefs.preferred_city,
        "aqi": aq.primary_aqi,
        "aqi_scale": aq.primary_aqi_scale,
        "severity": aq.severity,
        "pm2_5_ug_m3": pm25,
        "pm10_ug_m3": pm10,
        "wind_kmh": aq.weather.wind_speed_kmh,
        "best_clean_air_window": best_win,
        "lifestyle": prefs.occupation_lifestyle,
        "work_schedule": prefs.work_schedule,
        "has_school_schedule": bool(prefs.school_schedule),
        "commute_mode": prefs.commute_mode,
        "daily_distance_km": prefs.daily_distance_km,
        "exercise_habit": prefs.exercise_habit,
        "budget": prefs.budget_preference,
        "has_sensitive_household_member": bool(prefs.vulnerability_note),
    }
    return f"Generate a practical daily clean-air routine for this context:\n{json.dumps(context)}"


def build_minimal_assistant_prompt(
    user_message: str,
    aq: AirQualitySummaryResponse,
    forecast: AirQualityForecastResponse | None,
    prefs: UserPreferencePayload,
) -> str:
    pollutant_map = {p.key: p.value for p in aq.pollutants}
    windows = [w.model_dump() for w in (forecast.clean_air_windows[:2] if forecast else [])]
    context = {
        "city": aq.location_name,
        "primary_aqi": aq.primary_aqi,
        "aqi_label": aq.primary_aqi_label,
        "aqi_scale": aq.primary_aqi_scale,
        "severity": aq.severity,
        "pollutants_ug_m3": pollutant_map,
        "weather": aq.weather.model_dump(),
        "provenance": aq.provenance.source_name,
        "observation_timestamp": aq.provenance.observation_timestamp,
        "is_stale": aq.provenance.is_stale,
        "clean_air_windows": windows,
        "commute_mode": prefs.commute_mode,
        "daily_distance_km": prefs.daily_distance_km,
        "budget": prefs.budget_preference,
    }
    return f"Context:\n{json.dumps(context)}\n\nUser Question:\n{user_message}"
