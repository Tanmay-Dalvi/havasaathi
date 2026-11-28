from typing import Literal

from app.schemas.air_quality import CleanAirWindow, HourlyAirPoint

Suitability = Literal["relatively_better", "caution_only", "avoid_outdoor_exertion"]

WHO_24H_GUIDELINES: dict[str, float] = {
    "pm2_5": 15.0,
    "pm10": 45.0,
    "no2": 25.0,
    "o3": 100.0,  # 8-hr daily max
    "so2": 40.0,
    "co": 4000.0,  # 4 mg/m3 = 4000 ug/m3
}


def _mean_non_null(values: list[float | None]) -> float | None:
    clean = [v for v in values if v is not None]
    if not clean:
        return None
    return round(sum(clean) / len(clean), 2)


def _dispersion_note(wind_kmh: float | None, humidity_pct: float | None, temp_c: float | None) -> str:
    if wind_kmh is None:
        return "Meteorological dispersion data unavailable."
    if wind_kmh < 6.0 and (temp_c is not None and temp_c <= 18.0):
        return (
            f"Low wind ({wind_kmh:.1f} km/h) and cool air ({temp_c:.1f}°C) increase winter "
            "surface inversion risk, trapping pollutants near ground level."
        )
    if wind_kmh < 8.0:
        return f"Light winds ({wind_kmh:.1f} km/h) provide limited pollution dispersion."
    if humidity_pct is not None and humidity_pct >= 80.0:
        return (
            f"High relative humidity ({humidity_pct:.0f}%) with {wind_kmh:.1f} km/h wind can "
            "worsen winter haze and aerosol accumulation."
        )
    return f"Moderate-to-brisk wind ({wind_kmh:.1f} km/h) assists pollutant dispersion."


def _build_recommendations(severity: str, pm2_5: float | None, wind_kmh: float | None) -> tuple[list[str], str]:
    if severity in ("severe", "very_poor") or (pm2_5 is not None and pm2_5 >= 120):
        return (
            [
                "Avoid outdoor jogging, brisk walks, and prolonged outdoor exertion.",
                "Keep exterior doors and windows closed during peak smog hours; run HEPA filtration if available.",
                "If outdoor travel is unavoidable, wear a properly fitted N95/FFP2 respirator.",
                "Switch outdoor school or family workouts to low-dust indoor spaces.",
            ],
            "High health risk: children, older adults, pregnant individuals, and people with asthma or heart/lung disease should stay indoors as much as possible.",
        )
    if severity == "poor" or (pm2_5 is not None and pm2_5 >= 60):
        return (
            [
                "Reduce prolonged or vigorous outdoor exertion, especially near traffic corridors.",
                "Prefer public transit or carpooling over walking/cycling along busy roads.",
                "Keep kitchen exhaust running while cooking and delay window opening until cleaner afternoon hours.",
            ],
            "Elevated pollution: sensitive groups may experience respiratory irritation; monitor symptoms and limit outdoor intensity.",
        )
    if severity == "moderate" or (pm2_5 is not None and pm2_5 >= 30):
        return (
            [
                "Prefer low-traffic routes and schedule outdoor errands during lower-PM2.5 windows.",
                "Briefly cross-ventilate indoors only when outdoor PM2.5 dips below indoor smoke sources.",
                "Sensitive family members should carry prescribed inhalers and watch for throat/eye irritation.",
            ],
            "Moderate pollution: generally tolerable for brief errands, though sensitive groups should pace vigorous outdoor exercise.",
        )
    if severity == "unavailable":
        return (
            [
                "Live air-quality telemetry is currently unreachable; avoid assuming outdoor air is clean during winter mornings/evenings.",
                "Use indoor kitchen exhaust while cooking and check local advisories before strenuous outdoor activity.",
            ],
            "Data unavailable: apply precautionary exposure limits if visible haze or smoke odor is present.",
        )
    wind_tip = (
        "Good window for brief natural cross-ventilation."
        if wind_kmh is None or wind_kmh >= 6.0
        else "Ventilate briefly, as calm winds can still allow local traffic buildup."
    )
    return (
        [
            "Conditions are comparatively favorable for routine outdoor walks and errands.",
            wind_tip,
            "Continue low-emission transit choices to keep neighborhood exposure down.",
        ],
        "Lower relative pollution today; individuals with severe respiratory sensitivity should still listen to symptoms.",
    )


