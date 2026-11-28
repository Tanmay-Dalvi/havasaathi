from app.intelligence.safety import MEDICAL_DISCLAIMER, apply_routine_safety_overrides, is_severe_smog
from app.intelligence.sources import get_source_citations
from app.schemas.air_quality import AirQualityForecastResponse, AirQualitySummaryResponse
from app.schemas.features import (
    AssistantChatResponse,
    DailyRoutineOut,
    IndoorAdvisorResponse,
    IndoorRecommendationItem,
    RoutineActivitySchema,
    UserPreferencePayload,
)


def generate_deterministic_routine(
    prefs: UserPreferencePayload,
    aq: AirQualitySummaryResponse,
    forecast: AirQualityForecastResponse | None = None,
) -> DailyRoutineOut:
    """Rule-based personalized daily routine reacting to live AQ, clean-air windows, and lifestyle."""
    pm25 = next((p.value for p in aq.pollutants if p.key == "pm2_5"), None)
    aqi = aq.primary_aqi
    severe = is_severe_smog(pm25, aqi)
    elevated = (pm25 is not None and pm25 >= 55.0) or (aqi is not None and aqi >= 120)

    best_win = forecast.clean_air_windows[0] if forecast and forecast.clean_air_windows else None
    win_text = (
        f"{best_win.start_time[11:16]}–{best_win.end_time[11:16]} (~{best_win.expected_pm2_5_avg} ug/m3 PM2.5)"
        if best_win
        else "midday hours when thermal mixing typically peaks"
    )

    commute_map = {
        "private_car": "Switch to metro/bus or 3-person carpool if feasible"
        if not severe
        else "Use metro/enclosed transit or carpool to reduce road emissions without outdoor exertion",
        "two_wheeler": "Use enclosed bus/metro during haze; wear a fitted N95 mask if riding",
        "walking": "Walk via low-traffic side streets"
        if not elevated
        else "Avoid long roadside walks today; use enclosed transit for commutes >1 km",
        "cycling": "Cycle on sheltered lanes"
        if not elevated
        else "Pause outdoor cycling under elevated smog; substitute enclosed transit",
        "metro": "Continue using metro; keep mask handy for last-mile street segments",
        "bus": "Continue public bus commute; choose seated non-exhaust-facing windows",
        "carpool": "Continue shared carpooling and combine household errands into one trip",
    }
    commute_rec = commute_map.get(
        prefs.commute_mode, "Prefer enclosed low-emission transit such as metro or carpool."
    )

    exercise_rec = (
        f"Move your '{prefs.exercise_habit.replace('_', ' ')}' indoors today (stretching, bodyweight, yoga)."
        if severe
        else (
            f"Keep '{prefs.exercise_habit.replace('_', ' ')}' brief and schedule it near {win_text}, away from busy roads."
            if elevated
            else f"Favorable relative window for '{prefs.exercise_habit.replace('_', ' ')}' around {win_text}."
        )
    )

    vent_rec = (
        "Keep exterior windows closed during morning/evening inversion; run HEPA/DIY box filtration if owned and use kitchen exhaust when cooking."
        if severe
        else f"Monitor outdoor haze and cross-ventilate briefly (10-15 min) during {win_text}, provided outdoor PM2.5 is lower than indoor cooking/smoke."
    )

    vuln_text = (
        f" Extra precaution applied for household sensitivity ({prefs.vulnerability_note})."
        if prefs.vulnerability_note
        else ""
    )

    activities: list[RoutineActivitySchema] = [
        RoutineActivitySchema(
            time_slot="06:30",
            period="morning",
            title="Morning Air Check & Exercise Adjustment",
            recommendation=exercise_rec,
            rationale=f"Current {aq.primary_aqi_label} (PM2.5: {pm25 if pm25 is not None else 'N/A'} ug/m3).{vuln_text}",
            indoor_alternative="20-minute indoor mobility flow or stair/mat routine away from kitchen fumes.",
            safety_priority="high_alert" if severe else ("caution" if elevated else "normal"),
        ),
        RoutineActivitySchema(
            time_slot=prefs.work_schedule.split("-")[0] if "-" in prefs.work_schedule else "08:30",
            period="morning",
            title="Low-Emission Morning Commute",
            recommendation=f"{commute_rec} (Planned distance: {prefs.daily_distance_km:.1f} km).",
            rationale="Balances personal inhalation safety against transport CO2e emissions.",
            indoor_alternative="Telecommute / batch errands if work policy allows during severe smog days.",
            safety_priority="caution" if elevated else "normal",
        ),
        RoutineActivitySchema(
            time_slot="13:00",
            period="afternoon",
            title="Midday Ventilation & Indoor Reset",
            recommendation=vent_rec,
            rationale=aq.weather.dispersion_note,
            indoor_alternative="Damp-mop hard floors instead of dry sweeping to keep settled dust out of the air.",
            safety_priority="caution" if severe else "normal",
        ),
        RoutineActivitySchema(
            time_slot="18:30",
            period="evening",
            title="Evening Smog Shield & Kitchen Exhaust",
            recommendation=(
                "Run kitchen exhaust fan while cooking, avoid incense/candles, and keep children's evening play indoors."
                if elevated or severe
                else "Use kitchen exhaust while cooking and avoid burning yard waste or incense."
            ),
            rationale="Winter evening cooling often traps cooking and traffic particulates near ground level.",
            indoor_alternative="Indoor board games, reading, or calm family stretching.",
            safety_priority="high_alert" if severe else "normal",
        ),
    ]

    if prefs.school_schedule:
        activities.insert(
            1,
            RoutineActivitySchema(
                time_slot=prefs.school_schedule.split("-")[0] if "-" in prefs.school_schedule else "07:30",
                period="morning",
                title="School Commute Protection",
                recommendation=(
                    "Use enclosed school bus/carpool with windows up on arterial roads; pack a child-sized N95/KF94 mask if air is poor."
                    if elevated or severe
                    else "Allow normal school transit; prefer shaded low-traffic drop-off paths."
                ),
                rationale="Children breathe faster per kilogram of body weight and face higher roadside PM exposure.",
                indoor_alternative="Request indoor recess on severe-smog days.",
                safety_priority="high_alert" if severe else ("caution" if elevated else "normal"),
            ),
        )

    summary = (
        f"Deterministic routine tailored for {prefs.preferred_city} ({aq.primary_aqi_label}), "
        f"{prefs.occupation_lifestyle.replace('_', ' ')} schedule, and {prefs.budget_preference} budget."
    )
    routine = DailyRoutineOut(
        title=f"{prefs.preferred_city} Clean-Air Family Plan",
        city=prefs.preferred_city,
        aqi_context=float(aqi) if aqi is not None else None,
        aqi_scale=aq.primary_aqi_scale,
        intelligence_mode="deterministic",
        safety_override_applied=severe,
        summary=summary,
        activities=activities,
    )
    return apply_routine_safety_overrides(routine, pm25, aqi, prefs.vulnerability_note)


