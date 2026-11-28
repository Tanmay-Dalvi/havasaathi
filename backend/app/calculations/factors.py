from dataclasses import dataclass


@dataclass(frozen=True)
class EmissionFactor:
    mode: str
    label: str
    tailpipe_g_co2e_per_pkm: float
    wtw_g_co2e_per_pkm: float | None
    avg_speed_kmh: float
    source: str
    version: str
    scope: str
    assumptions: str
    uncertainty: str
    verified_date: str


# Verified emission factor registry (g CO2e per passenger-km)
TRANSPORT_FACTORS: dict[str, EmissionFactor] = {
    "walking": EmissionFactor(
        mode="walking",
        label="Walking",
        tailpipe_g_co2e_per_pkm=0.0,
        wtw_g_co2e_per_pkm=0.0,
        avg_speed_kmh=4.5,
        source="Direct operational zero-tailpipe benchmark",
        version="2025.1",
        scope="Tailpipe & direct energy",
        assumptions="Excludes dietary/footwear lifecycle emissions.",
        uncertainty="Direct tailpipe = 0 g; exposure risk rises sharply during smog.",
        verified_date="2026-11-28",
    ),
    "cycling": EmissionFactor(
        mode="cycling",
        label="Bicycle",
        tailpipe_g_co2e_per_pkm=0.0,
        wtw_g_co2e_per_pkm=0.0,
        avg_speed_kmh=14.0,
        source="Direct operational zero-tailpipe benchmark",
        version="2025.1",
        scope="Tailpipe & direct energy",
        assumptions="Excludes bicycle manufacturing lifecycle.",
        uncertainty="Direct tailpipe = 0 g; high inhalation rate during poor air quality.",
        verified_date="2026-11-28",
    ),
    "metro": EmissionFactor(
        mode="metro",
        label="Metro / Urban Rail",
        tailpipe_g_co2e_per_pkm=0.0,
        wtw_g_co2e_per_pkm=15.5,
        avg_speed_kmh=32.0,
        source="UK DESNZ/DEFRA GHG Conversion Factors (Urban Metro / Underground benchmark)",
        version="2024/2025",
        scope="Well-to-Wheel (grid electricity)",
        assumptions="High-capacity urban rail; zero direct tailpipe, grid-dependent upstream emissions.",
        uncertainty="+-35% depending on regional coal vs renewable grid mix.",
        verified_date="2026-11-28",
    ),
    "bus": EmissionFactor(
        mode="bus",
        label="Public Bus",
        tailpipe_g_co2e_per_pkm=101.5,
        wtw_g_co2e_per_pkm=122.0,
        avg_speed_kmh=18.0,
        source="UK DESNZ/DEFRA GHG Conversion Factors (Average Local Bus)",
        version="2024/2025",
        scope="Tailpipe (101.5 g) and indicative WTW (122.0 g)",
        assumptions="Average urban bus passenger occupancy; electric/CNG fleets differ.",
        uncertainty="+-30% based on load factor and diesel vs CNG/EV fleet share.",
        verified_date="2026-11-28",
    ),
    "carpool": EmissionFactor(
        mode="carpool",
        label="Carpool (3 occupants)",
        tailpipe_g_co2e_per_pkm=57.0,
        wtw_g_co2e_per_pkm=69.5,
        avg_speed_kmh=24.0,
        source="Derived from UK DESNZ/DEFRA Average Passenger Car (171 g/vkm / 3 occupants)",
        version="2024/2025",
        scope="Tailpipe & indicative WTW shared per passenger",
        assumptions="Assumes 3 passengers sharing a trip that would otherwise be solo drives.",
        uncertainty="+-25% depending on vehicle fuel efficiency and detour distance.",
        verified_date="2026-11-28",
    ),
    "ev_car": EmissionFactor(
        mode="ev_car",
        label="Electric Car (Grid-charged)",
        tailpipe_g_co2e_per_pkm=0.0,
        wtw_g_co2e_per_pkm=55.0,
        avg_speed_kmh=24.0,
        source="Indicative grid-charged EV estimate (zero tailpipe; non-zero upstream grid generation)",
        version="2025.1",
        scope="Tailpipe (0 g) + Well-to-Wheel grid electricity (~55 g/pkm at 1.5 occupancy)",
        assumptions="EVs are NOT zero lifecycle emissions; upstream coal/gas grid generation applies.",
        uncertainty="+-45% depending on regional electricity carbon intensity and occupancy.",
        verified_date="2026-11-28",
    ),
    "two_wheeler": EmissionFactor(
        mode="two_wheeler",
        label="Petrol Two-Wheeler",
        tailpipe_g_co2e_per_pkm=83.0,
        wtw_g_co2e_per_pkm=100.0,
        avg_speed_kmh=22.0,
        source="UK DESNZ/DEFRA Average Motorcycle factor adjusted for 1.2 urban occupancy",
        version="2024/2025",
        scope="Tailpipe & indicative WTW",
        assumptions="Four-stroke commuter scooter/motorcycle.",
        uncertainty="+-25% based on engine displacement and idling.",
        verified_date="2026-11-28",
    ),
    "private_car": EmissionFactor(
        mode="private_car",
        label="Private Petrol/Diesel Car (Solo)",
        tailpipe_g_co2e_per_pkm=171.0,
        wtw_g_co2e_per_pkm=209.0,
        avg_speed_kmh=24.0,
        source="UK DESNZ/DEFRA GHG Conversion Factors (Average Passenger Car, single occupant)",
        version="2024/2025",
        scope="Tailpipe (171 g) & indicative WTW (209 g)",
        assumptions="Single occupant mixed petrol/diesel fleet in urban traffic.",
        uncertainty="+-25% depending on fuel type, AC load, and stop-start congestion.",
        verified_date="2026-11-28",
    ),
}
