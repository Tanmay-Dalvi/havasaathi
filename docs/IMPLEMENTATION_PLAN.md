# HawaSaathi — Implementation Plan

## Phase 1: Foundation & Contracts (Agent 1)
- Initialize directory layout (`backend/`, `frontend/`, `data/`, `docs/`, `scripts/`, `e2e/`).
- Establish `.env.example`, `.gitignore`, and local Ubuntu scripts (`scripts/setup.sh`, `scripts/dev.sh`, `scripts/test.sh`).
- Document architecture, API contracts, and agent coordination.

## Phase 2: Environmental Intelligence, Calculations & Persistence (Agents 3 & 5)
- Implement SQLite + SQLAlchemy async/sync session management with reproducible schema creation and indexes.
- Implement `OpenMeteoClient` for Air Quality (`pm2_5`, `pm10`, `no2`, `o3`, `co`, `so2`, `us_aqi`, `european_aqi`), Geocoding, and Weather (`temperature_2m`, `relative_humidity_2m`, `wind_speed_10m`) with TTL caching, timeouts, and stale-data tracking.
- Implement CPCB National AQI sub-index calculator with explicit 16-hour / 3-pollutant sufficiency checks and indicative labeling when instantaneous/hourly modelled inputs are used.
- Implement transparent Transport & Impact Calculation Service with verified emission factors (DEFRA/DESNZ & IPCC/CEA references), unit metadata, and uncertainty notes.
- Implement modular Deterministic Rule Engine (`safety.py`, `deterministic.py`, `sources.py`) covering:
  - Pollution severity interpretation & vulnerable-group safety overrides
  - Clean-Air Window analyzer over valid hourly forecasts
  - Smart Family Routine generator
  - Indoor Air Quality room-by-room advisor (excluding unsafe sealing or ozone generators)
  - Low-Emission Mobility comparator (never recommending outdoor walking/cycling in hazardous air)
  - Community challenge & deterministic assistant fallback

## Phase 3: AI Provider Architecture & FastAPI Layer (Agents 3 & 4)
- Implement `GeminiProvider` using the official `google-genai` SDK with timeout, bounded exponential backoff + jitter, permanent-error classification, and circuit breaker.
- Implement `CloudflareProvider` using the official Workers AI OpenAI-compatible REST API (`@cf/meta/llama-3.1-8b-instruct-fast` default) with timeout, retries, 429 handling, and circuit breaker.
- Implement `AIOrchestrator` (Gemini -> Cloudflare -> Deterministic) with minimum-necessary context filtering, Pydantic validation, safety-override enforcement, and explicit `intelligence_mode` reporting (`gemini` | `cloudflare` | `deterministic`).
- Implement FastAPI `/api/v1/*` routes with strict Pydantic input validation, request-size limits, in-memory sliding-window rate limiting on expensive endpoints, restricted CORS, and safe error responses.

## Phase 4: Frontend Application, Design System & PWA (Agents 2 & 6)
- Scaffold Vite + React + TypeScript + Tailwind CSS application with light-neutral canvas, deep forest green (`#14452F`), teal (`#0D9488`), and accessible amber/red severity indicators (paired with icons and text badges — never color alone).
- Build accessible layout shell with skip-to-content link, keyboard-navigable sidebar/mobile drawer, independent status indicators (Network connectivity, Backend API, AI Intelligence Mode, Data Provenance/Freshness).
- Implement all 9 functional pages:
  1. Overview (Executive environmental dashboard + live conditions + Clean-Air Window summary + quick actions)
  2. Air Quality (Detailed pollutant cards, CPCB vs US/EU AQI methodology disclosure, Recharts hourly actual vs forecast charts, Leaflet location map)
  3. Daily Planner (Lifestyle onboarding, Smart Family Routine generator, timeline editor, save/regenerate)
  4. Indoor Air (Room-based advisor: Bedroom, Living Room, Kitchen, Study, Children's Room with budget & constraint filters)
  5. Smart Mobility (Transport comparison matrix, Recharts emissions bar chart, safety override banner during severe smog)
  6. My Impact (Interactive trip/action logger, daily/weekly progress charts, transparent formula & uncertainty breakdown)
  7. Community (Sample-marked community challenges, collective travel goals, join & activity logging without exposing precise user locations)
  8. AI Assistant (Context-aware assistant backed by live AQ + user routine, deterministic fallback support, source citations)
  9. Settings (Location search & preferred city, lifestyle preferences, AI provider diagnostics, cache/privacy controls)
- Add PWA `manifest.webmanifest`, SVG app icons, and offline-shell service worker (`sw.js`) that separates app-shell caching from live data staleness.

## Phase 5: Verification, Security, Performance & Improvement Loop (Agents 7 & 8)
- Backend Pytest suite: unit, integration, security, and AI provider fault-injection tests targeting >=90% coverage on business logic.
- Frontend Vitest + React Testing Library component & accessibility tests + TypeScript strict check + ESLint + Ruff.
- Playwright E2E suite testing all 10 competition user journeys across desktop & mobile viewports and keyboard-only navigation.
- Security audit (`pip-audit` / `npm audit` / secret grep / CORS & header checks) and performance measurement (`vite build` bundle analysis, API latency benchmarks).
- Execute iterative improvement cycles documented in `docs/EVALUATION_REPORT.md` until all acceptance criteria are verified.
