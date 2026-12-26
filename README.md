# Dharti Agri Rentals — MVP

Farm machinery rental platform (problem statement: `Agri_Equipment_Rental_Management_System.pdf`).
Svelte 5 frontend (`frontend/`) + FastAPI/SQLite backend (`backend/`).

## Run
```powershell
# backend (terminal 1) — http://localhost:8000/docs  (uv creates .venv from pyproject.toml + uv.lock; Python pinned to 3.15)
cd backend; uv sync; uv run uvicorn app:app --reload --port 8000
# frontend (terminal 2) — http://localhost:5173  (/api proxied to backend)
cd frontend; npm install; npm run dev
```
App opens on a landing page. **Only farmers can self-signup** (`POST /api/auth/register` rejects every other role with 403; passwords are pbkdf2-hashed, tokens are HMAC-signed). Manager and operator logins are created by the admin.
On backend startup the **static admin login** is ensured and printed to the console (also saved to `backend/admin_credentials.txt`, git-ignored). On the first migrated start, legacy demo logins are removed and any old `owner@dharti.in` / `dharti123` credentials are replaced by the admin login. Sign in with:
- **Owner (admin)** — Login ID `admin-f0748b9d@dharti.in` + password `3zLLJiK5zfssrJ` → separate **Owner dashboard** (core owner duties only; the sidebar shows just this dashboard — bookings/jobs/tools/maintenance/billing/farmers/manager desk are manager-only): profit per month (`GET /api/owner/profit`, last 12 months: income − diesel − operator pay, plus collected), busy/idle machine & operator summary, khata dues by village, operator pay for the period, subsidy, service/breakdown/spare alerts, per-machine P&L CSV, and **manager & operator login creation/reset** (embedded Admin · logins panel)
- **Manager** — created by the admin from the Admin · logins page → Manager desk (incoming requests, bigha/acres box, live fleet & manpower, rain/delay shift, small tools) + sees each operator's login history, work done, leaves, earnings, salary paid/due and activity log + operations tabs
- **Operator** — created by the admin from the Admin · logins page (no self-signup) → my assigned jobs, start job, complete job (hour-meter, stuck hours, acres, photo, diesel, farmer confirm), diesel fill, my completed jobs
- **Farmer** — self-signup → book a machine, my bookings & queue status, saved fields (bigha converter), my bills & payment history

Admin-only endpoints require the admin's bearer token: `POST /api/operators` (creates the operator record with login ID + password), `POST /api/operators/{id}/account` (set/reset operator login), `GET /api/admin/accounts` (list admin, managers, operators), `POST /api/admin/managers` (create manager login), `POST /api/admin/managers/{id}/account` (set/reset manager login), `GET /api/owner/profit` (last-12-months profit). Managers log salary via `POST /api/operators/{id}/salary`, and every operator login/job completion/leave change is recorded in `operator_logs` (`GET /api/operator-logs`). Farmer signups link to an existing farmer by name or create a new khata record.
Also seeded on first start: 8 tractors, 5 seed drills, 2 harvesters (CH2 broken down, service 80h overdue), 2 straw reapers,
18 small tools, 10 operators (2 on leave), 5 farmers with saved fields, spares + subsidy record. Note: auth currently gates the UI; data endpoints remain open for the MVP demo.

## Scene → feature map
| Scene | MVP |
|---|---|
| Calls before monsoon | Booking inbox incl. missed-call/WhatsApp source; fields saved once in acres (bigha converter); Hindi SMS preview on confirm |
| After 100mm rain | Fair FIFO queue (visible order); assign checks machine/operator overlap incl. 60-min travel buffer → 409; group discount |
| Stuck in black soil | Job record: start/end hour-meter, stuck hrs excluded, acres, photo name, farmer confirm → auto-bill; diesel logged per machine/job |
| Whitefly in August | Tool checkout/return w/ condition, ₹300/day, ₹1,000 deposit (damage deducted, rest refunded), late-day line, overdue flags |
| Wheat harvest March | Service due by engine-hours (+mark serviced), breakdown alerts mechanic + counts waiting farmers, low-spare alerts, harvest→straw-reaper suggestion |
| Owner after wheat sold | Dashboard (today/week/season): per-machine income/net/utilisation, dues by village, operator pay, 40% harvester subsidy, copy/CSV share; invoices (GST 0%), cash/UPI/mandi payments, Hindi reminders |

Assumptions (flagged in UI): 1 MP bigha ≈ 0.27 acre (district-varying); Straw Reaper ₹800/acre; diesel ₹95/L cost estimate; photo is a file name, no upload yet.
