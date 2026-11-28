# HawaSaathi — System Architecture

## 1. Architectural Principles
1. **Modular Monolith:** Clean separation between React SPA (`frontend/`) and FastAPI backend (`backend/`), communicating exclusively via versioned REST endpoints (`/api/v1/*`).
2. **Backend-Isolated Secrets & AI:** External AI credentials (`GEMINI_API_KEY`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`) live strictly in backend `.env` and are never exposed to the browser or logs.
3. **Deterministic-First Reliability:** Every core workflow (AQ interpretation, clean-air windows, routines, indoor advice, mobility comparison, impact math, assistant) operates deterministically in Python when AI providers are unconfigured, rate-limited, or offline.
4. **Scientific Integrity & Provenance:**
   - Open-Meteo Air Quality provides CAMS modelled gridded forecasts (`source_type: "modelled_grid"`), never misrepresented as physical monitoring station measurements.
   - Indian CPCB AQI sub-indices follow CPCB breakpoints and explicitly report `"indicative_hourly_estimate"` unless 16+ hours of valid data across >=3 pollutants (including PM2.5 or PM10) are present.
   - Public-health safety rules deterministically override generative AI output.

## 2. Backend Layering (`backend/app/`)
- `core/`: Settings (`pydantic-settings`), structured secret-redacting logger, rate limiter, security middleware, custom exceptions.
- `database/`: SQLAlchemy engine, session dependency, schema bootstrap & retention cleanup.
- `models/`: Normalized SQLite ORM tables (`UserPreference`, `SavedLocation`, `DailyRoutine`, `RoutineActivity`, `ImpactRecord`, `CommunityChallenge`, `CommunityParticipation`, `EnvironmentalCache`).
- `schemas/`: Strict Pydantic v2 request/response contracts with explicit `provenance`, `intelligence_mode`, and validation bounds.
- `environmental/`: `OpenMeteoClient` (AQ, Geocoding, Weather), `CPCBIndicatorService` (documented status & sub-index math), TTL cache wrapper.
- `calculations/`: `ImpactCalculator` & verified emission-factor registry with source, unit, scope, and uncertainty.
- `intelligence/`: Modular deterministic rule modules (`safety.py`, `deterministic.py`, `sources.py`) + `AIOrchestrator` (`orchestrator.py`, `prompts.py`).
- `providers/`: `BaseAIProvider`, `GeminiProvider` (`google-genai`), `CloudflareProvider` (`httpx` REST), each with circuit breaker (`CLOSED` -> `OPEN` -> `HALF_OPEN`), bounded retries, and health status.
- `api/v1/`: Versioned FastAPI routers (`/health`, `/air-quality`, `/locations`, `/routines`, `/indoor`, `/mobility`, `/impact`, `/community`, `/assistant`, `/preferences`, `/ai`).

## 3. Frontend Layering (`frontend/src/`)
- `styles/`: Tailwind v4 / CSS custom properties defining the HawaSaathi visual tokens and `prefers-reduced-motion` rules.
- `types/`: TypeScript interfaces matching backend OpenAPI contracts + Zod runtime form schemas.
- `services/`: Typed `fetch` API client with timeouts, abort signals, and structured API error parsing.
- `hooks/`: TanStack Query hooks + debounced location search + independent connectivity/backend/AI status tracking.
- `layouts/`: Accessible `AppShell` (skip link, landmark regions, responsive sidebar + mobile bottom/drawer nav, live system-status bar).
- `components/`: Reusable accessible primitives (cards, severity badges with icon+text, alert banners, forms, data provenance badges, Leaflet map wrapper).
- `charts/`: Accessible Recharts wrappers (PM2.5/PM10/AQI hourly & forecast charts, mobility emissions chart, impact progress chart) with `<figcaption>` summaries and tabular fallback descriptions.
- `pages/`: 9 full-featured lazy-loaded routes matching the navigation hierarchy.

## 4. Data Flow
```
Browser (React + TanStack Query)
  │  HTTPS / JSON (/api/v1/*)
  ▼
FastAPI Gateway (Rate Limit + Size Limit + CORS + Pydantic)
  ├──► Environmental Service ──► SQLite EnvironmentalCache ──► Open-Meteo APIs
  ├──► Deterministic Rules & Safety Overrides (WHO / CPCB)
  ├──► Impact Calculation Engine (DEFRA / IPCC factors)
  ├──► SQLite Persistence (Locations, Preferences, Routines, Impact, Community)
  └──► AI Orchestrator (Minimal Non-Sensitive Context)
         ├── 1. GeminiProvider (google-genai, Circuit Breaker)
         ├── 2. CloudflareProvider (Workers AI REST, Circuit Breaker)
         └── 3. Deterministic Local Engine (Always Available)
```
