# HawaSaathi — Multi-Agent Coordination Plan

## Mission
Deliver **HawaSaathi**, an AI-powered Winter Smog & Community Protection Platform inside the workspace root, built across eight specialized engineering roles with strict file ownership, continuous integration, and evidence-backed verification.

## Agent Roster & Explicit Ownership

| Role | Responsibility | Owned Directories / Files |
| :--- | :--- | :--- |
| **Agent 1 — Lead Architect** | System architecture, API contracts, schema alignment, integration approval, master plan, `README.md`, `docs/ARCHITECTURE.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/AGENT_COORDINATION.md` | `docs/`, `README.md`, `.env.example`, `.gitignore`, `scripts/` |
| **Agent 2 — Frontend Engineer** | React + TypeScript + Vite application, routing, TanStack Query hooks, Zod validation, Leaflet map, Recharts visualizations, PWA manifest & service worker | `frontend/src/pages/`, `frontend/src/hooks/`, `frontend/src/services/`, `frontend/src/types/`, `frontend/src/charts/`, `frontend/public/` |
| **Agent 3 — Backend Engineer** | FastAPI app factory, SQLAlchemy/SQLite persistence, Pydantic schemas, rate limiting, CORS, request-size limits, structured logging, versioned REST endpoints | `backend/app/main.py`, `backend/app/core/`, `backend/app/database/`, `backend/app/models/`, `backend/app/schemas/`, `backend/app/api/` |
| **Agent 4 — AI Integration Engineer** | Gemini (`google-genai`) primary provider, Cloudflare Workers AI backup REST client, centralized provider orchestrator, circuit breakers, bounded retries, prompt safety & validation | `backend/app/providers/`, `backend/app/intelligence/orchestrator.py`, `backend/app/intelligence/prompts.py` |
| **Agent 5 — Environmental Intelligence Engineer** | Open-Meteo Air Quality, Geocoding, Weather clients, CPCB indicative calculator & methodology registry, clean-air windows, deterministic rule engine, DEFRA/IPCC emission factors & impact math | `backend/app/environmental/`, `backend/app/calculations/`, `backend/app/intelligence/deterministic.py`, `backend/app/intelligence/safety.py`, `backend/app/intelligence/sources.py`, `docs/DATA_SOURCES.md` |
| **Agent 6 — UI/UX & Accessibility Engineer** | Design system tokens (deep forest green, teal accents, light neutral palette), WCAG 2.2 AA semantics, keyboard navigation, skip links, focus rings, accessible charts, responsive layouts | `frontend/src/styles/`, `frontend/src/layouts/`, `frontend/src/components/` |
| **Agent 7 — Security & Performance Engineer** | Secret scanning, dependency audits, security headers, CORS/rate-limit verification, bundle size analysis, caching efficiency, performance profiling | `docs/SECURITY.md`, security & performance audit scripts/checks |
| **Agent 8 — QA & Evaluation Engineer** | Pytest unit/integration/security/provider-contract suites, Vitest + React Testing Library component suites, Playwright E2E user journeys, autonomous improvement loop logs | `backend/tests/`, `frontend/tests/`, `e2e/`, `docs/EVALUATION_REPORT.md`, `docs/TESTING.md`, `docs/FINAL_REPORT.md` |

## Coordination Protocol
1. **Contract-First Integration:** Agent 1 defines REST API contracts (`/api/v1/*`) and shared data models before Agents 2, 3, 4, and 5 implement against them.
2. **Disjoint Ownership:** Each agent writes only within its assigned directories. Cross-cutting contract changes require Lead Architect review.
3. **Safety Precedence:** Deterministic public-health safety rules (Agent 5) always override AI-generated suggestions (Agent 4).
4. **Honesty & Provenance:** Modelled grid data (Open-Meteo CAMS) is never labeled as station observations, and US/European AQI is never labeled as official Indian CPCB AQI.
5. **Continuous Verification:** After each integration milestone, Agent 8 runs backend Pytest, frontend Vitest, type checks, linters, and Playwright E2E tests, logging findings in `docs/EVALUATION_REPORT.md`.
