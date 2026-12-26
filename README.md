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
App opens on a landing page with login/signup (`POST /api/auth/register|login`, pbkdf2-hashed passwords, HMAC token).
Each role gets its own dashboard and sidebar navigation after login:
- **Owner** — `owner@dharti.in` / `dharti123` → Owner dashboard (income, per-machine P&L, dues, operator pay, subsidy) + full operations tabs
- **Manager** — `manager@dharti.in` / `manager123` → Manager desk (incoming requests, bigha/acres box, live fleet & manpower, rain/delay shift, small tools) + **creates/resets operator logins** and sees each operator's login history, work done, leaves, earnings, salary paid/due and activity log + operations tabs
- **Operator** — `operator@dharti.in` / `operator123` (demo; real operator logins are created by the manager) → **login only, no self-signup**, my assigned jobs, start job, complete job (hour-meter, stuck hours, acres, photo, diesel, farmer confirm), diesel fill, my completed jobs
- **Farmer** — `farmer@dharti.in` / `farmer123` → book a machine, my bookings & queue status, saved fields (bigha converter), my bills & payment history

All demo logins are also one-click buttons on the Login page. **Operator signup is disabled** (`POST /api/auth/register` with role `operator` returns 403): managers create the operator record with a login ID + password via `POST /api/operators` (or set/reset an existing operator's login via `POST /api/operators/{id}/account`), log salary via `POST /api/operators/{id}/salary`, and every operator login/job completion/leave change is recorded in `operator_logs` (`GET /api/operator-logs`). Farmer signups link to an existing farmer by name or create a new khata record.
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