def generate_indoor_recommendations(
    city: str,
    aq: AirQualitySummaryResponse,
    budget: str = "low",
    room_filter: str | None = None,
) -> IndoorAdvisorResponse:
    """Room-by-room indoor air-quality advisor with budget filtering and strict safety rules."""
    pm25 = next((p.value for p in aq.pollutants if p.key == "pm2_5"), None)
    aqi = aq.primary_aqi
    severe = is_severe_smog(pm25, aqi)

    ventilation_verdict = (
        "Keep exterior windows closed during peak smog; prioritize source control and indoor filtration."
        if severe or (pm25 is not None and pm25 >= 60)
        else "Outdoor air is relatively moderate/favorable for short daytime cross-ventilation when traffic is low."
    )

    all_items: list[IndoorRecommendationItem] = [
        IndoorRecommendationItem(
            room="bedroom",
            title="Seal Door/Window Gaps Safely & Damp-Clean Bedding",
            action="Place removable weatherstripping or rolled draft stoppers on leaky window frames and damp-wipe window sills twice weekly.",
            why_it_matters="Reduces overnight infiltration of fine outdoor smog while sleeping 7-8 hours.",
            mechanism="Physical infiltration barrier + wet dust capture without re-suspending particles.",
            cost_category="zero_cost" if budget == "zero_cost" else "low",
            difficulty="easy",
            limitations="Does not remove indoor CO2 or indoor combustion particles; never seal rooms containing unvented fuel heaters.",
            expected_benefit="Helps lower peak indoor particle intrusion during overnight inversion hours.",
        ),
        IndoorRecommendationItem(
            room="bedroom",
            title="True HEPA Air Purifier (Clean-Air Sleep Zone)",
            action="Run a properly sized true-HEPA (H13) purifier on medium/auto with doors closed; replace pre-filter and HEPA media on schedule.",
            why_it_matters="Creates a lower-PM2.5 recovery space for respiratory rest.",
            mechanism="Mechanical fibrous capture of sub-micron particulates without generating ozone.",
            cost_category="investment",
            difficulty="easy",
            limitations="Requires periodic filter replacement; does not remove gaseous CO2 or provide zero-risk guarantees.",
            expected_benefit="Substantially reduces indoor airborne particulate concentration in closed bedrooms when sized to room CADR.",
        ),
        IndoorRecommendationItem(
            room="kitchen",
            title="Dedicated Kitchen Exhaust & Lid-On Cooking",
            action="Always run the chimney/exhaust fan while frying or tempering spices, cover pots with lids, and keep kitchen doors closed to living areas.",
            why_it_matters="High-heat cooking emits intense ultrafine particles and NO2 indoors.",
            mechanism="Local capture and outdoor venting before cooking plumes disperse through the home.",
            cost_category="zero_cost",
            difficulty="easy",
            limitations="Never block combustion air vents for gas stoves or water heaters when exhausting air.",
            expected_benefit="Prevents sharp indoor PM2.5 spikes that often exceed outdoor smog.",
        ),
        IndoorRecommendationItem(
            room="living_room",
            title="Eliminate Indoor Combustion (Smoking, Incense, Candles)",
            action="Maintain a strict smoke-free home and pause incense sticks, dhoop, mosquito coils, and decorative candles during winter smog.",
            why_it_matters="Indoor combustion adds concentrated PM2.5 and VOCs directly into trapped indoor air.",
            mechanism="Primary source elimination.",
            cost_category="zero_cost",
            difficulty="easy",
            limitations="Requires household habit alignment.",
            expected_benefit="Immediate avoidance of avoidable indoor particulate spikes.",
        ),
        IndoorRecommendationItem(
            room="living_room",
            title="DIY MERV-13 / HEPA Box-Fan Filter (Budget Filtration)",
            action="Where commercial purifiers exceed budget, tape a MERV-13 furnace filter securely to the intake side of a certified modern box fan.",
            why_it_matters="Provides affordable mechanical particulate capture for shared family rooms.",
            mechanism="Mechanical filtration via forced airflow across MERV-13 media.",
            cost_category="low",
            difficulty="moderate",
            limitations="Use only modern thermally protected fans, never leave unattended overnight, and replace loaded filters.",
            expected_benefit="Cost-effective supplemental particle reduction without ozone generation.",
        ),
        IndoorRecommendationItem(
            room="study_room",
            title="Wet-Mop Floors & Microfiber Dusting",
            action="Replace dry broom sweeping with damp mopping and damp microfiber cloths before study hours.",
            why_it_matters="Dry sweeping re-aerosolizes settled PM10 and PM2.5 right into breathing zones.",
            mechanism="Moisture binding of settled particulate matter.",
            cost_category="zero_cost",
            difficulty="easy",
            limitations="Requires regular rinsing of mop heads.",
            expected_benefit="Keeps settled soot and road dust out of indoor breathing air.",
        ),
        IndoorRecommendationItem(
            room="childrens_room",
            title="Low-Dust Play Surface & Soft-Toy Wash Routine",
            action="Keep plush toys minimal during winter smog, launder bedding weekly, and place entryway doormats to trap outdoor shoe dust.",
            why_it_matters="Children play close to the floor where resuspended dust concentrates.",
            mechanism="Source reduction and track-in prevention at home entry.",
            cost_category="zero_cost",
            difficulty="easy",
            limitations="Needs consistent weekly upkeep.",
            expected_benefit="Lowers floor-level particulate resuspension during indoor play.",
        ),
    ]

    budget_order = {"zero_cost": 0, "low": 1, "moderate": 2, "flexible": 3}
    max_tier = budget_order.get(budget, 3)
    cost_tier = {"zero_cost": 0, "low": 1, "moderate": 2, "investment": 3}

    filtered = [
        item
        for item in all_items
        if (room_filter is None or item.room == room_filter)
        and (cost_tier[item.cost_category] <= max_tier or item.cost_category == "zero_cost")
    ]

    return IndoorAdvisorResponse(
        city=city,
        outdoor_pm2_5=pm25,
        outdoor_aqi=aqi,
        ventilation_verdict=ventilation_verdict,
        safety_warning=(
            "Safety Notice: Never use ozone generators, never seal combustion appliances (gas stoves/heaters), "
            "and do not assume air purifiers eliminate 100% of health risk."
        ),
        recommendations=filtered or all_items,
        sources=get_source_citations()[:2],
    )


