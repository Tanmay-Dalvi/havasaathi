# HawaSaathi — AI-Powered Winter Smog & Community Protection Platform

HawaSaathi is an environmental decision-support platform designed to help families and communities navigate severe winter smog and urban air pollution through live atmospheric telemetry, clean-air window intelligence, personalized daily routines, room-by-room indoor guidance, low-emission mobility comparisons, personal impact tracking, community action challenges, and a context-grounded assistant that remains fully functional even when every external AI provider is unavailable.

---

## Table of Contents

1. [Problem Statement & Project Vision](#1-problem-statement--project-vision)
2. [Key Features](#2-key-features)
3. [Architecture Overview](#3-architecture-overview)
4. [Technology Stack](#4-technology-stack)
5. [Application Screenshots](#5-application-screenshots)
6. [Prerequisites & Ubuntu Installation](#6-prerequisites--ubuntu-installation)
7. [Environment & AI Provider Setup (Gemini, Cloudflare & Deterministic)](#7-environment--ai-provider-setup-gemini-cloudflare--deterministic)
8. [Database & Local Execution](#8-database--local-execution)
9. [Production Build & Deployment](#9-production-build--deployment)
10. [Testing & Quality Verification](#10-testing--quality-verification)
11. [REST API Documentation](#11-rest-api-documentation)
12. [Environmental Data Sources & Scientific Methodology](#12-environmental-data-sources--scientific-methodology)
13. [Security, Accessibility & Offline Limitations](#13-security-accessibility--offline-limitations)
14. [Troubleshooting](#14-troubleshooting)
15. [Project Structure, Contributing & License](#15-project-structure-contributing--license)

---

## 1. Problem Statement & Project Vision

### Problem Statement
Severe winter smog episodes expose urban households to prolonged fine particulate matter ($\text{PM}_{2.5}$ / $\text{PM}_{10}$), temperature inversions, and confusing air-quality numbers across mismatched scales. Families need practical, location- and lifestyle-specific guidance—not a generic chatbot—covering daily scheduling, safe ventilation, indoor source control, transport trade-offs, and collective neighborhood action.

### Project Vision
HawaSaathi bridges atmospheric data and everyday family decisions: pairing transparent, scientifically attributed environmental data with deterministic public-health safety rules and resilient multi-provider generative AI.

---

## 2. Key Features

- **Environmental Decision Overview & Air Quality Explorer:** Current $\text{PM}_{2.5}$, $\text{PM}_{10}$, $\text{NO}_2$, $\text{O}_3$, $\text{CO}$, $\text{SO}_2$, US AQI, European AQI, indicative CPCB-scale index, weather dispersion context, WHO 2021 guideline comparisons, Recharts hourly trends, and Leaflet zone maps.
- **Location Intelligence:** Debounced Open-Meteo geocoding search, explicit-permission browser geolocation (rounded for privacy), and saved preferred locations.
- **Clean-Air Window Intelligence:** Analyzes 24-hour hourly $\text{PM}_{2.5}/\text{PM}_{10}$ forecasts to rank relatively lower-pollution 2-hour windows with explicit safety disclaimers (never inventing windows when forecasts are unavailable).
- **Smart Family Routine Planner:** Generates, edits, and persists morning/afternoon/evening plans tailored to work/school schedules, commute modes, exercise habits, budget, and optional household sensitivities.
- **Indoor Air Quality Advisor:** Room-by-room guidance (`Bedroom`, `Living Room`, `Kitchen`, `Study Room`, `Children's Room`) filtered by budget, strictly prohibiting ozone generators and unsafe combustion-vent sealing.
- **Low-Emission Mobility Advisor:** Compares walking, cycling, metro, bus, carpool, EV, and petrol/diesel vehicles across tailpipe and Well-to-Wheel (WTW) emissions with a **Health Safety Priority Override** blocking active outdoor travel during severe smog.
- **Personal Impact Tracker:** Tracks sustainable trips and household actions with daily/weekly/monthly trend charts and transparent baseline formulas.
- **Community Clean-Air Action Center:** Sample-labeled neighborhood challenge templates and collective action logs storing only coarse neighborhood labels.
- **AI Clean-Air Assistant:** Answers family questions grounded in live location AQ, forecasts, and lifestyle profile via a 3-layer `Gemini -> Cloudflare Workers AI -> Deterministic` orchestrator.

---

## 3. Architecture Overview

```
Browser (React 19 + TypeScript + TanStack Query + Recharts + Leaflet + PWA)
  │  REST JSON (/api/v1/*)
  ▼
FastAPI Gateway (Pydantic v2 + Rate Limiter + 65 KB Body Cap + CORS + Security Headers)
  ├──► Environmental Service ──► Persistent TTL Cache (SQLite / PostgreSQL) ──► Open-Meteo AQ / Weather / Geocoding
  ├──► CPCB Indicative Calculator & WHO 2021 Threshold Evaluator
  ├──► Impact Engine (UK DESNZ/DEFRA Factors + Smog Health Overrides)
  ├──► Persistent Storage (SQLite local / Neon PostgreSQL cloud: Locations, Preferences, Routines, Impact, Community)
  └──► AI Orchestrator (Minimal Non-Sensitive Context)
         ├── 1. Google Gemini (google-genai SDK, Circuit Breaker)
         ├── 2. Cloudflare Workers AI (OpenAI-compatible REST, Circuit Breaker)
         └── 3. Deterministic Python Rule Engine (Always Available)
```

For full architectural details, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## 4. Technology Stack

- **Frontend:** React 19, TypeScript (strict), Vite 6, Tailwind CSS v4, TanStack Query, React Router 7, Recharts, Leaflet, Zod, Lucide Icons
- **Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2, SQLite (WAL mode) / PostgreSQL (`psycopg` v3), HTTPX, `google-genai`
- **Quality & Testing:** Pytest + `pytest-cov`, Ruff, Vitest + React Testing Library, ESLint (`jsx-a11y`), Playwright, `pip-audit`, `npm audit`

---

## 5. Application Screenshots

> All screenshots below were captured against the live local HawaSaathi application running with Open-Meteo telemetry and Gemini active.

### Environmental Decision Overview
![HawaSaathi Overview Dashboard](docs/assets/overview.png)

### Air Quality & WHO 2021 Guideline Comparison
![HawaSaathi Air Quality Explorer](docs/assets/air-quality.png)

### Low-Emission Mobility Advisor & Smog Safety Override
![HawaSaathi Smart Mobility](docs/assets/mobility.png)

### Indoor Air Quality Advisor
![HawaSaathi Indoor Air Advisor](docs/assets/indoor.png)

---

## 6. Prerequisites & Ubuntu Installation

### Prerequisites
- Ubuntu / Debian Linux
- Python `3.12+` (verified on Python `3.13.15`)
- Node.js `20+` and `npm` (verified on Node `v24.21.0`)
- `uv` (optional, recommended for fast Python setup; falls back to `python3 -m venv`)

### One-Command Setup
```bash
./scripts/setup.sh
```
This initializes `data/`, creates `.env` from `.env.example` (if missing), builds `backend/.venv`, installs Python and Node dependencies, and initializes the SQLite schema with starter data.

---

## 7. Environment & AI Provider Setup (Gemini, Cloudflare & Deterministic)

Copy `.env.example` to `.env` (`.env` is excluded from Git via `.gitignore`):

```dotenv
GEMINI_API_KEY=
GEMINI_MODEL=

CLOUDFLARE_ACCOUNT_ID=
CLOUDFLARE_API_TOKEN=
CLOUDFLARE_MODEL=

DATABASE_URL=sqlite:///./data/hawasaathi.db
ENVIRONMENT=development
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

### Layer 1 — Google Gemini Setup (Primary)
1. Create an API key in [Google AI Studio](https://aistudio.google.com/).
2. Set `GEMINI_API_KEY` in `.env`. Leave `GEMINI_MODEL=` blank to use the verified default (`gemini-3.5-flash`), or specify another supported Flash model.

### Layer 2 — Cloudflare Workers AI Setup (Backup)
1. Copy your Account ID and create a Workers AI API token in the Cloudflare Dashboard.
2. Set `CLOUDFLARE_ACCOUNT_ID` and `CLOUDFLARE_API_TOKEN` in `.env`.
3. Recommended low-latency free-tier model: `CLOUDFLARE_MODEL=@cf/meta/llama-3.1-8b-instruct-fast`. (If a configured reasoning model returns empty `content`, `CloudflareProvider` automatically retries once against `@cf/meta/llama-3.1-8b-instruct-fast`.)

### Layer 3 — Deterministic Local Engine (Mandatory Fallback)
If neither `GEMINI_API_KEY` nor Cloudflare credentials are set—or if both external providers time out, hit rate limits (`429`), or trip their circuit breakers—HawaSaathi automatically falls back to its modular Python deterministic engine (`backend/app/intelligence/deterministic.py`) and explicitly surfaces `AI Mode: Deterministic Local` in the UI.

---

## 8. Database & Local Execution

### Database Setup
The relational schema (`saved_locations`, `user_preferences`, `daily_routines`, `routine_activities`, `impact_records`, `community_challenges`, `community_participation`, `environmental_cache`) works with both SQLite (local dev) and PostgreSQL/Neon (`DATABASE_URL`), initializing automatically on backend startup or manually via:
```bash
cd backend && .venv/bin/python -m app.database.init_db
```
Relative `sqlite:///./...` paths in `DATABASE_URL` resolve consistently relative to the repository root.

### Development Startup
```bash
./scripts/dev.sh
```
- **Frontend:** `http://127.0.0.1:5173`
- **Backend Health Check:** `http://127.0.0.1:8000/api/v1/health`

---

## 9. Production Build & Deployment

### Production Frontend Build
```bash
cd frontend && npm run build
```
Outputs optimized, route-split static assets into `frontend/dist/`.

### Containerized / Production Deployment
Dockerfiles (`backend/Dockerfile`, `frontend/Dockerfile`), Nginx reverse-proxy configuration (`frontend/nginx.conf`), `render.yaml`, Cloudflare Pages rules (`frontend/public/_redirects`, `frontend/public/_headers`), and `docker-compose.yml` are included.
- **Free-Tier Cloud Hosting (Cloudflare Pages + Render + Neon PostgreSQL):** [docs/FREE_DEPLOYMENT_GUIDE.md](docs/FREE_DEPLOYMENT_GUIDE.md)
- **Container / Bare-Metal Deployment:** [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)

---

## 10. Testing & Quality Verification

Run the unified backend + frontend check suite:
```bash
./scripts/test.sh
```
This runs:
- Backend Ruff lint (`ruff check app tests`)
- Backend Pytest + coverage (`pytest --cov=app --cov-report=term-missing`)
- Frontend TypeScript strict check (`tsc --noEmit`)
- Frontend ESLint + `jsx-a11y` (`eslint src tests`)
- Frontend Vitest + React Testing Library (`vitest run`)
- Production Vite build (`npm run build`)

Run Playwright end-to-end journeys (against running backend & frontend servers):
```bash
cd frontend && NODE_PATH="$(pwd)/node_modules" npx playwright test -c ../e2e/playwright.config.ts
```
See [docs/TESTING.md](docs/TESTING.md) and [docs/FINAL_AUDIT.md](docs/FINAL_AUDIT.md) for detailed test evidence.

---

## 11. REST API Documentation

All endpoints are versioned under `/api/v1`:
- `GET /api/v1/health` — Service and SQLite readiness
- `GET /api/v1/air-quality` & `GET /api/v1/air-quality/forecast` — Current AQ, pollutants, weather, provenance, and Clean-Air Windows
- `GET /api/v1/locations/search`, `GET/POST /api/v1/locations/saved`, `DELETE /api/v1/locations/saved/{id}`
- `GET/PUT /api/v1/preferences`
- `GET /api/v1/routines`, `POST /api/v1/routines/generate`, `POST /api/v1/routines/save`, `DELETE /api/v1/routines/{id}`
- `GET /api/v1/indoor/recommendations`
- `POST /api/v1/mobility/compare`
- `GET /api/v1/impact/summary`, `POST /api/v1/impact/record`, `DELETE /api/v1/impact/record/{id}`
- `GET /api/v1/community/challenges`, `POST /api/v1/community/challenges/join`
- `POST /api/v1/assistant/chat`, `GET /api/v1/ai/status`

Full request/response contracts are documented in [docs/API.md](docs/API.md).

---

## 12. Environmental Data Sources & Scientific Methodology

- **Open-Meteo Air Quality & Weather APIs:** Supplies Copernicus CAMS gridded atmospheric model data (`modelled_grid`), never presented as physical ground-station readings.
- **CPCB National AQI Framework:** Implements official CPCB linear sub-index breakpoints and 3-pollutant / 16-hour data sufficiency rules. Because Open-Meteo lacks $\text{NH}_3$, $\text{Pb}$, and station averaging, Indian locations explicitly report **`indicative_modelled_cpcb`** alongside US AQI and European AQI.
- **WHO Global Air Quality Guidelines (2021):** Used as health-reference exceedance benchmarks.
- **Transport Emission Factors:** UK DESNZ/DEFRA passenger-km benchmarks (`g CO₂e/pkm`), transparently separating tailpipe and Well-to-Wheel (WTW) estimates (so EVs and urban metro never falsely appear as zero-lifecycle-emission).

Full references and formulas live in [docs/DATA_SOURCES.md](docs/DATA_SOURCES.md).

---

## 13. Security, Accessibility & Offline Limitations

- **Security:** Backend-only secret isolation, secret-redacting JSON logs (`redact_secrets`), `65 KB` payload cap (`413`), sliding-window rate limits (`429`), strict CORS, ORM parameterization, zero `dangerouslySetInnerHTML`, and audited dependencies (`pip-audit`, `npm audit --omit=dev`). See [docs/SECURITY.md](docs/SECURITY.md).
- **Accessibility:** Targets WCAG 2.2 AA with skip-to-content link, semantic `<nav>`/`<main>` landmarks, `eslint-plugin-jsx-a11y` enforcement, `prefers-reduced-motion` support, `<figcaption>` chart summaries, and icon + text severity badges.
- **Offline & PWA Boundaries:** `frontend/public/sw.js` caches the static application shell only. Live `/api/` data is never served from the service worker; SQLite-cached environmental data displays its exact timestamp and `is_stale` banner when upstream APIs are unreachable.

---

## 14. Troubleshooting

- **Ports `8000` or `5173` already in use:** Stop existing processes (`pkill -f uvicorn` / `pkill -f vite`) and run `./scripts/dev.sh`.
- **Assistant shows `Deterministic Local` despite `.env` keys:** Check `/settings` (`GET /api/v1/ai/status`) for circuit-breaker state or provider timeout/auth notes, and verify `.env` syntax.
- **Playwright cannot find `@playwright/test`:** Run from `frontend/` with `NODE_PATH="$(pwd)/node_modules"`.

---

## 15. Project Structure, Contributing & License

```
havasaathi/
├── backend/              # FastAPI app, SQLAlchemy models, AI providers, deterministic engine & Pytest suite
├── frontend/             # React + TypeScript + Vite SPA, charts, Leaflet map, PWA & Vitest suite
├── e2e/                  # Playwright E2E journeys
├── data/                 # Local SQLite database directory (git-ignored runtime DBs)
├── docs/                 # Architecture, API, Security, Testing, Deployment, Audit & Screenshots
├── scripts/              # setup.sh, dev.sh, test.sh
├── docker-compose.yml    # Multi-container production setup
├── .env.example          # Safe placeholder template
└── .gitignore
```

### Contribution Guidelines
1. Keep backend credentials strictly in `.env` and never commit secrets or local `.db` files.
2. Run `./scripts/test.sh` before submitting changes.
3. Preserve deterministic public-health safety overrides and honest environmental provenance labels.

### License
No open-source license has been selected yet; all rights remain reserved until an explicit `LICENSE` file is added by the repository maintainer.
