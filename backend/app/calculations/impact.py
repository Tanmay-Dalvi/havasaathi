from typing import Literal

from app.calculations.factors import TRANSPORT_FACTORS
from app.schemas.features import MobilityCompareResponse, MobilityOptionOut

SafetyStatus = Literal["recommended", "caution", "avoid_due_to_smog"]


def _effective_g_per_pkm(mode: str) -> float:
    factor = TRANSPORT_FACTORS.get(mode)
    if not factor:
        return 0.0
    # Use WTW when tailpipe is 0 for electric/metro so upstream grid emissions are never hidden.
    if factor.wtw_g_co2e_per_pkm is not None:
        return factor.wtw_g_co2e_per_pkm
    return factor.tailpipe_g_co2e_per_pkm


def calculate_avoided_emissions_g(
    baseline_mode: str,
    chosen_mode: str,
    distance_km: float,
) -> float:
    """Compute estimated avoided CO2e grams = max(0, Baseline - Alternative)."""
    if baseline_mode == "none" or chosen_mode == "indoor_action" or distance_km <= 0:
        return 0.0
    base_factor = _effective_g_per_pkm(baseline_mode)
    chosen_factor = _effective_g_per_pkm(chosen_mode)
    avoided = (base_factor - chosen_factor) * distance_km
    return round(max(0.0, avoided), 1)


def _assess_mode_safety(mode: str, smog_override: bool, caution_air: bool) -> tuple[SafetyStatus, str]:
    if mode in ("walking", "cycling"):
        if smog_override:
            return (
                "avoid_due_to_smog",
                "Safety override active: do NOT walk or cycle long distances during poor/severe smog; "
                "increased breathing rate raises PM2.5 inhalation dose.",
            )
        if caution_air:
            return (
                "caution",
                "Moderate/elevated smog: keep active travel short, avoid arterial roads, or wear a "
                "well-fitted N95 mask.",
            )
        return ("recommended", "Comparatively favorable air quality for active travel along low-traffic streets.")

    if mode == "two_wheeler":
        if smog_override:
            return ("caution", "Open-air exposure to roadway exhaust; use enclosed transit or N95 protection.")
        return ("recommended", "Direct road exhaust exposure; keep visor closed and avoid idling.")

    return (
        "recommended",
        "Enclosed cabin reduces peak roadside exertion exposure; metro/bus or shared transit lowers per-person emissions.",
    )


def compare_mobility_options(
    distance_km: float,
    trips_per_week: int,
    baseline_mode: str,
    pm2_5: float | None = None,
    aqi: int | None = None,
) -> MobilityCompareResponse:
    """Compare mobility options with transparent factors and mandatory smog safety overrides."""
    smog_override = (pm2_5 is not None and pm2_5 >= 90.0) or (aqi is not None and aqi >= 200)
    caution_air = (pm2_5 is not None and pm2_5 >= 50.0) or (aqi is not None and aqi >= 120)
    baseline_trip_g = _effective_g_per_pkm(baseline_mode) * distance_km

    options: list[MobilityOptionOut] = []
    for mode, factor in TRANSPORT_FACTORS.items():
        trip_g = round(_effective_g_per_pkm(mode) * distance_km, 1)
        weekly_avoided = round((baseline_trip_g - trip_g) * trips_per_week, 1)
        est_minutes = max(1, int(round((distance_km / factor.avg_speed_kmh) * 60)))
        safety_status, safety_note = _assess_mode_safety(mode, smog_override, caution_air)

        options.append(
            MobilityOptionOut(
                mode=mode,
                label=factor.label,
                tailpipe_g_co2e_per_pkm=factor.tailpipe_g_co2e_per_pkm,
                wtw_g_co2e_per_pkm=factor.wtw_g_co2e_per_pkm,
                trip_emissions_g_co2e=trip_g,
                weekly_avoided_vs_baseline_g_co2e=weekly_avoided,
                estimated_travel_minutes=est_minutes,
                health_safety_status=safety_status,
                safety_note=safety_note,
                factor_source=factor.source,
                assumptions=factor.assumptions,
                uncertainty=factor.uncertainty,
            )
        )

    options.sort(key=lambda o: (o.health_safety_status == "avoid_due_to_smog", o.trip_emissions_g_co2e))

    if smog_override:
        banner = (
            "Health Safety Priority Active: Outdoor walking and cycling are NOT recommended under current "
            "high-smog conditions. Enclosed metro, bus, or carpooling are prioritized."
        )
    elif caution_air:
        banner = "Caution Advisory: Pollution is elevated. Prefer enclosed public transit or carpooling for commutes >2 km."
    else:
        banner = (
            "Standard Comparison: Both tailpipe and Well-to-Wheel (WTW) estimates are shown so EV and metro grid "
            "emissions are transparently accounted."
        )

    return MobilityCompareResponse(
        distance_km=distance_km,
        trips_per_week=trips_per_week,
        baseline_mode=baseline_mode,
        smog_safety_override=smog_override,
        safety_banner=banner,
        formula_explanation=(
            "Trip Emissions (g CO2e) = Distance (km) x WTW Factor (g CO2e/passenger-km). "
            "Weekly Avoided Emissions = (Baseline Trip - Alternative Trip) x Trips/Week."
        ),
        options=options,
    )
