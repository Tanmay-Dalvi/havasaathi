from dataclasses import dataclass
from typing import TypedDict


class IndicativeCPCBResult(TypedDict):
    aqi: int | None
    dominant_pollutant: str | None
    sub_indices: dict[str, int]
    sufficiency_met: bool
    status_note: str


@dataclass(frozen=True)
class Breakpoint:
    c_low: float
    c_high: float
    i_low: int
    i_high: int
    category: str


# Official India CPCB National Air Quality Index (NAQI) Health Breakpoints
# Units: ug/m3 for PM10, PM2.5, NO2, O3, SO2; mg/m3 for CO.
CPCB_BREAKPOINTS: dict[str, list[Breakpoint]] = {
    "pm2_5": [
        Breakpoint(0.0, 30.0, 0, 50, "good"),
        Breakpoint(30.0, 60.0, 51, 100, "satisfactory"),
        Breakpoint(60.0, 90.0, 101, 200, "moderate"),
        Breakpoint(90.0, 120.0, 201, 300, "poor"),
        Breakpoint(120.0, 250.0, 301, 400, "very_poor"),
        Breakpoint(250.0, 500.0, 401, 500, "severe"),
    ],
    "pm10": [
        Breakpoint(0.0, 50.0, 0, 50, "good"),
        Breakpoint(50.0, 100.0, 51, 100, "satisfactory"),
        Breakpoint(100.0, 250.0, 101, 200, "moderate"),
        Breakpoint(250.0, 350.0, 201, 300, "poor"),
        Breakpoint(350.0, 430.0, 301, 400, "very_poor"),
        Breakpoint(430.0, 800.0, 401, 500, "severe"),
    ],
    "no2": [
        Breakpoint(0.0, 40.0, 0, 50, "good"),
        Breakpoint(40.0, 80.0, 51, 100, "satisfactory"),
        Breakpoint(80.0, 180.0, 101, 200, "moderate"),
        Breakpoint(180.0, 280.0, 201, 300, "poor"),
        Breakpoint(280.0, 400.0, 301, 400, "very_poor"),
        Breakpoint(400.0, 800.0, 401, 500, "severe"),
    ],
    "o3": [
        Breakpoint(0.0, 50.0, 0, 50, "good"),
        Breakpoint(50.0, 100.0, 51, 100, "satisfactory"),
        Breakpoint(100.0, 168.0, 101, 200, "moderate"),
        Breakpoint(168.0, 208.0, 201, 300, "poor"),
        Breakpoint(208.0, 748.0, 301, 400, "very_poor"),
        Breakpoint(748.0, 1200.0, 401, 500, "severe"),
    ],
    "co_mg": [
        Breakpoint(0.0, 1.0, 0, 50, "good"),
        Breakpoint(1.0, 2.0, 51, 100, "satisfactory"),
        Breakpoint(2.0, 10.0, 101, 200, "moderate"),
        Breakpoint(10.0, 17.0, 201, 300, "poor"),
        Breakpoint(17.0, 34.0, 301, 400, "very_poor"),
        Breakpoint(34.0, 60.0, 401, 500, "severe"),
    ],
    "so2": [
        Breakpoint(0.0, 40.0, 0, 50, "good"),
        Breakpoint(40.0, 80.0, 51, 100, "satisfactory"),
        Breakpoint(80.0, 380.0, 101, 200, "moderate"),
        Breakpoint(380.0, 800.0, 201, 300, "poor"),
        Breakpoint(800.0, 1600.0, 301, 400, "very_poor"),
        Breakpoint(1600.0, 2400.0, 401, 500, "severe"),
    ],
}


def compute_sub_index(pollutant: str, concentration: float | None) -> int | None:
    """Compute a linear CPCB sub-index for a single pollutant concentration."""
    if concentration is None or concentration < 0:
        return None
    table = CPCB_BREAKPOINTS.get(pollutant)
    if not table:
        return None

    for bp in table:
        if concentration <= bp.c_high:
            if bp.c_high == bp.c_low:
                return bp.i_high
            sub = bp.i_low + ((bp.i_high - bp.i_low) / (bp.c_high - bp.c_low)) * (concentration - bp.c_low)
            return int(round(max(0.0, min(500.0, sub))))
    return 500


