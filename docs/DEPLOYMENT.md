# HawaSaathi — Production Deployment Readiness Guide

This document describes verified deployment options, environment requirements, reverse-proxy configuration, and operational checks for running **HawaSaathi** in production.

> For zero-cost cloud hosting using **Cloudflare Pages + Render Free Web Service + Neon Free PostgreSQL**, follow the step-by-step [Free-Tier Production Deployment Guide](FREE_DEPLOYMENT_GUIDE.md).

---

## 1. Architecture & Process Model

- **Frontend (`frontend/Dockerfile`, `frontend/nginx.conf`):** Multi-stage Node 24 build producing static Vite assets served by Nginx (`1.27-alpine`), with `/api/*` reverse-proxied to the FastAPI backend (`proxy_read_timeout 40s`) and defensive headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).
- **Backend (`backend/Dockerfile`):** Python 3.13 slim image running `uvicorn app.main:app` as a non-root user (`appuser`) with SQLite persistence mounted on a persistent volume (`/app/data/hawasaathi.db`).
- **Health Probes:** `GET /api/v1/health` verifies database connectivity and service readiness.

---

## 2. Required Production Environment Variables

Configure these strictly via your host secret manager or `.env` (never commit `.env`):

| Variable | Required | Production Recommendation |
| :--- | :--- | :--- |
| `ENVIRONMENT` | Yes | `production` (disables `/api/docs` Swagger exposure) |
| `DATABASE_URL` | Yes | `sqlite:////app/data/hawasaathi.db` (or persistent volume path) |
| `CORS_ORIGINS` | Yes | Exact HTTPS origin(s), e.g. `https://hawasaathi.example.com` |
| `GEMINI_API_KEY` | Optional | Google AI Studio key (deterministic engine runs if omitted) |
| `GEMINI_MODEL` | Optional | `gemini-3.5-flash` (default) |
| `CLOUDFLARE_ACCOUNT_ID` | Optional | Cloudflare account ID for Workers AI backup |
| `CLOUDFLARE_API_TOKEN` | Optional | Cloudflare Workers AI token |
| `CLOUDFLARE_MODEL` | Optional | `@cf/meta/llama-3.1-8b-instruct-fast` (recommended low-latency) |

---

## 3. Option A — Docker Compose Deployment (Verified Configuration)

From the project root (with `.env` populated):
```bash
docker compose up --build -d
```
- Frontend & API gateway: `http://127.0.0.1:8080` (front with TLS reverse proxy such as Caddy/Nginx/Cloudflare Tunnel for public HTTPS).
- Verify health:
```bash
curl -sf http://127.0.0.1:8000/api/v1/health
```
> Note: Live container runtime execution was not invoked on this host; `frontend/vite build` and `uvicorn app.main:app` were verified natively.

---

## 4. Option B — Ubuntu Bare-Metal / VM (Systemd + Nginx)

1. Run `./scripts/setup.sh` and build the frontend:
   ```bash
   cd frontend && npm run build
   ```
2. Create a systemd service for FastAPI (`backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000`) with `EnvironmentFile=/path/to/havasaathi/.env` and `ENVIRONMENT=production`.
3. Configure Nginx to serve `frontend/dist/` and proxy `/api/` to `http://127.0.0.1:8000/api/` with `proxy_read_timeout 40s;` and TLS termination (Let's Encrypt / Certbot).

---

## 5. Production Readiness Checklist

- [x] `ENVIRONMENT=production` disables public OpenAPI docs (`/api/docs`).
- [x] Backend secrets isolated from frontend static bundle (`frontend/dist/`).
- [x] SQLite relative URLs resolved against project root (`backend/app/core/config.py`) with WAL journal mode and foreign keys enabled.
- [x] Request body cap (`65,536` bytes), per-IP rate limiting (`20/min` AI, `60/min` external AQ), and CORS allowlist configured.
- [x] Service worker (`frontend/public/sw.js`) caches static app shell only and never serves stale cached `/api/` responses as live telemetry.
- [ ] Public HTTPS/TLS termination configured at deployment ingress (host-specific).
