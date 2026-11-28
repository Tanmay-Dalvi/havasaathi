# HawaSaathi — Testing Strategy & Suite Guide

## Test Pyramid

### 1. Backend Unit, Contract & Integration Tests (`backend/tests/`)
- `test_environmental_cpcb.py`: CPCB sub-index breakpoints, 16-hour / 3-pollutant sufficiency rules, Clean-Air Window analysis, Open-Meteo caching, stale fallback, unavailable fallback, and geocoding failure handling.
- `test_calculations_and_safety.py`: Reference emission factor math (DEFRA/DESNZ tailpipe + WTW), smog safety overrides blocking walking/cycling during poor/severe air, deterministic safety guardrails (blocking ozone generators, medical diagnoses, outdoor running in severe smog), and deterministic routine/indoor/assistant outputs.
- `test_ai_providers_and_orchestrator.py`: Fault-injection suite simulating Gemini success, timeout, 429, 500, 401/403 invalid credentials, malformed JSON; Cloudflare success, timeout, 429, 503; unconfigured credentials; both providers failing -> deterministic fallback; and secret redaction in logs.
- `test_api_and_security.py`: FastAPI REST contract tests across all `/api/v1/*` endpoints plus security validation (422 invalid coords, SQL injection parameterization, 413 payload size limit, 429 sliding-window rate limiter, defensive response headers).
- `test_coverage_edge_cases.py`: Meteorological dispersion notes, circuit breaker half-open recovery, preferences CRUD, and 404/error branches.

### 2. Frontend Component & Accessibility Tests (`frontend/tests/`)
- `App.test.tsx`: Vitest + React Testing Library verifying skip-link & landmarks, dashboard provenance & severity badges, Daily Planner routine generation & editing, Smart Mobility safety override & Zod validation, Personal Impact Tracker validation, AI Assistant deterministic indicator, and independent Browser Offline state.

### 3. End-to-End Playwright Suite (`e2e/journeys.spec.ts`)
Covers all 10 competition user journeys against a live FastAPI + Vite stack:
1. Location selection + Air Quality provenance
2. Personalized Daily Routine generation, editing & persistence
3. Indoor Air Advisor budget & room filtering
4. Smart Mobility emissions comparison
5. Personal Impact Tracker logging + Community Challenge participation
6. AI Assistant contextual query
7. Deterministic mode without external AI keys
8. Environmental API failure simulation -> honest unavailable state
9. Mobile viewport (`390x844`) responsive drawer & layout
10. Keyboard navigation (`Tab` to skip link and interactive controls)

## Running Tests
```bash
./scripts/test.sh
```
For Playwright E2E (with backend + frontend running):
```bash
cd frontend && npx playwright test -c ../e2e/playwright.config.ts
```