def _classify_window(pm25_avg: float, aqi_avg: int | None) -> tuple[Suitability, str, list[str], str]:
    if pm25_avg >= 120 or (aqi_avg is not None and aqi_avg >= 200):
        return (
            "avoid_outdoor_exertion",
            (
                f"Forecast PM2.5 remains high (~{pm25_avg} ug/m3); even the lowest window is unsafe for "
                "strenuous outdoor exercise."
            ),
            ["Essential sheltered transit only", "Short N95-protected errands if unavoidable"],
            "Indoor stretching, yoga, or air-filtered indoor family play.",
        )
    if pm25_avg >= 55 or (aqi_avg is not None and aqi_avg >= 125):
        return (
            "caution_only",
            (
                f"Relatively lower afternoon/midday dispersion dip (~{pm25_avg} ug/m3 PM2.5), though still "
                "above WHO 24-hour guideline (15 ug/m3)."
            ),
            ["Brief 15-20 min essential errands", "Short cross-ventilation if indoors is smokier"],
            "Keep vigorous cardio indoors; sensitive groups stay indoors.",
        )
    return (
        "relatively_better",
        f"Lowest projected PM2.5 window (~{pm25_avg} ug/m3) in the 24-hour forecast.",
        ["Morning/daytime walk", "School commute", "Brief home ventilation", "Outdoor errands"],
        "Prefer low-traffic parks away from arterial roads.",
    )


def analyze_clean_air_windows(
    hourly_points: list[HourlyAirPoint],
    current_iso: str | None = None,
) -> tuple[list[CleanAirWindow], str]:
    """Analyze forecast hours to identify relatively cleaner 2-hour windows.

    Never invents windows when forecast data is missing, and never claims low
    relative values guarantee safety during hazardous episodes.
    """
    future_points = [p for p in hourly_points if p.is_forecast and p.pm2_5 is not None]
    if len(future_points) < 2:
        return [], "Insufficient hourly PM2.5 forecast points to determine clean-air windows."

    window_candidates: list[tuple[float, CleanAirWindow]] = []
    horizon = future_points[:24]
    disclaimer = (
        "Relative planning suggestion from CAMS hourly forecast, not a safety guarantee. "
        "Sensitive individuals should monitor local conditions."
    )

    for idx in range(len(horizon) - 1):
        p1, p2 = horizon[idx], horizon[idx + 1]
        if p1.pm2_5 is None or p2.pm2_5 is None:
            continue
        pm25_avg = round((p1.pm2_5 + p2.pm2_5) / 2.0, 1)
        pm10_vals = [v for v in (p1.pm10, p2.pm10) if v is not None]
        pm10_avg = round(sum(pm10_vals) / len(pm10_vals), 1) if pm10_vals else None
        aqi_vals = [v for v in (p1.us_aqi, p2.us_aqi) if v is not None]
        aqi_avg = int(round(sum(aqi_vals) / len(aqi_vals))) if aqi_vals else None

        suitability, reason, activities, alternative = _classify_window(pm25_avg, aqi_avg)
        window = CleanAirWindow(
            start_time=p1.timestamp,
            end_time=p2.timestamp,
            expected_pm2_5_avg=pm25_avg,
            expected_pm10_avg=pm10_avg,
            expected_aqi_avg=aqi_avg,
            suitability=suitability,
            reason=reason,
            recommended_activities=activities,
            alternative_activity=alternative,
            disclaimer=disclaimer,
        )
        window_candidates.append((pm25_avg, window))

    if not window_candidates:
        return [], "Forecast values contained gaps; unable to compute clean-air windows."

    window_candidates.sort(key=lambda item: item[0])
    selected: list[CleanAirWindow] = []
    seen_starts: set[str] = set()
    for _score, win in window_candidates:
        if win.start_time in seen_starts:
            continue
        selected.append(win)
        seen_starts.add(win.start_time)
        if len(selected) >= 3:
            break

    status_msg = (
        f"Identified {len(selected)} lowest-PM2.5 forecast windows from next 24h CAMS data "
        f"(reference time: {current_iso or 'forecast start'})."
    )
    return selected, status_msg
