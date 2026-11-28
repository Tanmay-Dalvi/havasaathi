from dataclasses import dataclass


@dataclass(frozen=True)
class AuthoritativeSource:
    id: str
    title: str
    organization: str
    url: str
    summary: str


SOURCE_REGISTRY: list[AuthoritativeSource] = [
    AuthoritativeSource(
        id="who-aqg-2021",
        title="WHO Global Air Quality Guidelines (2021)",
        organization="World Health Organization",
        url="https://www.who.int/publications/i/item/9789240034228",
        summary="24-hour guidelines: PM2.5 15 ug/m3, PM10 45 ug/m3, NO2 25 ug/m3, SO2 40 ug/m3, CO 4 mg/m3; 8-hr O3 100 ug/m3.",
    ),
    AuthoritativeSource(
        id="cpcb-naqi",
        title="National Air Quality Index (NAQI) Framework",
        organization="Central Pollution Control Board (India)",
        url="https://airquality.cpcb.gov.in/AQI_India/",
        summary="0-500 6-category index requiring >=3 pollutants (including PM2.5 or PM10) and >=16h data for official readings.",
    ),
    AuthoritativeSource(
        id="open-meteo-aq",
        title="Open-Meteo Air Quality API (CAMS)",
        organization="Open-Meteo / Copernicus CAMS",
        url="https://open-meteo.com/en/docs/air-quality-api",
        summary="Hourly modelled atmospheric composition and forecasts for PM2.5, PM10, NO2, O3, CO, SO2, US AQI, European AQI.",
    ),
    AuthoritativeSource(
        id="met-no-locationforecast",
        title="Locationforecast 2.0 API (CC BY 4.0)",
        organization="The Norwegian Meteorological Institute (MET Norway)",
        url="https://api.met.no/weatherapi/locationforecast/2.0/documentation",
        summary="Global meteorological forecast parameters (air temperature, relative humidity, wind speed) used as weather fallback.",
    ),
    AuthoritativeSource(
        id="defra-ghg",
        title="UK Government GHG Conversion Factors for Company Reporting",
        organization="UK DESNZ / DEFRA",
        url="https://www.gov.uk/government/collections/government-conversion-factors-for-company-reporting",
        summary="Standardized passenger-km and vehicle-km emission factors for passenger cars, local buses, and urban rail/metro.",
    ),
]


def get_source_citations() -> list[str]:
    return [f"{s.organization} — {s.title} ({s.url})" for s in SOURCE_REGISTRY]
