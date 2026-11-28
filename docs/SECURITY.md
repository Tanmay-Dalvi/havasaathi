# HawaSaathi — Security Audit & Controls

## 1. Secret & Credential Isolation
- External AI provider keys (`GEMINI_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN`) live strictly in `.env` (excluded from Git via `.gitignore`).
- Frontend bundle contains zero provider credentials; all AI calls traverse FastAPI `/api/v1/*`.
- `backend/app/core/logging.py` (`redact_secrets`) scrubs API key patterns (`AIza...`), `Bearer` tokens, and `key/token/secret` assignments from structured JSON logs.
- Secret scan across `backend/app/`, `frontend/src/`, and `.env.example` verified 0 hardcoded credentials.

## 2. Input Validation & Injection Protection
- **Backend:** Strict Pydantic v2 schemas enforce numeric bounds (`latitude` [-90, 90], `longitude` [-180, 180], `distance_km` <= 300), enum literals, and string length limits.
- **SQL Injection:** All database persistence uses SQLAlchemy ORM / bound parameters (`text("SELECT 1")` only for health probe); zero raw SQL string interpolation.
- **XSS:** React JSX escapes rendered strings by default; zero `dangerouslySetInnerHTML` calls anywhere in `frontend/src/`.
- **Command Injection:** Zero `subprocess` / `os.system` / shell execution inside application runtime.

## 3. API Gateway & Transport Hardening
- **Request Size Limit:** `SecurityAndSizeLimitMiddleware` rejects payloads exceeding `65,536` bytes (`413 Content Too Large`).
- **Rate Limiting:** `SlidingWindowRateLimiter` enforces per-IP caps on external environmental lookups (`60/min`) and AI generation/assistant endpoints (`20/min`).
- **CORS:** Restricted to configured `CORS_ORIGINS` (`http://localhost:5173`, `http://127.0.0.1:5173`), `allow_credentials=False`, explicit method/header allowlists.
- **Security Headers:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, `Permissions-Policy: geolocation=(self)`, `Cache-Control: no-store`.
- **Privacy Minimization:** Coordinates are rounded to 2 decimal places (`~1.1 km`) before caching/display, community logs use coarse neighborhood labels only, and sensitive personal vulnerability free-text is excluded from external AI prompts.

## 4. Dependency Vulnerability Audit
- **Python (`pip-audit -r requirements.txt`):** 0 known vulnerabilities found.
- **Node Production Dependencies (`npm audit --omit=dev`):** Initial audit flagged high-severity `zod <4.6.6` (`GHSA-mrhx-c7xc-m3w5`); upgraded `zod` to `^4.6.7`, resolving all production high/critical vulnerabilities (0 remaining).
- **Dev-only Note:** Development test/build tooling (`esbuild`/vite dev server) is not shipped in production static assets (`frontend/dist/`).