def generate_deterministic_assistant_reply(
    message: str,
    aq: AirQualitySummaryResponse,
    forecast: AirQualityForecastResponse | None,
    prefs: UserPreferencePayload,
) -> AssistantChatResponse:
    """Contextual deterministic assistant using live environmental data and user profile."""
    q = message.lower()
    pm25 = next((p.value for p in aq.pollutants if p.key == "pm2_5"), None)
    pm10 = next((p.value for p in aq.pollutants if p.key == "pm10"), None)
    aqi = aq.primary_aqi
    severe = is_severe_smog(pm25, aqi)

    actions: list[str] = []
    if any(k in q for k in ("walk", "run", "jog", "exercise", "outside", "window", "ventilat")):
        best = forecast.clean_air_windows[0] if forecast and forecast.clean_air_windows else None
        if severe:
            reply = (
                f"In {aq.location_name}, current conditions are {aq.primary_aqi_label} "
                f"(PM2.5: {pm25 if pm25 is not None else 'N/A'} ug/m3, AQI: {aqi if aqi is not None else 'N/A'} via {aq.primary_aqi_scale}). "
                "Because pollution is in a high-risk range, outdoor walks/exercise and wide-open windows are NOT recommended right now."
            )
            actions = [
                "Move exercise indoors today.",
                "Keep windows closed and use kitchen exhaust when cooking.",
                "Wear a fitted N95 mask for unavoidable outdoor errands.",
            ]
        elif best:
            reply = (
                f"In {aq.location_name}, current {aq.primary_aqi_label} shows PM2.5 at "
                f"{pm25 if pm25 is not None else 'N/A'} ug/m3. Based on the CAMS hourly forecast, the relatively "
                f"cleanest upcoming 2-hour window is {best.start_time[11:16]}–{best.end_time[11:16]} "
                f"(expected PM2.5 ~{best.expected_pm2_5_avg} ug/m3). Remember this is a relative forecast suggestion, not a safety guarantee."
            )
            actions = best.recommended_activities[:3]
        else:
            reply = (
                f"In {aq.location_name}, current PM2.5 is {pm25 if pm25 is not None else 'N/A'} ug/m3 "
                f"({aq.primary_aqi_label}). Hourly forecast windows are unavailable right now, so check visible haze before opening windows."
            )
            actions = [
                "Keep outdoor exertion light if haze is visible.",
                "Use brief midday ventilation only if outdoor air looks clear.",
            ]
    elif any(k in q for k in ("bedroom", "indoor", "home", "kitchen", "purifier", "cheap")):
        reply = (
            f"For indoor air quality in {aq.location_name} (outdoor PM2.5: {pm25 if pm25 is not None else 'N/A'} ug/m3) "
            f"within your '{prefs.budget_preference}' budget: start with zero-cost source control (run kitchen exhaust, stop incense/smoking, damp-mop), "
            "seal leaky window gaps safely, and use mechanical HEPA/MERV-13 filtration rather than ozone devices."
        )
        actions = [
            "Run kitchen exhaust fan while cooking with lids on.",
            "Stop incense, candles, and indoor smoking.",
            "Damp-mop floors instead of dry sweeping.",
        ]
    elif any(k in q for k in ("co2", "commute", "car", "metro", "bus", "travel", "emission", "transport")):
        from app.calculations.impact import calculate_avoided_emissions_g

        dist = prefs.daily_distance_km or 10.0
        saved_metro = calculate_avoided_emissions_g("private_car", "metro", dist)
        saved_bus = calculate_avoided_emissions_g("private_car", "bus", dist)
        reply = (
            f"For your typical {dist:.1f} km commute in {aq.location_name}: switching from a solo petrol/diesel car "
            f"(~209 g CO2e/pkm WTW) to Metro (~15.5 g/pkm) avoids ~{saved_metro / 1000:.2f} kg CO2e/day, and switching to "
            f"public Bus (~122 g/pkm WTW) avoids ~{saved_bus / 1000:.2f} kg CO2e/day. "
            + (
                "Note: Because smog is severe, prefer enclosed metro/bus over walking or cycling."
                if severe
                else ""
            )
        )
        actions = [
            "Compare all modes in the Smart Mobility tab for tailpipe vs WTW details.",
            "Log completed transit trips in My Impact to track cumulative savings.",
        ]
    else:
        reply = (
            f"Current snapshot for {aq.location_name}: {aq.primary_aqi_label} "
            f"(AQI: {aqi if aqi is not None else 'N/A'}, PM2.5: {pm25 if pm25 is not None else 'N/A'} ug/m3, "
            f"PM10: {pm10 if pm10 is not None else 'N/A'} ug/m3). {aq.safety_advisory}"
        )
        actions = aq.recommendations[:3]

    return AssistantChatResponse(
        reply=reply,
        action_items=actions,
        intelligence_mode="deterministic",
        safety_override_applied=severe,
        data_freshness=f"{aq.provenance.source_name} | {aq.provenance.freshness_label} (obs: {aq.provenance.observation_timestamp or 'N/A'})",
        sources=get_source_citations(),
        disclaimer=MEDICAL_DISCLAIMER,
    )
