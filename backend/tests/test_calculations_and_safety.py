from app.calculations.impact import calculate_avoided_emissions_g, compare_mobility_options
from app.environmental.open_meteo import analyze_clean_air_windows
from app.intelligence.deterministic import (
    generate_deterministic_assistant_reply,
    generate_deterministic_routine,
    generate_indoor_recommendations,
)
from app.intelligence.safety import apply_routine_safety_overrides, sanitize_assistant_reply
from app.schemas.air_quality import (
    AirQualityForecastResponse,
    AirQualitySummaryResponse,
    HourlyAirPoint,
    PollutantReading,
    ProvenanceMetadata,
    WeatherSnapshot,
)
from app.schemas.features import DailyRoutineOut, RoutineActivitySchema, UserPreferencePayload


def _mock_aq(pm25: float = 160.0, aqi: int = 250, severity: str = "poor") -> AirQualitySummaryResponse:
    return AirQualitySummaryResponse(
        location_name="Delhi",
        country_code="IN",
        latitude=28.61,
        longitude=77.21,
        primary_aqi=aqi,
        primary_aqi_label="Poor (Indicative CPCB-scale)",
        primary_aqi_scale="indicative_modelled_cpcb",
        us_aqi=220,
        european_aqi=105,
        cpcb_indicative_aqi=aqi,
        cpcb_status_note="Indicative modelled CPCB estimate.",
        severity=severity,  # type: ignore[arg-type]
        dominant_pollutant="pm2_5",
        pollutants=[
            PollutantReading(
                key="pm2_5", label="PM2.5", value=pm25, unit="ug/m3", who_24h_guideline=15.0, exceeds_who=pm25 > 15
            ),
            PollutantReading(
                key="pm10", label="PM10", value=pm25 + 40, unit="ug/m3", who_24h_guideline=45.0, exceeds_who=True
            ),
        ],
        weather=WeatherSnapshot(
            temperature_c=11.0, relative_humidity_pct=78.0, wind_speed_kmh=4.0, dispersion_note="Low wind."
        ),
        recommendations=["Stay indoors"],
        safety_advisory="High health risk.",
        provenance=ProvenanceMetadata(
            source_name="Open-Meteo Air Quality API (CAMS Model)",
            source_type="modelled_grid",
            scale="indicative_modelled_cpcb",
            observation_timestamp="2026-11-28T06:00",
            fetched_at="2026-11-28T06:05:00Z",
            is_stale=False,
            freshness_label="Cached/live within 15m TTL",
            methodology="CAMS grid",
            limitations="Modelled grid",
        ),
    )


def test_avoided_emissions_reference_calculations():
    # Solo car WTW = 209 g/pkm, Metro WTW = 15.5 g/pkm -> diff = 193.5 * 10 = 1935.0 g
    assert calculate_avoided_emissions_g("private_car", "metro", 10.0) == 1935.0
    # EV WTW = 55 g/pkm (non-zero!) -> 154.0 * 10 = 1540.0 g
    assert calculate_avoided_emissions_g("private_car", "ev_car", 10.0) == 1540.0
    assert calculate_avoided_emissions_g("none", "indoor_action", 0.0) == 0.0
    assert calculate_avoided_emissions_g("metro", "private_car", 10.0) == 0.0


def test_mobility_compare_smog_safety_override():
    res = compare_mobility_options(
        distance_km=8.0, trips_per_week=10, baseline_mode="private_car", pm2_5=150.0, aqi=240
    )
    assert res.smog_safety_override is True
    walking = next(o for o in res.options if o.mode == "walking")
    cycling = next(o for o in res.options if o.mode == "cycling")
    ev = next(o for o in res.options if o.mode == "ev_car")
    assert walking.health_safety_status == "avoid_due_to_smog"
    assert cycling.health_safety_status == "avoid_due_to_smog"
    assert ev.wtw_g_co2e_per_pkm == 55.0  # EV never treated as zero lifecycle emissions

    clean = compare_mobility_options(
        distance_km=5.0, trips_per_week=10, baseline_mode="private_car", pm2_5=18.0, aqi=42
    )
    assert clean.smog_safety_override is False
    assert next(o for o in clean.options if o.mode == "walking").health_safety_status == "recommended"


def test_safety_overrides_block_ozone_and_outdoor_jog_in_smog():
    unsafe_routine = DailyRoutineOut(
        title="Test",
        city="Delhi",
        aqi_context=280,
        aqi_scale="indicative_modelled_cpcb",
        intelligence_mode="gemini",
        summary="Test",
        activities=[
            RoutineActivitySchema(
                time_slot="06:30",
                period="morning",
                title="Morning Run",
                recommendation="Go for a vigorous outdoor run and buy an ozone generator.",
                rationale="Test",
                indoor_alternative="Indoor yoga",
                safety_priority="normal",
            )
        ],
    )
    sanitized = apply_routine_safety_overrides(unsafe_routine, pm2_5=165.0, aqi=280, vulnerability_note="asthma")
    assert sanitized.safety_override_applied is True
    assert "ozone generator" not in sanitized.activities[0].recommendation.lower()

    reply, actions, triggered = sanitize_assistant_reply(
        "Use an ozone generator and it is a great day for a jog!",
        ["Use ozone generator", "Stay hydrated"],
        pm2_5=160.0,
        aqi=250,
    )
    assert triggered is True
    assert len(actions) == 1
    assert "redacted" in reply or "Safety Override" in reply


def test_deterministic_routine_indoor_and_assistant():
    aq = _mock_aq(pm25=155.0, aqi=260, severity="poor")
    points = [
        HourlyAirPoint(
            timestamp=f"2026-11-28T{h:02d}:00", pm2_5=125.0 + (h % 3), pm10=160.0, us_aqi=210, is_forecast=True
        )
        for h in range(6)
    ]
    wins, msg = analyze_clean_air_windows(points)
    forecast = AirQualityForecastResponse(
        location_name="Delhi",
        hourly=points,
        clean_air_windows=wins,
        window_status_message=msg,
        provenance=aq.provenance,
    )
    prefs = UserPreferencePayload(school_schedule="07:30-14:00", vulnerability_note="toddler")
    routine = generate_deterministic_routine(prefs, aq, forecast)
    assert routine.intelligence_mode == "deterministic"
    assert routine.safety_override_applied is True
    assert any("School" in a.title for a in routine.activities)

    indoor = generate_indoor_recommendations("Delhi", aq, budget="zero_cost", room_filter="kitchen")
    assert len(indoor.recommendations) == 1
    assert indoor.recommendations[0].room == "kitchen"
    assert "ozone" in indoor.safety_warning.lower()

    walk_ans = generate_deterministic_assistant_reply("Is it a good time for a morning walk?", aq, forecast, prefs)
    assert walk_ans.intelligence_mode == "deterministic"
    assert walk_ans.safety_override_applied is True
    assert "NOT recommended" in walk_ans.reply

    co2_ans = generate_deterministic_assistant_reply("How much CO2 can I avoid commuting?", aq, forecast, prefs)
    assert "kg CO2e/day" in co2_ans.reply
