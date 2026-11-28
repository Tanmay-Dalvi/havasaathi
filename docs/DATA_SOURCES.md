# HawaSaathi — Scientific Data Sources & Methodology

## 1. Environmental Data Providers

### Primary Air Quality & Forecast: Open-Meteo Air Quality API
- **Endpoint:** `https://air-quality-api.open-meteo.com/v1/air-quality`
- **Underlying Model:** Copernicus Atmosphere Monitoring Service (CAMS) global/regional atmospheric composition model.
- **Provenance Classification:** `modelled_grid` (NOT a ground monitoring station observation).
- **Variables:** `pm2_5`, `pm10`, `nitrogen_dioxide`, `ozone`, `carbon_monoxide`, `sulphur_dioxide`, `us_aqi`, `european_aqi`.
- **Caching:** 15-minute TTL (`AIR_QUALITY_CACHE_TTL_SECONDS=900`) stored in SQLite `environmental_cache` with observation timestamp and staleness status.

### Meteorology: Open-Meteo Weather Forecast API
- **Endpoint:** `https://api.open-meteo.com/v1/forecast`
- **Variables:** `temperature_2m`, `relative_humidity_2m`, `wind_speed_10m` (used to contextualize winter temperature inversions, dispersion potential, and ventilation advice).

### Geocoding: Open-Meteo Geocoding API
- **Endpoint:** `https://geocoding-api.open-meteo.com/v1/search`
- **Caching:** 24-hour TTL (`GEOCODING_CACHE_TTL_SECONDS=86400`).

### Indian CPCB Integration Investigation & Disclosure
- **Official Portal:** Central Pollution Control Board (CPCB) CAAQMS network (`https://airquality.cpcb.gov.in/AQI_India/`, `https://app.cpcbccr.com/`) and Open Government Data (`data.gov.in`).
- **Status:** Public unauthenticated machine-readable JSON feeds are not openly available without a registered `data.gov.in` API key, and scraping undocumented portals is prohibited.
- **Methodology Implemented:**
  - HawaSaathi implements the exact **CPCB National AQI linear sub-index breakpoints** (PM2.5, PM10, NO2, O3, CO, SO2).
  - Per CPCB rules, an **official CPCB AQI** requires **>=3 pollutants** (including PM2.5 or PM10) with **>=16 hours** of valid rolling averages (24-hr for PM2.5/PM10/NO2/SO2; 8-hr for CO/O3).
  - When computing from hourly/modelled Open-Meteo CAMS grids, HawaSaathi checks hourly coverage in the trailing 24-hour window and explicitly labels the result **`indicative_modelled_cpcb`** (or falls back to Open-Meteo's `us_aqi` / `european_aqi` with exact scale attribution), never falsely claiming an official CPCB ground-station reading.

## 2. Public-Health Reference Thresholds
- **WHO Global Air Quality Guidelines (2021):**
  - PM2.5: 15 µg/m³ (24-hr), 5 µg/m³ (annual)
  - PM10: 45 µg/m³ (24-hr), 15 µg/m³ (annual)
  - NO2: 25 µg/m³ (24-hr), 10 µg/m³ (annual)
  - O3: 100 µg/m³ (8-hr daily max)
  - SO2: 40 µg/m³ (24-hr)
  - CO: 4 mg/m³ (24-hr)

## 3. Transport Emission Factors (`backend/app/calculations/factors.py`)
All factors include unit (`g CO2e / passenger-km`), scope, source, and uncertainty range:
- **Walking / Cycling:** `0.0 g CO2e/pkm` (direct tailpipe & operational; lifecycle food/bike manufacturing excluded, noted in assumptions).
- **Metro / Urban Rail:** `15.5 g CO2e/pkm` (UK DESNZ/DEFRA GHG Conversion Factors, London Underground/Urban Metro benchmark; grid-dependent ±35% variance in coal-heavy grids).
- **Bus (Local Public Transit):** `101.5 g CO2e/pkm` (UK DESNZ/DEFRA Average Local Bus factor; occupancy-sensitive ±30%).
- **Electric Car (Grid-Charged WTW):** `55.0 g CO2e/pkm` (Indicative Well-to-Wheel estimate at 1.5 avg occupancy; explicitly NOT zero-emission because grid electricity generation varies from ~50 g to >120 g CO2e/pkm in coal-intensive regions).
- **Carpool / Shared Car (3 occupants):** `57.0 g CO2e/pkm` (Derived from average passenger car 171 g/vehicle-km ÷ 3 occupants).
- **Private Petrol/Diesel Car (Single Occupant):** `171.0 g CO2e/pkm` (UK DESNZ/DEFRA Average Passenger Car tailpipe/direct reference ~0.17 kg CO2e/vkm; ±25% by engine size & congestion).
- **Motorized Two-Wheeler (Scooter/Motorcycle):** `83.0 g CO2e/pkm` (UK DESNZ/DEFRA Average Motorcycle ~0.114 kg CO2e/vkm adjusted for urban 1.2x occupancy; ±25%).