def cpcb_category_from_aqi(aqi: int | None) -> tuple[str, str]:
    """Map numeric AQI (0-500) to CPCB category slug and human label."""
    if aqi is None:
        return "unavailable", "Unavailable"
    if aqi <= 50:
        return "good", "Good"
    if aqi <= 100:
        return "satisfactory", "Satisfactory"
    if aqi <= 200:
        return "moderate", "Moderately Polluted"
    if aqi <= 300:
        return "poor", "Poor"
    if aqi <= 400:
        return "very_poor", "Very Poor"
    return "severe", "Severe"


def us_aqi_category(aqi: int | None) -> tuple[str, str]:
    """Map US EPA AQI (0-500+) to internal severity slug and official label."""
    if aqi is None:
        return "unavailable", "Unavailable"
    if aqi <= 50:
        return "good", "Good (US AQI)"
    if aqi <= 100:
        return "satisfactory", "Moderate (US AQI)"
    if aqi <= 150:
        return "moderate", "Unhealthy for Sensitive Groups (US AQI)"
    if aqi <= 200:
        return "poor", "Unhealthy (US AQI)"
    if aqi <= 300:
        return "very_poor", "Very Unhealthy (US AQI)"
    return "severe", "Hazardous (US AQI)"


def compute_indicative_cpcb_aqi(
    averages_24h: dict[str, float | None],
    averages_8h: dict[str, float | None],
    valid_hours_count: int,
) -> IndicativeCPCBResult:
    """Compute an indicative CPCB AQI from available modelled/hourly pollutant averages.

    Per CPCB rules: official CPCB AQI requires >=3 pollutants (including PM2.5 or PM10),
    with >=16 hours of station measurements. Modelled Open-Meteo grid outputs are always
    marked as indicative rather than official CPCB station measurements.
    """
    sub_indices: dict[str, int] = {}

    for key in ("pm2_5", "pm10", "no2", "so2"):
        val = averages_24h.get(key)
        idx = compute_sub_index(key, val)
        if idx is not None:
            sub_indices[key] = idx

    o3_val = averages_8h.get("o3")
    if o3_val is not None:
        idx = compute_sub_index("o3", o3_val)
        if idx is not None:
            sub_indices["o3"] = idx

    co_ug = averages_8h.get("co")
    if co_ug is not None:
        # Open-Meteo reports CO in ug/m3; CPCB breakpoints use mg/m3.
        idx = compute_sub_index("co_mg", co_ug / 1000.0)
        if idx is not None:
            sub_indices["co"] = idx

    has_pm = "pm2_5" in sub_indices or "pm10" in sub_indices
    meets_pollutant_count = len(sub_indices) >= 3 and has_pm
    meets_hours = valid_hours_count >= 16

    if not sub_indices or not has_pm:
        return {
            "aqi": None,
            "dominant_pollutant": None,
            "sub_indices": sub_indices,
            "sufficiency_met": False,
            "status_note": ("Insufficient particulate data (PM2.5/PM10) to compute an indicative CPCB sub-index."),
        }

    dominant = max(sub_indices, key=lambda k: sub_indices[k])
    overall = sub_indices[dominant]

    missing_note = "NH3 and Pb are not provided by Open-Meteo CAMS."
    if meets_pollutant_count and meets_hours:
        status_note = (
            f"Indicative CPCB-scale estimate calculated from {len(sub_indices)} Open-Meteo CAMS "
            f"modelled pollutants ({valid_hours_count}h window). Not an official CPCB ground-station "
            f"measurement; {missing_note}"
        )
    else:
        status_note = (
            f"Partial indicative CPCB-scale estimate ({len(sub_indices)} pollutants, "
            f"{valid_hours_count}h coverage; official CPCB requires >=3 pollutants & >=16h). "
            f"{missing_note}"
        )

    return {
        "aqi": overall,
        "dominant_pollutant": dominant,
        "sub_indices": sub_indices,
        "sufficiency_met": meets_pollutant_count and meets_hours,
        "status_note": status_note,
    }
