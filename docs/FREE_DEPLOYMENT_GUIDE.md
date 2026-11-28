# HawaSaathi — Free-Tier Production Deployment Guide

Deploy **HawaSaathi** at zero hosting cost using:
- **Database:** Neon Free PostgreSQL
- **Backend API:** Render Free Web Service
- **Frontend SPA + PWA:** Cloudflare Pages
- **AI Stack:** Google Gemini (primary) → Cloudflare Workers AI (backup) → Deterministic Python Engine (always available)

---

## 1. Create a Neon Free PostgreSQL Project

1. Sign in to [Neon Console](https://console.neon.tech/) and click **New Project**.
2. Configure:
   - **Project name:** `hawasaathi`
   - **PostgreSQL version:** `16` or `17`
   - **Region:** Pick the region closest to your Render deployment (e.g., `AWS US East (Ohio)` / `Singapore` / `Frankfurt`).
3. Click **Create Project**.

## 2. Obtain the Pooled PostgreSQL Connection String

1. In your Neon project dashboard, open **Connection Details**.
2. Enable **Connection pooling** (the hostname will include `-pooler`, e.g., `ep-xxx-pooler.us-east-2.aws.neon.tech`).
3. Copy the connection string:
   ```text
   postgresql://<USER>:<PASSWORD>@<HOST>-pooler.<REGION>.aws.neon.tech/neondb?sslmode=require
   ```
   - HawaSaathi automatically normalizes `postgres://` and `postgresql://` into `postgresql+psycopg://` (using `psycopg` v3), enforces `sslmode=require` on remote hosts, and configures `pool_pre_ping=True`, `pool_recycle=270`, and `pool_size=5` for Neon's 5-minute auto-suspend.

---

## 3. Configure & Deploy the Backend on Render (Free Web Service)

1. Sign in to [Render Dashboard](https://dashboard.render.com/) and click **New +** → **Web Service** (or **Blueprint** using `render.yaml` in the repo root).
2. Connect GitHub repository **`Tanmay-Dalvi/havasaathi`** (`main` branch).
3. Enter these exact **Web Service** fields:
   - **Name:** `hawasaathi-api`
   - **Region:** Same region as your Neon database
   - **Root Directory:** `backend`
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --timeout-keep-alive 30`
   - **Instance Type:** `Free` (512 MB RAM)
4. Under **Advanced** → **Health Check Path**, set:
   ```text
   /api/v1/health
   ```

## 4. Add Backend Environment Variables on Render

In Render → **Environment**, add:

| Key | Value |
| :--- | :--- |
| `ENVIRONMENT` | `production` |
| `LOG_LEVEL` | `INFO` |
| `DATABASE_URL` | Your **Neon pooled** `postgresql://...` connection string |
| `CORS_ORIGINS` | `https://<your-pages-project>.pages.dev` (add custom domain comma-separated if used; update after Step 8) |
| `GEMINI_API_KEY` | Your Google AI Studio API key (`AIza...`, no surrounding quotes) |
| `GEMINI_MODEL` | `gemini-3.5-flash` (optional; defaults to `gemini-3.5-flash`) |
| `CLOUDFLARE_ACCOUNT_ID` | Your 32-character hex Cloudflare Account ID |
| `CLOUDFLARE_API_TOKEN` | Your Cloudflare Workers AI API token (**Workers AI: Read/Edit** scope) |
| `CLOUDFLARE_MODEL` | `@cf/meta/llama-3.1-8b-instruct-fast` |

> **Important (`sync: false` in `render.yaml`):** Because AI credentials are never stored in Git, you must add `GEMINI_API_KEY`, `CLOUDFLARE_ACCOUNT_ID`, and `CLOUDFLARE_API_TOKEN` manually in the Render Dashboard (**Environment** tab of `hawasaathi-api`) without surrounding quotes or placeholder values, then save/redeploy and verify `GET /api/v1/ai/status` reports `"status": "ready"`.

## 5. Deploy & Verify Backend

1. Click **Create Web Service**. Render installs dependencies, binds to `0.0.0.0:$PORT`, automatically creates all 8 PostgreSQL tables via `init_db()`, and seeds starter challenges if empty.
2. Confirm your Render URL (`https://hawasaathi-api.onrender.com`) responds healthy:
   ```bash
   curl -sf https://hawasaathi-api.onrender.com/api/v1/health
   ```
   Expected response includes `"status":"ok","database_ready":true`.

---

## 6. Connect GitHub to Cloudflare Pages (Frontend)

1. Sign in to [Cloudflare Dashboard](https://dash.cloudflare.com/) → **Workers & Pages** → **Create** → **Pages** → **Connect to Git**.
2. Select repository **`Tanmay-Dalvi/havasaathi`** (`main` branch).

## 7. Configure Frontend Build Settings

Set these exact **Build configuration** fields:
- **Project name:** `hawasaathi`
- **Production branch:** `main`
- **Root directory:** `frontend`
- **Framework preset:** `Vite` (or `None`)
- **Build command:** `npm run build`
- **Build output directory:** `dist`

> `frontend/public/_redirects` (`/* /index.html 200`) and `frontend/public/_headers` are automatically copied into `dist/` for React Router deep links, security headers, and static asset caching.

## 8. Set `VITE_API_BASE_URL` on Cloudflare Pages

Under Cloudflare Pages → **Settings** → **Environment variables** (Production):

| Variable | Value |
| :--- | :--- |
| `VITE_API_BASE_URL` | `https://hawasaathi-api.onrender.com` (your exact Render HTTPS URL, no trailing slash) |
| `NODE_VERSION` | `24` (or `20`) |

> **Security Rule:** Never add `GEMINI_API_KEY`, `CLOUDFLARE_API_TOKEN`, or `DATABASE_URL` to Cloudflare Pages `VITE_` variables. Only `VITE_API_BASE_URL` belongs in the frontend build.

Trigger a deployment on Cloudflare Pages so Vite bakes `VITE_API_BASE_URL` into the bundle.

## 9. Configure Production CORS on Render

Copy your live Cloudflare Pages URL (e.g., `https://hawasaathi.pages.dev`) and update `CORS_ORIGINS` on Render:
```text
https://hawasaathi.pages.dev
```
Save changes on Render (restarts the service cleanly with the exact allowed origin).

---

## 10. Test the Deployed Application

1. Open `https://hawasaathi.pages.dev`.
2. Verify header badges show **Browser Online**, **Backend Connected**, and your active **AI Mode** (`Gemini`, `Cloudflare Backup`, or `Deterministic Local`).
3. Search and save a city on **Overview**, refresh a deep route like `/air-quality` (confirms `_redirects` SPA routing), generate and save a routine on **Daily Planner**, log a trip on **My Impact**, and verify persistence across a Render service restart (proves Neon PostgreSQL persistence).
4. Test `/assistant` and `/settings`.

---

## 11. Troubleshooting Cold Starts & Database Errors

- **Render Free Tier Cold Starts (20–45s):** Render spins down idle free services after 15 minutes of inactivity. The frontend allows `25s` for `/health`, `30s` for standard API requests, and `45s` for AI assistant/routine endpoints so initial wakeups recover without false timeout banners.
- **Neon Auto-Suspend Wakeup Errors:** Neon suspends free-tier compute after 5 minutes of idle time. FastAPI's startup lifespan retries database initialization up to 3 times, and SQLAlchemy uses `pool_pre_ping=True` + `pool_recycle=270` to transparently replace closed connections.
- **CORS Blocked in Browser Console:** Ensure `CORS_ORIGINS` on Render matches your exact `https://...pages.dev` origin with **no trailing slash**.
- **502 / SSL Errors on `DATABASE_URL`:** Verify you copied Neon's **pooled** connection string (`-pooler` hostname) with `sslmode=require`.
