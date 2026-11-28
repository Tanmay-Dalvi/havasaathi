# HawaSaathi REST API Contract (`/api/v1`)

All endpoints return JSON, validate inputs with Pydantic v2, enforce rate limits on AI/external endpoints, and never expose API keys or internal stack traces.

## Endpoints

| Method | Path | Purpose | Rate Limit |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Service, database, and cache readiness check | Standard |
| `GET` | `/api/v1/air-quality` | Current AQ, pollutants, CPCB indicative/US/EU AQI, provenance & weather | 60/min |
| `GET` | `/api/v1/air-quality/forecast` | Hourly AQ forecast (PM2.5, PM10, AQI) + Clean-Air Windows | 60/min |
| `GET` | `/api/v1/locations/search` | Geocode city/locality query via Open-Meteo Geocoding | 60/min |
| `GET` | `/api/v1/locations/saved` | List saved locations | Standard |
| `POST` | `/api/v1/locations/saved` | Save a preferred location | Standard |
| `DELETE` | `/api/v1/locations/saved/{id}` | Remove a saved location | Standard |
| `GET` | `/api/v1/preferences` | Fetch current household lifestyle preferences | Standard |
| `PUT` | `/api/v1/preferences` | Update household lifestyle preferences | Standard |
| `GET` | `/api/v1/routines` | List saved family daily routines | Standard |
| `POST` | `/api/v1/routines/generate` | Generate personalized routine (AI + deterministic safety rules) | 20/min |
| `POST` | `/api/v1/routines/save` | Save or update a routine and its activities | Standard |
| `DELETE` | `/api/v1/routines/{id}` | Delete a saved routine | Standard |
| `GET` | `/api/v1/indoor/recommendations` | Room-by-room indoor air recommendations filtered by budget & AQ | Standard |
| `POST` | `/api/v1/mobility/compare` | Compare transport modes with emission factors & health-safety overrides | Standard |
| `GET` | `/api/v1/impact/summary` | Personal avoided emissions & activity summary (daily/weekly/monthly) | Standard |
| `POST` | `/api/v1/impact/record` | Record a sustainable trip or household action | Standard |
| `DELETE` | `/api/v1/impact/record/{id}` | Delete an impact log entry | Standard |
| `GET` | `/api/v1/community/challenges` | List community challenges (explicitly flagged if sample) & local progress | Standard |
| `POST` | `/api/v1/community/challenges/join` | Join a challenge or log collective participation activity | Standard |
| `POST` | `/api/v1/assistant/chat` | Contextual AI clean-air assistant with deterministic fallback | 20/min |
| `GET` | `/api/v1/ai/status` | Safe provider health & circuit-breaker telemetry (no secrets) | Standard |
