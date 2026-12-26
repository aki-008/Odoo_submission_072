# Dharti Agri Rentals — MVP

Farm machinery rental management platform (problem statement: `Agri_Equipment_Rental_Management_System.pdf`) built with **Svelte 5 + Vite** (`frontend/`) and **FastAPI + SQLAlchemy/SQLite** (`backend/`).

## Live Deployment

- **App:** https://odoosubmission072.vercel.app/
- Deployed via **Vercel Services** ([vercel.json](vercel.json)):
  - `frontend/` (Vite) serves all UI routes (`/(.*)`)
  - `backend/` (FastAPI `app:app`) serves `/api/:path*`

---

## Tech Stack

- **Frontend:** Svelte 5, TypeScript, Vite 6
- **Backend:** FastAPI, SQLAlchemy, Pydantic, pandas, openpyxl, SQLite (or external DB via `DATABASE_URL`)
- **Auth:** `pbkdf2` password hashing + HMAC-signed bearer tokens (stdlib only)
- **Deployment:** Vercel Services

---

## Project Structure

```text
.
├── backend/
│   ├── app.py               # FastAPI API, SQLAlchemy models, auth, and seeding
│   ├── pyproject.toml       # Python 3.15 dependencies (managed with uv)
│   └── uv.lock
├── frontend/
│   ├── src/
│   │   ├── App.svelte       # Main UI
│   │   └── lib/api.ts       # API client (uses VITE_API_URL or relative /api)
│   ├── package.json
│   └── vite.config.ts       # Dev proxy /api -> http://localhost:8000
├── .env.example             # Environment variable template
├── vercel.json              # Vercel Services config (frontend + backend)
└── README.md
```

---

## Local Setup

### 1. Environment variables

Copy `.env.example` to `.env` and set a strong `AUTH_SECRET` (required by `backend/app.py` at startup):

```powershell
Copy-Item .env.example .env
# Generate a secret if needed:
# python -c "import secrets; print(secrets.token_hex(32))"
```

| Variable | Required | Description |
| --- | --- | --- |
| `AUTH_SECRET` | Yes | HMAC signing key for bearer tokens (backend crashes at startup if unset). |
| `VITE_API_URL` | No | Backend base URL for the frontend. Leave empty when using Vite's dev proxy or Vercel Services rewrites. |
| `DATABASE_URL` | No | SQLAlchemy database URL. Defaults to `sqlite:///dharti.db` locally and `sqlite:////tmp/dharti.db` on Vercel. |

### 2. Run Backend

Requires [`uv`](https://docs.astral.sh/uv/) (creates `.venv` from `pyproject.toml` + `uv.lock`; Python pinned to `3.15`). API docs are served at `http://localhost:8000/docs`.

```powershell
cd backend
uv sync
uv run --env-file ../.env uvicorn app:app --reload --port 8000
```

### 3. Run Frontend

Runs at `http://localhost:5173` with `/api` proxied to `http://localhost:8000`.

```powershell
cd frontend
npm install
npm run dev
```

---

## Roles & Access

The app opens on a landing page. **Only farmers can self-signup** (`POST /api/auth/register` rejects every other role with `403`). Manager and operator accounts are created by the admin.

On backend startup (and lazily on first auth request in serverless environments), the static admin login is ensured, printed to the console, and saved to `backend/admin_credentials.txt` (git-ignored when writable). On first migrated start, legacy demo logins are removed and any old `owner@dharti.in` / `dharti123` credentials are replaced by the admin login.

| Role | Access |
| --- | --- |
| **Owner (Admin)** | Login ID `admin-f0748b9d@dharti.in` / Password `3zLLJiK5zfssrJ` → Dedicated **Owner dashboard**: profit per month (last 12 months: income − diesel − operator pay, plus collected), busy/idle fleet & operator summary, khata dues by village, operator pay, subsidy, service/breakdown/spare alerts, per-machine P&L CSV, and manager/operator login creation & reset. |
| **Manager** | Created by admin → Manager desk (incoming requests, bigha/acres converter, live fleet & manpower, rain/delay shift, small tools), operator login history, work done, leaves, earnings, salary paid/due, activity log, and operations tabs. |
| **Operator** | Created by admin → Assigned jobs, start/complete job (hour-meter, stuck hours, acres, photo, diesel, farmer confirm), diesel fills, completed jobs. |
| **Farmer** | Self-signup → Book a machine, bookings & queue status, saved fields (bigha converter), bills & payment history. |

---

## Key Endpoints

- **Auth:** `POST /api/auth/register` (farmer only), `POST /api/auth/login`
- **Admin-only (requires admin bearer token):**
  - `POST /api/operators` — create operator with login ID + password
  - `POST /api/operators/{id}/account` — set/reset operator login
  - `GET /api/admin/accounts` — list admin, managers, and operators
  - `POST /api/admin/managers` — create manager login
  - `POST /api/admin/managers/{id}/account` — set/reset manager login
  - `GET /api/owner/profit` — last 12 months profit breakdown
- **Manager / Operations:**
  - `POST /api/operators/{id}/salary` — log operator salary
  - `GET /api/operator-logs` — operator login, job completion, and leave activity logs

Seeded on first start: 8 tractors, 5 seed drills, 2 harvesters (CH2 broken down, service 80h overdue), 2 straw reapers, 18 small tools, 10 operators (2 on leave), 5 farmers with saved fields, spares, and a subsidy record.

> **Note:** Auth currently gates the UI; some data endpoints remain open for the MVP demo.

---

## Feature Map (Problem Statement → MVP)

| Scene | MVP Feature |
| --- | --- |
| Calls before monsoon | Booking inbox incl. missed-call/WhatsApp source; fields saved once in acres (bigha converter); Hindi SMS preview on confirm |
| After 100mm rain | Fair FIFO queue (visible order); assign checks machine/operator overlap incl. 60-min travel buffer (`409` on conflict); group discount |
| Stuck in black soil | Job record: start/end hour-meter, stuck hrs excluded, acres, photo name, farmer confirm → auto-bill; diesel logged per machine/job |
| Whitefly in August | Tool checkout/return w/ condition, ₹300/day, ₹1,000 deposit (damage deducted, rest refunded), late-day line, overdue flags |
| Wheat harvest March | Service due by engine-hours (+ mark serviced), breakdown alerts mechanic + counts waiting farmers, low-spare alerts, harvest → straw-reaper suggestion |
| Owner after wheat sold | Dashboard (today/week/season): per-machine income/net/utilisation, dues by village, operator pay, 40% harvester subsidy, copy/CSV share; invoices (GST 0%), cash/UPI/mandi payments, Hindi reminders |

---

## Deploying to Vercel

1. Push the repository to GitHub and import it into Vercel.
2. Vercel detects both services automatically from [vercel.json](vercel.json).
3. Add **`AUTH_SECRET`** under **Project Settings → Environment Variables** (leave `VITE_API_URL` unset).
4. *(Recommended for production)* Set **`DATABASE_URL`** to a persistent hosted database (e.g., Postgres/Turso/Supabase). Without `DATABASE_URL`, the backend uses `/tmp/dharti.db` on Vercel, which is ephemeral across cold starts.

---

## Assumptions

Flagged in the UI:
- `1` MP bigha ≈ `0.27` acre (district-varying)
- Straw Reaper rate: ₹800/acre
- Diesel cost estimate: ₹95/L
- Job photo is recorded as a file name (no file storage/upload yet)
