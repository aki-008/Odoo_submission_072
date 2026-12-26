"""Dharti Agri Rentals — MVP API (FastAPI + SQLite).
Maps the problem-statement scenes to working endpoints:
 booking inbox (incl. missed-call requests) -> fair queue -> conflict-free
 scheduling (with travel buffer) -> operator job record (hour-meter, area,
 photo, farmer confirm, diesel) -> auto-bill (no GST) -> khata/payments ->
 tool checkout/return (deposit, damage, late) -> service-by-hours, breakdowns,
 spares, straw-reaper follow-up -> owner dashboard (per-machine P&L, dues by
 village, operator pay, 40% harvester subsidy).
"""
import base64, csv, hashlib, hmac, json as _json, os, secrets, time
from io import BytesIO
from datetime import datetime, timedelta, date
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from pydantic import BaseModel, Field
import pandas as pd
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, DateTime, ForeignKey, func
from sqlalchemy.orm import declarative_base, sessionmaker, relationship

DB_URL = os.environ.get("DATABASE_URL") or (
    "sqlite:////tmp/dharti.db" if os.environ.get("VERCEL") else "sqlite:///dharti.db"
)
engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {})
Base = declarative_base()
Session = sessionmaker(bind=engine)

SERVICES = {
    "tractor_rotavator": {"label": "Tractor + Rotavator", "rate": 1000, "unit": "hour"},
    "seed_drill": {"label": "Seed Drill", "rate": 900, "unit": "acre"},
    "harvester": {"label": "Combine Harvester", "rate": 2000, "unit": "acre"},
    "straw_reaper": {"label": "Straw Reaper", "rate": 800, "unit": "acre"},
    "small_tools": {"label": "Small Tools", "rate": 300, "unit": "day"},
}
TRAVEL_BUFFER_MIN = 60  # drive time blocked before/after every job

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True); name = Column(String); email = Column(String, unique=True)
    password_hash = Column(String); role = Column(String, default="staff")  # owner|manager|operator|farmer|staff
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True)  # links operator logins to their fleet profile
    farmer_id = Column(Integer, ForeignKey("farmers.id"), nullable=True)      # links farmer logins to their khata profile
    created_at = Column(DateTime, default=datetime.utcnow)

class Farmer(Base):
    __tablename__ = "farmers"
    id = Column(Integer, primary_key=True); name = Column(String); phone = Column(String)
    village = Column(String); group_name = Column(String, default=""); group_discount_pct = Column(Float, default=0)
    fields = relationship("Field", back_populates="farmer")
class Field(Base):
    __tablename__ = "fields"
    id = Column(Integer, primary_key=True); farmer_id = Column(Integer, ForeignKey("farmers.id"))
    farmer = relationship("Farmer", back_populates="fields")
    name = Column(String); village = Column(String); acres = Column(Float)
class Machine(Base):
    __tablename__ = "machines"
    id = Column(Integer, primary_key=True); name = Column(String); mtype = Column(String)
    registration = Column(String, default=""); hour_meter = Column(Float, default=0)
    last_service_hours = Column(Float, default=0); service_interval = Column(Float, default=250)
    status = Column(String, default="available")  # available|busy|breakdown|maintenance
    diesel_litres_total = Column(Float, default=0)
class Operator(Base):
    __tablename__ = "operators"
    id = Column(Integer, primary_key=True); name = Column(String); phone = Column(String)
    status = Column(String, default="available")  # available|on_job|on_leave
    hourly_wage = Column(Float, default=150)
    login_email = Column(String, default="")     # manager-visible credential, kept even after deletion
    login_password = Column(String, default="")  # manager-visible password for future use (MVP; reset stores new one)
    is_deleted = Column(Boolean, default=False)  # soft-delete: archived with all details for future use
    deleted_at = Column(DateTime, nullable=True)
class Booking(Base):
    __tablename__ = "bookings"
    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id")); field_id = Column(Integer, ForeignKey("fields.id"), nullable=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), nullable=True); operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True)
    service = Column(String); crop = Column(String, default="soybean"); source = Column(String, default="call")
    requested_date = Column(String); scheduled_start = Column(DateTime, nullable=True); scheduled_end = Column(DateTime, nullable=True)
    est_qty = Column(Float, default=0); status = Column(String, default="pending")
    notes = Column(String, default=""); created_at = Column(DateTime, default=datetime.utcnow)
class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True); booking_id = Column(Integer, ForeignKey("bookings.id"))
    start_meter = Column(Float); end_meter = Column(Float); stuck_hours = Column(Float, default=0)
    hours = Column(Float); area_acres = Column(Float, default=0); photo_name = Column(String, default="")
    photo_data = Column(String, default="")  # downscaled JPEG data-URL uploaded by the operator (MVP)
    diesel_litres = Column(Float, default=0); farmer_confirmed = Column(Boolean, default=False); amount = Column(Float, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
class JobSession(Base):
    """Live field session behind the operator's Start/Stop-meter buttons.
    One active session per booking/operator: running <-> stuck (excluded timer) -> stopped -> completed (creates the Job + bill)."""
    __tablename__ = "job_sessions"
    id = Column(Integer, primary_key=True); booking_id = Column(Integer, ForeignKey("bookings.id"))
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True); machine_id = Column(Integer, ForeignKey("machines.id"), nullable=True)
    status = Column(String, default="running")  # running|stuck|stopped|completed
    start_meter = Column(Float); end_meter = Column(Float, nullable=True)
    started_at = Column(DateTime, default=datetime.utcnow); stopped_at = Column(DateTime, nullable=True); completed_at = Column(DateTime, nullable=True)
    stuck_started_at = Column(DateTime, nullable=True); stuck_seconds = Column(Float, default=0)  # accumulated closed stuck intervals
class DieselLog(Base):
    __tablename__ = "diesel_logs"
    id = Column(Integer, primary_key=True); machine_id = Column(Integer, ForeignKey("machines.id"))
    booking_id = Column(Integer, ForeignKey("bookings.id"), nullable=True)
    litres = Column(Float); cost = Column(Float); at = Column(DateTime, default=datetime.utcnow)
class Tool(Base):
    __tablename__ = "tools"
    id = Column(Integer, primary_key=True); name = Column(String); serial = Column(String)
    kind = Column(String); status = Column(String, default="available"); condition = Column(String, default="good")
class ToolIssue(Base):
    __tablename__ = "tool_issues"
    id = Column(Integer, primary_key=True); tool_id = Column(Integer, ForeignKey("tools.id")); farmer_id = Column(Integer, ForeignKey("farmers.id"))
    out_condition = Column(String, default="good"); out_at = Column(DateTime, default=datetime.utcnow)
    expected_return = Column(String); returned_at = Column(DateTime, nullable=True); in_condition = Column(String, default="")
    deposit = Column(Float, default=1000); damage_charge = Column(Float, default=0); late_days = Column(Integer, default=0); late_charge = Column(Float, default=0)
    rent_days = Column(Integer, default=1)
class OperatorLog(Base):
    __tablename__ = "operator_logs"
    id = Column(Integer, primary_key=True); operator_id = Column(Integer, ForeignKey("operators.id"))
    kind = Column(String, default="note")  # login|work|leave|salary|account|created
    detail = Column(String, default=""); amount = Column(Float, default=0)
    at = Column(DateTime, default=datetime.utcnow)
class Spare(Base):
    __tablename__ = "spares"
    id = Column(Integer, primary_key=True); name = Column(String); qty = Column(Integer, default=0); min_qty = Column(Integer, default=1)
class Breakdown(Base):
    __tablename__ = "breakdowns"
    id = Column(Integer, primary_key=True); machine_id = Column(Integer, ForeignKey("machines.id"))
    description = Column(String); status = Column(String, default="reported"); mechanic_notified = Column(Boolean, default=False)
    farmers_notified = Column(Integer, default=0); at = Column(DateTime, default=datetime.utcnow)
class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True); farmer_id = Column(Integer, ForeignKey("farmers.id"))
    booking_id = Column(Integer, ForeignKey("bookings.id"), nullable=True); tool_issue_id = Column(Integer, nullable=True)
    lines = Column(String, default="")  # human-readable bill lines
    amount = Column(Float); paid = Column(Float, default=0); gst_pct = Column(Float, default=0)  # machine hire: no GST
    due_date = Column(String); reminders = Column(Integer, default=0); created_at = Column(DateTime, default=datetime.utcnow)
class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True); invoice_id = Column(Integer, ForeignKey("invoices.id"))
    amount = Column(Float); method = Column(String)  # cash|upi|mandi  (mandi = pay after crop sale)
    at = Column(DateTime, default=datetime.utcnow)
class Subsidy(Base):
    __tablename__ = "subsidy"
    id = Column(Integer, primary_key=True); asset = Column(String); asset_cost = Column(Float)
    claim_pct = Column(Float, default=40); status = Column(String, default="filed")

Base.metadata.create_all(engine)

def ensure_user_link_columns():
    """Lightweight migration for DBs created before role-linked logins existed."""
    if not DB_URL.startswith("sqlite"):
        return
    with engine.begin() as conn:
        cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)")}
        if "operator_id" not in cols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN operator_id INTEGER")
        if "farmer_id" not in cols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN farmer_id INTEGER")
        op_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(operators)")}
        if "login_email" not in op_cols:
            conn.exec_driver_sql("ALTER TABLE operators ADD COLUMN login_email VARCHAR DEFAULT ''")
        if "login_password" not in op_cols:
            conn.exec_driver_sql("ALTER TABLE operators ADD COLUMN login_password VARCHAR DEFAULT ''")
        if "is_deleted" not in op_cols:
            conn.exec_driver_sql("ALTER TABLE operators ADD COLUMN is_deleted BOOLEAN DEFAULT 0")
        if "deleted_at" not in op_cols:
            conn.exec_driver_sql("ALTER TABLE operators ADD COLUMN deleted_at DATETIME")
        job_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(jobs)")}
        if "photo_data" not in job_cols:
            conn.exec_driver_sql("ALTER TABLE jobs ADD COLUMN photo_data VARCHAR DEFAULT ''")
ensure_user_link_columns()

app = FastAPI(title="Dharti Agri Rentals API")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

def d(obj, **extra):
    out = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    out.update(extra)
    return out
def bill_amount(service, qty, discount_pct):
    return round(qty * SERVICES[service]["rate"] * (1 - discount_pct / 100), 2)
def hindi_booking(farmer, service, when, acres):
    return (f"नमस्ते {farmer.name} जी, आपकी बुकिंग पक्की है: {SERVICES[service]['label']}, "
            f"{when}, {acres} एकड़ खेत ({farmer.village})। धन्यवाद — धरती एग्री रेंटल्स।")
def hindi_reminder(farmer, amount, inv_id):
    return (f"नमस्ते {farmer.name} जी, बिल #{inv_id} का ₹{amount:,.0f} बकाया है। "
            f"फसल बिकने पर भुगतान करें। धन्यवाद — धरती एग्री रेंटल्स।")
def hindi_reschedule(farmer, service, when, reason):
    return (f"नमस्ते {farmer.name} जी, आपकी बुकिंग का समय बदला गया है: {SERVICES[service]['label']}, "
            f"नई तारीख़ {when}। कारण: {reason}। धन्यवाद — धरती एग्री रेंटल्स।")

# ---------------- auth (stdlib pbkdf2 + HMAC token, no extra deps) ----------------
AUTH_SECRET = os.environ.get("AUTH_SECRET")
if not AUTH_SECRET:
    raise RuntimeError("AUTH_SECRET environment variable must be set before starting the API.")
def hash_pw(pw: str) -> str:
    salt = secrets.token_hex(16)
    return f"{salt}${hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), 120_000).hex()}"
def verify_pw(pw: str, stored: str) -> bool:
    try:
        salt, h = stored.split("$", 1)
        return hmac.compare_digest(hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), 120_000).hex(), h)
    except Exception: return False
def make_token(u) -> str:
    payload = base64.urlsafe_b64encode(_json.dumps({"sub": u.id, "email": u.email, "role": u.role, "exp": int(time.time()) + 7 * 86400}).encode()).decode()
    sig = hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"
def user_from_token(db, token: str):
    try:
        payload, sig = token.rsplit(".", 1)
        if not hmac.compare_digest(hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest(), sig): return None
        data = _json.loads(base64.urlsafe_b64decode(payload.encode()))
        if data["exp"] < time.time(): return None
        return db.get(User, data["sub"])
    except Exception: return None
def public_user(u): return {"id": u.id, "name": u.name, "email": u.email, "role": u.role,
                             "operator_id": u.operator_id, "farmer_id": u.farmer_id}

# ---------------- admin credentials (static login ID + password) ----------------
ADMIN_CRED_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "admin_credentials.txt")
ADMIN_EMAIL = "admin-f0748b9d@dharti.in"
ADMIN_PASSWORD = "3zLLJiK5zfssrJ"
LEGACY_DEMO_EMAILS = ("owner@dharti.in", "manager@dharti.in", "operator@dharti.in", "farmer@dharti.in")
def _read_admin_creds():
    return {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
def _write_admin_creds(email: str = ADMIN_EMAIL, password: str = ADMIN_PASSWORD):
    try:
        with open(ADMIN_CRED_FILE, "w", encoding="utf-8") as f:
            f.write(f"email={email}\npassword={password}\n")
        saved_msg = f"  Saved to: {ADMIN_CRED_FILE}"
    except OSError:
        saved_msg = "  (Read-only filesystem — skipped saving credentials file)"
    print("\n" + "=" * 68)
    print("DHARTI ADMIN LOGIN CREDENTIALS (keep these safe)")
    print(f"  Login ID: {email}")
    print(f"  Password: {password}")
    print(saved_msg)
    print("=" * 68 + "\n")
def _bearer_user(request: Request, db):
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(401, "Not logged in")
    u = user_from_token(db, auth[7:])
    if not u:
        raise HTTPException(401, "Session expired — please log in again")
    return u
def require_user(request: Request):
    db = Session()
    try:
        return _bearer_user(request, db)
    finally:
        db.close()
def require_staff(request: Request):
    db = Session()
    try:
        u = _bearer_user(request, db)
        if u.role not in ("owner", "manager", "staff"):
            raise HTTPException(403, "Manager or owner access only")
        return u
    finally:
        db.close()
def require_owner(request: Request):
    db = Session()
    try:
        u = _bearer_user(request, db)
        if u.role != "owner":
            raise HTTPException(403, "Admin (owner) access only")
        return u
    finally:
        db.close()

# ---------------- seed ----------------
def seed(db):
    if db.query(Farmer).count(): return
    ops = [Operator(name=n, phone=f"98{i:08d}", hourly_wage=150) for i, n in enumerate(
        ["Suresh Yadav","Mohan Lal","Rafiq Khan","Bablu Singh","Kamlesh Patel","Arjun Verma","Devendra Rao","Imran Sheikh","Gopal Sharma","Vinod Kumar"], 1)]
    ops[8].status = "on_leave"; ops[9].status = "on_leave"  # two operators home sowing their own fields
    db.add_all(ops)
    machines = []
    for i in range(1, 9): machines.append(Machine(name=f"Tractor T{i}", mtype="tractor", registration=f"MP09-T{i}", hour_meter=400 + i * 137, last_service_hours=i * 40))
    for i in range(1, 6): machines.append(Machine(name=f"Seed Drill SD{i}", mtype="seed_drill", hour_meter=200 + i * 61, last_service_hours=i * 30))
    h1 = Machine(name="Combine Harvester CH1 (new, subsidised)", mtype="harvester", hour_meter=80, last_service_hours=0)
    h2 = Machine(name="Combine Harvester CH2", mtype="harvester", hour_meter=1930, last_service_hours=1650)
    h2.status = "breakdown"  # snapped belt, service 80h overdue (1930-1650=280 > 250 interval)
    machines += [h1, h2, Machine(name="Straw Reaper SR1", mtype="straw_reaper"), Machine(name="Straw Reaper SR2", mtype="straw_reaper")]
    db.add_all(machines); db.flush()
    farmers = [
        Farmer(name="Ramesh Patel", phone="9826000001", village="Borda", group_name="Sarpanch group", group_discount_pct=10),
        Farmer(name="Sunita Bai", phone="9826000002", village="Khandwa Road"),
        Farmer(name="Lakhan Singh", phone="9826000003", village="Hatod"),
        Farmer(name="Farhan Sheikh", phone="9826000004", village="Borda"),
        Farmer(name="Kishore Malviya", phone="9826000005", village="Sanwer"),
    ]
    db.add_all(farmers); db.flush()
    fields = [Field(farmer_id=f.id, name=f"{f.name.split()[0]}-1", village=f.village, acres=a)
              for f, a in zip(farmers, [3.2, 2.0, 4.5, 1.8, 5.0])]
    db.add_all(fields); db.flush()
    tools = [Tool(name="Battery Sprayer", serial=f"SP-{i:02d}", kind="sprayer") for i in range(1, 13)] + \
            [Tool(name="Water Pump", serial=f"WP-{i:02d}", kind="pump") for i in range(1, 7)]
    db.add_all(tools)
    db.add_all([Spare(name="Harvester belt", qty=0, min_qty=2), Spare(name="Tractor tyre tube", qty=4, min_qty=2),
                Spare(name="Seed drill tine", qty=18, min_qty=10), Spare(name="Engine oil filter", qty=1, min_qty=4)])
    db.add(Breakdown(machine_id=h2.id, description="Snapped belt mid-field; 3 farmers waiting; service 80 engine-hours overdue.", mechanic_notified=True, farmers_notified=3))
    db.add(Subsidy(asset="Combine Harvester CH1", asset_cost=2400000, claim_pct=40, status="filed — 40% = ₹9,60,000 claim"))
    # sample bookings: a missed call, a WhatsApp request, fair queue after rain
    db.add_all([
        Booking(farmer_id=farmers[0].id, field_id=fields[0].id, service="tractor_rotavator", crop="soybean", source="missed_call",
                requested_date="2026-06-05", est_qty=3.2, notes="12 bigha reported — saved as 3.2 acres"),
        Booking(farmer_id=farmers[1].id, field_id=fields[1].id, service="seed_drill", crop="soybean", source="whatsapp",
                requested_date="2026-06-06", est_qty=2.0),
        Booking(farmer_id=farmers[2].id, field_id=fields[2].id, service="harvester", crop="wheat", source="call",
                requested_date="2026-03-10", est_qty=4.5, machine_id=h2.id, status="pending", notes="Waiting behind broken CH2"),
    ])
    db.commit()

_initialized = False

def _ensure_initialized():
    global _initialized
    if _initialized:
        return
    _startup()
    _initialized = True

@app.on_event("startup")
def _startup():
    global _initialized
    db = Session()
    try:
        seed(db)
        # Remove the old hard-coded demo logins: only farmers self-signup;
        # admin creates manager/operator credentials.
        for u in db.query(User).filter(User.email.in_(LEGACY_DEMO_EMAILS)).all():
            if u.role != "owner":
                db.delete(u)
        for op in db.query(Operator).filter(Operator.login_email == "operator@dharti.in").all():
            op.login_email = ""; op.login_password = ""
        db.flush()
        owner = db.query(User).filter(User.role == "owner").order_by(User.id.asc()).first()
        needs_new = (
            owner is None
            or owner.email.lower() != ADMIN_EMAIL.lower()
            or not verify_pw(ADMIN_PASSWORD, owner.password_hash)
        )
        if needs_new:
            email, password = ADMIN_EMAIL, ADMIN_PASSWORD
            if owner is None:
                owner = User(name="Dharti Admin", role="owner")
                db.add(owner)
            else:
                owner.name = owner.name or "Dharti Admin"
            owner.email, owner.password_hash = email, hash_pw(password)
            db.commit()
        _write_admin_creds(ADMIN_EMAIL, ADMIN_PASSWORD)
        db.commit()
        _initialized = True
    finally: db.close()

class RegisterIn(BaseModel):
    name: str; email: str; password: str; role: str = "farmer"
class LoginIn(BaseModel):
    email: str; password: str

@app.post("/api/auth/register")
def register(body: RegisterIn):
    _ensure_initialized()
    if body.role != "farmer":
        raise HTTPException(403, "Only farmers can sign up. Admin, manager and operator accounts are created by the Dharti admin.")
    if "@" not in body.email or len(body.password) < 6: raise HTTPException(400, "Valid email and password of at least 6 characters required")
    if not body.name.strip(): raise HTTPException(400, "Full name is required")
    email = body.email.strip().lower()
    db = Session()
    if db.query(User).filter(User.email == email).first(): db.close(); raise HTTPException(409, "Account already exists — please log in")
    u = User(name=body.name.strip(), email=email, password_hash=hash_pw(body.password), role="farmer")
    f = Farmer(name=body.name.strip())
    db.add(f); db.flush()
    u.farmer_id = f.id
    db.add(u); db.commit(); db.refresh(u); out = {"token": make_token(u), "user": public_user(u)}; db.close(); return out

@app.post("/api/auth/login")
def login(body: LoginIn):
    _ensure_initialized()
    db = Session(); u = db.query(User).filter(User.email == body.email.strip().lower()).first()
    if not u or not verify_pw(body.password, u.password_hash): db.close(); raise HTTPException(401, "Invalid email or password")
    if u.role == "operator" and u.operator_id:  # manager sees every operator login time
        db.add(OperatorLog(operator_id=u.operator_id, kind="login", detail=f"Logged in as {u.email}"))
        db.commit()
    out = {"token": make_token(u), "user": public_user(u)}; db.close(); return out

@app.get("/api/auth/me")
def me(request: Request):
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "): raise HTTPException(401, "Not logged in")
    db = Session(); u = user_from_token(db, auth[7:])
    if not u: db.close(); raise HTTPException(401, "Session expired — please log in again")
    out = public_user(u); db.close(); return out

# ---------------- schemas ----------------
class FarmerIn(BaseModel):
    name: str; phone: str = ""; village: str = ""; group_name: str = ""; group_discount_pct: float = 0
class FieldIn(BaseModel):
    farmer_id: int; name: str = "Main field"; village: str = ""; acres: float
class BookingIn(BaseModel):
    farmer_id: int; field_id: int | None = None; service: str; crop: str = "soybean"; source: str = "call"
    requested_date: str; est_qty: float = 0; notes: str = ""
class AssignIn(BaseModel):
    machine_id: int; operator_id: int; scheduled_start: datetime; scheduled_end: datetime
class StatusIn(BaseModel):
    status: str
class JobIn(BaseModel):
    booking_id: int; start_meter: float; end_meter: float; stuck_hours: float = 0
    area_acres: float = 0; photo_name: str = ""; photo_data: str = ""; diesel_litres: float = 0; farmer_confirmed: bool = False
class SessionStartIn(BaseModel):
    booking_id: int; start_meter: float
class StuckIn(BaseModel):
    action: str  # start = machine stuck (stop the billable clock) | stop = resumed work
class StopIn(BaseModel):
    end_meter: float
class SessionCompleteIn(BaseModel):
    area_acres: float = 0; photo_name: str = ""; photo_data: str = ""
    diesel_litres: float = 0; farmer_confirmed: bool = False; farmer_confirm_name: str = ""
class DieselIn(BaseModel):
    machine_id: int; booking_id: int | None = None; litres: float; cost: float = 0
class ToolIn(BaseModel):
    name: str; serial: str = ""; kind: str = "sprayer"
class IssueIn(BaseModel):
    tool_id: int; farmer_id: int; expected_return: str; out_condition: str = "good"; rent_days: int = 1
class ReturnIn(BaseModel):
    in_condition: str = "good"; damage_charge: float = 0
class PaymentIn(BaseModel):
    invoice_id: int; amount: float; method: str = "cash"
class BreakdownIn(BaseModel):
    machine_id: int; description: str
class SpareIn(BaseModel):
    name: str; qty: int = 0; min_qty: int = 1
class ServiceIn(BaseModel):
    machine_id: int  # record a service now (resets last_service_hours to current meter)
class RescheduleIn(BaseModel):
    days: int = 1  # shift the whole slot by N days (rain / other delay)
    new_start: datetime | None = None  # or move to an explicit new start (duration preserved)
    reason: str = "Rain delay"
class OperatorIn(BaseModel):
    name: str; phone: str = ""; hourly_wage: float = 150
    email: str; password: str  # admin-created login ID + password handed to the operator
class OperatorAccountIn(BaseModel):
    email: str; password: str
class ManagerIn(BaseModel):
    name: str; email: str; password: str  # admin-created manager login
class ManagerAccountIn(BaseModel):
    name: str = ""; email: str; password: str
class SalaryIn(BaseModel):
    amount: float; note: str = ""

def validate_operator_login(email: str, password: str):
    if "@" not in email.strip() or len(password) < 6:
        raise HTTPException(400, "Valid login ID (email) and a password of at least 6 characters are required")

BIGHA_TO_ACRE = 0.27  # Madhya Pradesh bigha ≈ 0.27 acre — district-varying, shown/editable in UI

# ---------------- endpoints ----------------
@app.get("/api/health")
def health(): return {"ok": True, "services": SERVICES, "bigha_to_acre": BIGHA_TO_ACRE}

@app.get("/api/farmers")
def farmers(u: User = Depends(require_user)):
    db = Session()
    try:
        q = db.query(Farmer)
        if u.role == "farmer":
            q = q.filter(Farmer.id == u.farmer_id) if u.farmer_id else q.filter(Farmer.id == -1)
        return [d(f, fields=[d(x) for x in f.fields]) for f in q.all()]
    finally:
        db.close()
@app.post("/api/farmers")
def create_farmer(body: FarmerIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        f = Farmer(**body.model_dump()); db.add(f); db.commit(); db.refresh(f); return d(f)
    finally:
        db.close()
@app.get("/api/fields")
def fields(u: User = Depends(require_user)):
    db = Session()
    try:
        q = db.query(Field)
        if u.role == "farmer":
            q = q.filter(Field.farmer_id == u.farmer_id) if u.farmer_id else q.filter(Field.id == -1)
        return [d(x) for x in q.all()]
    finally:
        db.close()
@app.post("/api/fields")
def create_field(body: FieldIn, u: User = Depends(require_user)):
    if u.role == "farmer" and body.farmer_id != u.farmer_id:
        raise HTTPException(403, "You can only add fields to your own profile")
    if u.role not in ("owner", "manager", "staff", "farmer"):
        raise HTTPException(403, "Not allowed to add fields")
    db = Session()
    try:
        f = Field(**body.model_dump()); db.add(f); db.commit(); db.refresh(f); return d(f)
    finally:
        db.close()
@app.get("/api/machines")
def machines(u: User = Depends(require_user)):
    db = Session()
    try:
        rows = db.query(Machine).all()
        return [d(m, hours_since_service=round(m.hour_meter - m.last_service_hours, 1),
                  service_due=m.hour_meter - m.last_service_hours >= m.service_interval) for m in rows]
    finally:
        db.close()
def operator_summary(db, o):
    """Operator profile + login/work/leave/salary summary for the manager desk."""
    user = db.query(User).filter(User.operator_id == o.id).order_by(User.id.asc()).first()
    logs = db.query(OperatorLog).filter(OperatorLog.operator_id == o.id).all()
    logins = [l for l in logs if l.kind == "login"]
    last_login = max((l.at for l in logins if l.at), default=None)
    jobs = db.query(Job).join(Booking, Job.booking_id == Booking.id).filter(Booking.operator_id == o.id).all()
    hours = sum((j.hours or 0) for j in jobs)
    earned = round(hours * (o.hourly_wage or 0), 2)
    paid = round(sum((l.amount or 0) for l in logs if l.kind == "salary"), 2)
    return d(o,
             login_email=user.email if user else "", has_login=bool(user),
             last_login=last_login, login_count=len(logins),
             jobs_done=len(jobs), hours_worked=round(hours, 2),
             earned=earned, salary_paid=paid, salary_due=round(max(0, earned - paid), 2),
             leave_count=sum(1 for l in logs if l.kind == "leave"))

@app.get("/api/operators")
def operators(u: User = Depends(require_user)):
    db = Session()
    try:
        rows = db.query(Operator).order_by(Operator.id.asc()).all()
        if u.role in ("owner", "manager", "staff"):
            return [operator_summary(db, x) for x in rows]
        if u.role == "operator":
            return [operator_summary(db, x) if x.id == u.operator_id else {"id": x.id, "name": x.name, "status": x.status} for x in rows]
        return [{"id": x.id, "name": x.name, "status": x.status} for x in rows]
    finally:
        db.close()

@app.post("/api/operators")
def create_operator(body: OperatorIn, owner: User = Depends(require_owner)):
    """Admin creates an operator record AND the login ID/password the operator uses."""
    name = body.name.strip(); email = body.email.strip().lower()
    if not name: raise HTTPException(400, "Operator name is required")
    validate_operator_login(email, body.password)
    db = Session()
    if db.query(User).filter(User.email == email).first():
        db.close(); raise HTTPException(409, "That login ID is already in use — pick another email")
    op = Operator(name=name, phone=body.phone.strip(), hourly_wage=body.hourly_wage, status="available")
    db.add(op); db.flush()
    db.add(User(name=name, email=email, password_hash=hash_pw(body.password), role="operator", operator_id=op.id))
    db.add(OperatorLog(operator_id=op.id, kind="created", detail=f"Operator login created for {email}"))
    db.commit(); db.refresh(op)
    out = operator_summary(db, op); out["login_email"] = email
    out["message"] = f"{name} added — login ID {email}. Share the password you set with the operator."
    db.close(); return out

@app.post("/api/operators/{oid}/account")
def set_operator_account(oid: int, body: OperatorAccountIn, owner: User = Depends(require_owner)):
    """Admin creates or resets an operator's login ID/password."""
    email = body.email.strip().lower(); validate_operator_login(email, body.password)
    db = Session(); op = db.get(Operator, oid)
    if not op: db.close(); raise HTTPException(404, "operator not found")
    u = db.query(User).filter(User.operator_id == op.id).order_by(User.id.asc()).first()
    clash = db.query(User).filter(User.email == email).first()
    if clash and (not u or clash.id != u.id):
        db.close(); raise HTTPException(409, "That login ID is already in use — pick another email")
    if u:
        u.name, u.email, u.password_hash, u.role = op.name, email, hash_pw(body.password), "operator"
        detail = f"Login updated for {email} (password reset)"
    else:
        db.add(User(name=op.name, email=email, password_hash=hash_pw(body.password), role="operator", operator_id=op.id))
        detail = f"Operator login created for {email}"
    db.add(OperatorLog(operator_id=op.id, kind="account", detail=detail))
    db.commit(); out = operator_summary(db, op)
    out["message"] = f"Login saved for {op.name} — ID {email}. Share the password with them."
    db.close(); return out

@app.get("/api/admin/accounts")
def admin_accounts(owner: User = Depends(require_owner)):
    """Admin panel: the admin login plus every manager and operator account."""
    db = Session()
    managers = [public_user(u) for u in db.query(User).filter(User.role == "manager").order_by(User.id.asc()).all()]
    ops = [operator_summary(db, o) for o in db.query(Operator).order_by(Operator.id.asc()).all()]
    out = {"admin": public_user(owner), "managers": managers, "operators": ops}
    db.close(); return out

@app.post("/api/admin/managers")
def create_manager(body: ManagerIn, owner: User = Depends(require_owner)):
    """Admin creates a manager login ID + password."""
    name = body.name.strip(); email = body.email.strip().lower()
    if not name: raise HTTPException(400, "Manager name is required")
    validate_operator_login(email, body.password)
    db = Session()
    if db.query(User).filter(User.email == email).first():
        db.close(); raise HTTPException(409, "That login ID is already in use — pick another email")
    u = User(name=name, email=email, password_hash=hash_pw(body.password), role="manager")
    db.add(u); db.commit(); db.refresh(u)
    out = {"manager": public_user(u), "message": f"Manager login created for {name} — ID {email}. Share the password with them."}
    db.close(); return out

@app.post("/api/admin/managers/{uid}/account")
def set_manager_account(uid: int, body: ManagerAccountIn, owner: User = Depends(require_owner)):
    """Admin updates/resets a manager's login ID + password."""
    email = body.email.strip().lower(); validate_operator_login(email, body.password)
    db = Session(); u = db.get(User, uid)
    if not u or u.role != "manager":
        db.close(); raise HTTPException(404, "manager not found")
    clash = db.query(User).filter(User.email == email).first()
    if clash and clash.id != u.id:
        db.close(); raise HTTPException(409, "That login ID is already in use — pick another email")
    if body.name.strip(): u.name = body.name.strip()
    u.email, u.password_hash = email, hash_pw(body.password)
    db.commit(); db.refresh(u)
    out = {"manager": public_user(u), "message": f"Manager login updated for {u.name} — ID {email}."}
    db.close(); return out

@app.post("/api/operators/{oid}/salary")
def pay_operator_salary(oid: int, body: SalaryIn, u: User = Depends(require_staff)):
    """Manager logs a salary payment; earned = worked hours x hourly wage."""
    if body.amount <= 0: raise HTTPException(400, "Salary amount must be greater than zero")
    db = Session()
    try:
        op = db.get(Operator, oid)
        if not op: raise HTTPException(404, "operator not found")
        note = body.note.strip() or f"Salary paid ₹{body.amount:,.0f}"
        db.add(OperatorLog(operator_id=op.id, kind="salary", detail=note, amount=round(body.amount, 2)))
        db.commit(); out = operator_summary(db, op)
        out["message"] = f"Salary payment of ₹{body.amount:,.0f} logged for {op.name}"
        return out
    finally:
        db.close()

@app.get("/api/operator-logs")
def operator_logs(operator_id: int | None = None, limit: int = 150, u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        q = db.query(OperatorLog).order_by(OperatorLog.id.desc())
        if u.role == "operator":
            q = q.filter(OperatorLog.operator_id == u.operator_id) if u.operator_id else q.filter(OperatorLog.id == -1)
        elif operator_id:
            q = q.filter(OperatorLog.operator_id == operator_id)
        rows = q.limit(max(1, min(limit, 500))).all(); out = []
        for l in rows:
            op = db.get(Operator, l.operator_id)
            out.append(d(l, operator_name=op.name if op else ""))
        return out
    finally:
        db.close()

@app.get("/api/bookings")
def bookings(status: str | None = None, u: User = Depends(require_user)):
    db = Session()
    try:
        q = db.query(Booking).order_by(Booking.created_at.asc(), Booking.id.asc())  # fair FIFO queue
        if status: q = q.filter(Booking.status == status)
        if u.role == "farmer":
            q = q.filter(Booking.farmer_id == u.farmer_id) if u.farmer_id else q.filter(Booking.id == -1)
        elif u.role == "operator":
            q = q.filter(Booking.operator_id == u.operator_id) if u.operator_id else q.filter(Booking.id == -1)
        rows = q.all(); out = []
        for i, b in enumerate(rows):
            f = db.get(Farmer, b.farmer_id); fld = db.get(Field, b.field_id) if b.field_id else None
            out.append(d(b, farmer_name=f.name if f else "", village=f.village if f else "",
                         farmer_phone=f.phone if f else "",
                         field_acres=fld.acres if fld else b.est_qty, queue_position=i + 1,
                         hindi_sms=hindi_booking(f, b.service, b.requested_date, fld.acres if fld else b.est_qty) if f else ""))
        return out
    finally:
        db.close()

@app.post("/api/bookings")
def create_booking(body: BookingIn, u: User = Depends(require_user)):
    if body.service not in SERVICES: raise HTTPException(400, "unknown service")
    if u.role == "farmer" and body.farmer_id != u.farmer_id:
        raise HTTPException(403, "You can only create bookings for your own profile")
    if u.role not in ("owner", "manager", "staff", "farmer"):
        raise HTTPException(403, "Not allowed to create bookings")
    db = Session()
    try:
        f = db.get(Farmer, body.farmer_id)
        if not f: raise HTTPException(404, "farmer not found")
        b = Booking(**body.model_dump())
        if not b.est_qty and b.field_id:
            fld = db.get(Field, b.field_id)
            if fld: b.est_qty = fld.acres
        db.add(b); db.commit(); db.refresh(b)
        return d(b, hindi_sms=hindi_booking(f, b.service, b.requested_date, b.est_qty))
    finally:
        db.close()

@app.post("/api/bookings/{bid}/assign")
def assign(bid: int, body: AssignIn, u: User = Depends(require_staff)):
    """One machine/operator never promised twice: overlap check incl. travel buffer -> 409."""
    db = Session(); b = db.get(Booking, bid)
    if not b: db.close(); raise HTTPException(404, "booking not found")
    m = db.get(Machine, body.machine_id); o = db.get(Operator, body.operator_id)
    if not m: db.close(); raise HTTPException(404, "machine not found")
    if not o: db.close(); raise HTTPException(404, "operator not found")
    if m.status == "breakdown": db.close(); raise HTTPException(409, f"{m.name} is BROKEN DOWN — cannot assign. Report tells waiting farmers.")
    if o.status == "on_leave": db.close(); raise HTTPException(409, f"{o.name} is on leave.")
    start, end = body.scheduled_start - timedelta(minutes=TRAVEL_BUFFER_MIN), body.scheduled_end + timedelta(minutes=TRAVEL_BUFFER_MIN)
    for other in db.query(Booking).filter(Booking.id != bid, Booking.status.in_(["scheduled", "in_progress", "confirmed"])).all():
        if other.machine_id == body.machine_id or other.operator_id == body.operator_id:
            if other.scheduled_start and start < other.scheduled_end + timedelta(minutes=TRAVEL_BUFFER_MIN) and other.scheduled_start - timedelta(minutes=TRAVEL_BUFFER_MIN) < end:
                who = "machine" if other.machine_id == body.machine_id else "operator"
                db.close(); raise HTTPException(409, f"Conflict: {who} already booked (incl. {TRAVEL_BUFFER_MIN} min travel buffer). Pick another slot/machine/operator — queue stays fair.")
    b.machine_id, b.operator_id = body.machine_id, body.operator_id
    b.scheduled_start, b.scheduled_end, b.status = body.scheduled_start, body.scheduled_end, "scheduled"
    m.status, o.status = "busy", "on_job"; db.commit(); out = d(b); db.close(); return out

def _slot_conflict(db, bid, machine_id, operator_id, start, end):
    """Same travel-buffer overlap check as assign(), for a proposed new slot."""
    s, e = start - timedelta(minutes=TRAVEL_BUFFER_MIN), end + timedelta(minutes=TRAVEL_BUFFER_MIN)
    for other in db.query(Booking).filter(Booking.id != bid, Booking.status.in_(["scheduled", "in_progress", "confirmed"])).all():
        if other.machine_id == machine_id or other.operator_id == operator_id:
            if other.scheduled_start and s < other.scheduled_end + timedelta(minutes=TRAVEL_BUFFER_MIN) and other.scheduled_start - timedelta(minutes=TRAVEL_BUFFER_MIN) < e:
                return "machine" if other.machine_id == machine_id else "operator"
    return None

def _shift_booking(db, b: Booking, days: int, new_start, reason: str):
    """Shift one booking, preserving its duration. Returns an error string or None."""
    if b.scheduled_start and b.scheduled_end:
        duration = b.scheduled_end - b.scheduled_start
        start = new_start or (b.scheduled_start + timedelta(days=days))
        end = start + duration
        who = _slot_conflict(db, b.id, b.machine_id, b.operator_id, start, end)
        if who: return f"booking #{b.id}: {who} already booked at the new slot (incl. travel buffer)"
        b.scheduled_start, b.scheduled_end = start, end
    else:  # still pending: just move the requested date
        try: b.requested_date = (date.fromisoformat(b.requested_date) + timedelta(days=days)).isoformat()
        except (TypeError, ValueError): return f"booking #{b.id}: no valid requested date to shift"
    b.notes = (b.notes + f" | Rescheduled ({reason})").strip(" |") if b.notes else f"Rescheduled ({reason})"
    return None

@app.post("/api/bookings/{bid}/reschedule")
def reschedule(bid: int, body: RescheduleIn, u: User = Depends(require_staff)):
    """Manager's rain/delay button: shift one job by N days (or to a new start), duration preserved."""
    db = Session()
    try:
        b = db.get(Booking, bid)
        if not b: raise HTTPException(404, "booking not found")
        if b.status in ("completed", "cancelled"): raise HTTPException(409, f"booking #{bid} is already {b.status} — cannot reschedule")
        err = _shift_booking(db, b, body.days, body.new_start, body.reason)
        if err: db.rollback(); raise HTTPException(409, f"Conflict: {err}. Pick another day — queue stays fair.")
        f = db.get(Farmer, b.farmer_id)
        when = (b.scheduled_start or b.requested_date)
        out = d(b, hindi_sms=hindi_reschedule(f, b.service, when, body.reason) if f else ""); db.commit(); return out
    finally:
        db.close()

@app.post("/api/bookings/reschedule-today")
def reschedule_today(body: RescheduleIn, u: User = Depends(require_staff)):
    """One tap for a rainy morning: shift every job scheduled today by N days. Conflicting jobs are skipped, not force-moved."""
    db = Session(); today = datetime.utcnow().date()
    rows = [b for b in db.query(Booking).filter(Booking.status.in_(["scheduled", "in_progress", "confirmed"])).all()
            if b.scheduled_start and b.scheduled_start.date() == today]
    shifted, skipped = [], []
    for b in rows:
        err = _shift_booking(db, b, body.days, None, body.reason)
        (skipped if err else shifted).append(f"#{b.id}" if err else {"id": b.id, "farmer": (db.get(Farmer, b.farmer_id).name if db.get(Farmer, b.farmer_id) else ""), "new_start": b.scheduled_start.isoformat()})
    db.commit(); db.close()
    return {"shifted": len(shifted), "skipped": skipped, "days": body.days, "reason": body.reason,
            "message": f"{len(shifted)} job(s) shifted +{body.days} day(s) ({body.reason}); {len(skipped)} skipped due to conflicts."}

@app.post("/api/bookings/{bid}/status")
def set_status(bid: int, body: StatusIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        b = db.get(Booking, bid)
        if not b: raise HTTPException(404, "not found")
        b.status = body.status; db.commit(); return d(b)
    finally:
        db.close()

@app.get("/api/jobs")
def jobs(u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        q = db.query(Job).order_by(Job.id.desc())
        if u.role == "operator":
            q = q.join(Booking, Job.booking_id == Booking.id).filter(Booking.operator_id == u.operator_id) if u.operator_id else q.filter(Job.id == -1)
        return [d(j) for j in q.all()]
    finally:
        db.close()

MAX_PHOTO_DATA_LEN = 2_000_000  # ~1.5 MB binary JPEG as base64 data URL

def _validate_photo_data(photo_data: str):
    if not photo_data:
        return
    if len(photo_data) > MAX_PHOTO_DATA_LEN:
        raise HTTPException(400, "Photo is too large — please upload a smaller image")
    if not photo_data.startswith(("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")):
        raise HTTPException(400, "Invalid photo format — only JPEG, PNG or WebP images are allowed")

def _finalize_job(db, b, *, start_meter, end_meter, stuck_hours, area_acres, photo_name="", photo_data="", diesel_litres=0, farmer_confirmed=False, farmer_confirm_name=""):
    """Meter record -> Job + auto-bill. Shared by the plain job form and live meter sessions."""
    _validate_photo_data(photo_data)
    hours = max(0.0, round(end_meter - start_meter - stuck_hours, 2))  # stuck time (black soil) not billed
    qty = hours if SERVICES[b.service]["unit"] == "hour" else area_acres
    f = db.get(Farmer, b.farmer_id)
    amount = bill_amount(b.service, qty, f.group_discount_pct or 0)
    job = Job(booking_id=b.id, start_meter=start_meter, end_meter=end_meter, stuck_hours=round(stuck_hours, 2),
              hours=hours, area_acres=area_acres, photo_name=photo_name, photo_data=photo_data or "",
              diesel_litres=diesel_litres, farmer_confirmed=farmer_confirmed, amount=amount); db.add(job)
    if b.machine_id:
        m = db.get(Machine, b.machine_id); m.hour_meter = end_meter; m.status = "available"
        if diesel_litres: m.diesel_litres_total += diesel_litres
    if b.operator_id:
        o = db.get(Operator, b.operator_id); o.status = "available"
        detail = f"Job #{b.id} completed — {SERVICES[b.service]['label']}: {hours}h billable, {stuck_hours}h stuck excluded, {area_acres} acres, {diesel_litres}L diesel"
        if farmer_confirmed: detail += f" · farmer confirmed{f' by {farmer_confirm_name}' if farmer_confirm_name else ''} on screen"
        db.add(OperatorLog(operator_id=o.id, kind="work", detail=detail))
    b.status = "completed"; db.flush()
    unit = SERVICES[b.service]["unit"]
    line = f"{SERVICES[b.service]['label']}: {qty} {unit} x ₹{SERVICES[b.service]['rate']} = ₹{amount:,.0f}"
    if f and f.group_discount_pct: line += f" (group −{f.group_discount_pct:g}%)"
    if stuck_hours: line += f" | stuck {stuck_hours}h excluded"
    inv = Invoice(farmer_id=b.farmer_id, booking_id=b.id, lines=line, amount=amount, due_date=(date.today() + timedelta(days=15)).isoformat())
    db.add(inv); db.flush()
    followup = None
    if b.service == "harvester":  # every harvest -> straw reaper (protects Kisan Samman Nidhi / MSP)
        followup = {"suggest": "straw_reaper", "reason": "Harvest done — book Straw Reaper next so farmer does not burn stubble (avoids losing Kisan Samman Nidhi + MSP for a year)."}
    return job, inv, followup

@app.post("/api/jobs")
def complete_job(body: JobIn, u: User = Depends(require_user)):
    """Operator's phone record: meter readings, area, photo, farmer confirm -> bill follows the record."""
    if u.role not in ("owner", "manager", "staff", "operator"):
        raise HTTPException(403, "Not allowed to record jobs")
    if body.end_meter < body.start_meter: raise HTTPException(400, "End meter cannot be less than start meter")
    if body.stuck_hours < 0: raise HTTPException(400, "Stuck hours cannot be negative")
    if body.area_acres < 0: raise HTTPException(400, "Area covered cannot be negative")
    if body.diesel_litres < 0: raise HTTPException(400, "Diesel litres cannot be negative")
    db = Session()
    try:
        b = db.get(Booking, body.booking_id)
        if not b: raise HTTPException(404, "booking not found")
        if u.role == "operator" and b.operator_id != u.operator_id:
            raise HTTPException(403, "You can only complete jobs assigned to you")
        if b.status in ("completed", "cancelled"): raise HTTPException(409, f"booking #{b.id} is already {b.status}")
        job, inv, followup = _finalize_job(db, b, start_meter=body.start_meter, end_meter=body.end_meter, stuck_hours=body.stuck_hours,
                                           area_acres=body.area_acres, photo_name=body.photo_name, photo_data=body.photo_data,
                                           diesel_litres=body.diesel_litres, farmer_confirmed=body.farmer_confirmed)
        db.commit(); db.refresh(job); db.refresh(inv)
        return {**d(job), "invoice_id": inv.id, "followup": followup}
    finally:
        db.close()

# ---------------- live meter sessions (operator Start / Stuck / Stop buttons) ----------------
def _session_out(db, s):
    now = datetime.utcnow()
    stuck = s.stuck_seconds or 0
    if s.status == "stuck" and s.stuck_started_at: stuck += (now - s.stuck_started_at).total_seconds()
    end = s.stopped_at or now
    elapsed = max(0.0, (end - s.started_at).total_seconds()) if s.started_at else 0
    b = db.get(Booking, s.booking_id); f = db.get(Farmer, b.farmer_id) if b else None
    m = db.get(Machine, s.machine_id) if s.machine_id else None
    return d(s, stuck_hours=round(stuck / 3600, 2), elapsed_seconds=round(elapsed),
             working_seconds=round(max(0.0, elapsed - stuck)),
             farmer_name=f.name if f else "", village=f.village if f else "",
             service=b.service if b else "", machine_name=m.name if m else "")

def _close_stuck(s, now):
    if s.stuck_started_at: s.stuck_seconds = (s.stuck_seconds or 0) + (now - s.stuck_started_at).total_seconds()
    s.stuck_started_at = None

@app.get("/api/job-sessions")
def job_sessions(operator_id: int | None = None, u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        q = db.query(JobSession).order_by(JobSession.id.desc())
        if u.role == "operator":
            q = q.filter(JobSession.operator_id == u.operator_id) if u.operator_id else q.filter(JobSession.id == -1)
        elif operator_id:
            q = q.filter(JobSession.operator_id == operator_id)
        return [_session_out(db, s) for s in q.all()]
    finally:
        db.close()

@app.post("/api/job-sessions")
def start_session(body: SessionStartIn, u: User = Depends(require_user)):
    """▶ Start meter: opens the live timer for this booking at the entered hour-meter reading."""
    if u.role not in ("owner", "manager", "staff", "operator"):
        raise HTTPException(403, "Not allowed to start job sessions")
    if body.start_meter < 0: raise HTTPException(400, "Start meter cannot be negative")
    db = Session()
    try:
        b = db.get(Booking, body.booking_id)
        if not b: raise HTTPException(404, "booking not found")
        if u.role == "operator" and b.operator_id != u.operator_id:
            raise HTTPException(403, "You can only start jobs assigned to you")
        if b.status in ("completed", "cancelled"): raise HTTPException(409, f"booking #{b.id} is already {b.status}")
        live = db.query(JobSession).filter(JobSession.status.in_(["running", "stuck", "stopped"])).all()
        if any(s.booking_id == b.id for s in live): raise HTTPException(409, "This job's meter is already running")
        if b.operator_id and any(s.operator_id == b.operator_id for s in live):
            raise HTTPException(409, "You already have a job running — stop & complete it before starting another")
        s = JobSession(booking_id=b.id, operator_id=b.operator_id, machine_id=b.machine_id, start_meter=body.start_meter)
        db.add(s); b.status = "in_progress"
        if b.machine_id: db.get(Machine, b.machine_id).status = "busy"
        if b.operator_id:
            o = db.get(Operator, b.operator_id); o.status = "on_job"
            db.add(OperatorLog(operator_id=o.id, kind="work", detail=f"Job #{b.id} meter started at {body.start_meter}h — timer running"))
        db.commit(); db.refresh(s); return _session_out(db, s)
    finally:
        db.close()

@app.post("/api/job-sessions/{sid}/stuck")
def toggle_stuck(sid: int, body: StuckIn, u: User = Depends(require_user)):
    """⏸ Stuck button: starts/stops the excluded stuck timer (wet black soil, refuelling waits, etc.)."""
    if u.role not in ("owner", "manager", "staff", "operator"):
        raise HTTPException(403, "Not allowed to update job sessions")
    if body.action not in ("start", "stop"): raise HTTPException(400, "action must be start or stop")
    db = Session()
    try:
        s = db.get(JobSession, sid)
        if not s: raise HTTPException(404, "session not found")
        if u.role == "operator" and s.operator_id != u.operator_id:
            raise HTTPException(403, "You can only update your own job session")
        if s.status not in ("running", "stuck"): raise HTTPException(409, "Stuck timer only works while the meter is running — start the job first")
        now = datetime.utcnow()
        if body.action == "start":
            if s.status == "stuck": raise HTTPException(409, "Already marked stuck")
            s.stuck_started_at = now; s.status = "stuck"
            detail = f"Job #{s.booking_id} marked STUCK — stuck time excluded from bill"
        else:
            if s.status != "stuck": raise HTTPException(409, "Not marked stuck right now")
            _close_stuck(s, now); s.status = "running"
            detail = f"Job #{s.booking_id} resumed work — {round((s.stuck_seconds or 0) / 3600, 2)}h stuck so far (excluded)"
        if s.operator_id: db.add(OperatorLog(operator_id=s.operator_id, kind="work", detail=detail))
        db.commit(); return _session_out(db, s)
    finally:
        db.close()

@app.post("/api/job-sessions/{sid}/stop")
def stop_session(sid: int, body: StopIn, u: User = Depends(require_user)):
    """⏹ Stop meter: freezes end-meter + total stuck time; acres/photo/farmer-confirm then complete the bill."""
    if u.role not in ("owner", "manager", "staff", "operator"):
        raise HTTPException(403, "Not allowed to stop job sessions")
    db = Session()
    try:
        s = db.get(JobSession, sid)
        if not s: raise HTTPException(404, "session not found")
        if u.role == "operator" and s.operator_id != u.operator_id:
            raise HTTPException(403, "You can only stop your own job session")
        if s.status not in ("running", "stuck"): raise HTTPException(409, "Meter is not running for this job")
        if body.end_meter < s.start_meter: raise HTTPException(400, f"End meter ({body.end_meter}h) cannot be less than start meter ({s.start_meter}h)")
        now = datetime.utcnow(); _close_stuck(s, now)
        s.end_meter = body.end_meter; s.stopped_at = now; s.status = "stopped"
        if s.operator_id:
            db.add(OperatorLog(operator_id=s.operator_id, kind="work",
                               detail=f"Job #{s.booking_id} meter stopped at {body.end_meter}h — {round((s.stuck_seconds or 0) / 3600, 2)}h stuck excluded, awaiting acres/photo/farmer confirm"))
        db.commit(); return _session_out(db, s)
    finally:
        db.close()

@app.post("/api/job-sessions/{sid}/complete")
def complete_session(sid: int, body: SessionCompleteIn, u: User = Depends(require_user)):
    """Finish a stopped session: acres + field photo + farmer confirmation (+ diesel) -> Job & bill, machine/operator released."""
    if u.role not in ("owner", "manager", "staff", "operator"):
        raise HTTPException(403, "Not allowed to complete job sessions")
    db = Session()
    try:
        s = db.get(JobSession, sid)
        if not s: raise HTTPException(404, "session not found")
        if u.role == "operator" and s.operator_id != u.operator_id:
            raise HTTPException(403, "You can only complete your own job session")
        if s.status != "stopped": raise HTTPException(409, "Stop the meter first, then record acres, photo and farmer confirmation")
        if not body.farmer_confirmed: raise HTTPException(400, "Farmer confirmation is required — show the billable hours/acres to the farmer and tick confirm")
        if not body.photo_name and not body.photo_data: raise HTTPException(400, "Field photo is required — upload a photo of the finished field")
        if body.area_acres <= 0: raise HTTPException(400, "Area covered (acres) must be greater than zero")
        b = db.get(Booking, s.booking_id)
        if not b: raise HTTPException(404, "booking not found")
        stuck_hours = round((s.stuck_seconds or 0) / 3600, 2)
        job, inv, followup = _finalize_job(db, b, start_meter=s.start_meter, end_meter=s.end_meter, stuck_hours=stuck_hours,
                                           area_acres=body.area_acres, photo_name=body.photo_name, photo_data=body.photo_data,
                                           diesel_litres=body.diesel_litres, farmer_confirmed=True,
                                           farmer_confirm_name=body.farmer_confirm_name.strip())
        s.status = "completed"; s.completed_at = datetime.utcnow()
        db.commit(); db.refresh(job); db.refresh(inv)
        return {**d(job), "invoice_id": inv.id, "followup": followup, "session_id": s.id, "session_status": s.status}
    finally:
        db.close()

@app.post("/api/diesel")
def diesel(body: DieselIn, u: User = Depends(require_user)):
    if u.role not in ("owner", "manager", "staff", "operator"):
        raise HTTPException(403, "Not allowed to log diesel")
    if body.litres <= 0: raise HTTPException(400, "Diesel litres must be greater than zero")
    if body.cost < 0: raise HTTPException(400, "Diesel cost cannot be negative")
    db = Session()
    try:
        m = db.get(Machine, body.machine_id)
        if not m: raise HTTPException(404, "machine not found")
        log = DieselLog(**body.model_dump()); db.add(log)
        m.diesel_litres_total += body.litres
        db.commit(); db.refresh(log); return d(log)
    finally:
        db.close()
@app.get("/api/diesel")
def diesel_list(u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        rows = db.query(DieselLog).order_by(DieselLog.id.desc()).all()
        return [d(x) for x in rows]
    finally:
        db.close()

@app.get("/api/tools")
def tools(u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        return [d(t) for t in db.query(Tool).all()]
    finally:
        db.close()
@app.post("/api/tools")
def create_tool(body: ToolIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        t = Tool(**body.model_dump()); db.add(t); db.commit(); db.refresh(t); return d(t)
    finally:
        db.close()
@app.get("/api/tool-issues")
def issues(u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        rows = db.query(ToolIssue).order_by(ToolIssue.id.desc()).all()
        out = []
        for i in rows:
            t = db.get(Tool, i.tool_id); f = db.get(Farmer, i.farmer_id)
            overdue = (not i.returned_at) and i.expected_return and i.expected_return < date.today().isoformat()
            out.append(d(i, tool_name=t.name if t else "", serial=t.serial if t else "", farmer_name=f.name if f else "", overdue=bool(overdue)))
        return out
    finally:
        db.close()
@app.post("/api/tool-issues")
def checkout(body: IssueIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        t = db.get(Tool, body.tool_id)
        if not t or t.status != "available": raise HTTPException(409, "tool not available")
        t.status = "with_farmer"; t.condition = body.out_condition
        issue = ToolIssue(**body.model_dump()); db.add(issue); db.commit(); db.refresh(issue); return d(issue)
    finally:
        db.close()
@app.post("/api/tool-issues/{iid}/return")
def checkin(iid: int, body: ReturnIn, u: User = Depends(require_staff)):
    """Deposit ₹1,000 held; damage taken from it, late days ₹300/day on their own line, rest returned."""
    if body.damage_charge < 0: raise HTTPException(400, "Damage charge cannot be negative")
    db = Session()
    try:
        i = db.get(ToolIssue, iid)
        if not i: raise HTTPException(404, "issue not found")
        if i.returned_at is not None: raise HTTPException(409, "tool already returned")
        i.returned_at = datetime.utcnow(); i.in_condition = body.in_condition; i.damage_charge = body.damage_charge
        exp = date.fromisoformat(i.expected_return); late = max(0, (date.today() - exp).days)
        i.late_days, i.late_charge = late, late * SERVICES["small_tools"]["rate"]
        t = db.get(Tool, i.tool_id); t.status = "available"; t.condition = body.in_condition
        rent = i.rent_days * SERVICES["small_tools"]["rate"]
        deposit_refund = max(0, i.deposit - body.damage_charge)
        lines = f"Small Tools rent ₹{rent:,.0f} | Late {late} day(s) ₹{i.late_charge:,.0f} | Damage ₹{body.damage_charge:,.0f} (from ₹{i.deposit:,.0f} deposit) | Deposit refund ₹{deposit_refund:,.0f}"
        inv = Invoice(farmer_id=i.farmer_id, tool_issue_id=i.id, lines=lines, amount=rent + i.late_charge,
                      due_date=date.today().isoformat())
        db.add(inv); db.commit()
        return {**d(i), "deposit_refund": deposit_refund, "invoice_id": inv.id}
    finally:
        db.close()

@app.get("/api/spares")
def spares(u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        return [d(s, low=s.qty < s.min_qty) for s in db.query(Spare).all()]
    finally:
        db.close()
@app.post("/api/spares")
def create_spare(body: SpareIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        s = Spare(**body.model_dump()); db.add(s); db.commit(); db.refresh(s); return d(s)
    finally:
        db.close()
@app.get("/api/breakdowns")
def breakdowns(u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        rows = db.query(Breakdown).order_by(Breakdown.id.desc()).all()
        out = []
        for b in rows:
            m = db.get(Machine, b.machine_id); out.append(d(b, machine_name=m.name if m else ""))
        return out
    finally:
        db.close()
@app.post("/api/breakdowns")
def report_breakdown(body: BreakdownIn, u: User = Depends(require_user)):
    """Breakdown reaches mechanic at once; waiting farmers are told (count = queued bookings for that machine)."""
    if u.role not in ("owner", "manager", "staff", "operator"):
        raise HTTPException(403, "Not allowed to report breakdowns")
    db = Session()
    try:
        m = db.get(Machine, body.machine_id)
        if not m: raise HTTPException(404, "machine not found")
        m.status = "breakdown"; waiting = db.query(Booking).filter(Booking.machine_id == m.id, Booking.status.in_(["pending", "scheduled"])).count()
        if body.description.lower().find("harvest") >= 0 or m.mtype == "harvester": waiting = max(waiting, 3)
        br = Breakdown(machine_id=m.id, description=body.description, mechanic_notified=True, farmers_notified=waiting)
        db.add(br); db.commit(); db.refresh(br)
        return {**d(br), "message": f"Mechanic notified. {waiting} waiting farmer(s) told of delay."}
    finally:
        db.close()
@app.post("/api/breakdowns/{bid}/resolve")
def resolve_breakdown(bid: int, u: User = Depends(require_staff)):
    db = Session()
    try:
        br = db.get(Breakdown, bid)
        if not br: raise HTTPException(404, "not found")
        br.status = "resolved"; m = db.get(Machine, br.machine_id); m.status = "available"; db.commit(); return {"ok": True}
    finally:
        db.close()
@app.post("/api/operators/{oid}/status")
def set_operator_status(oid: int, body: StatusIn, u: User = Depends(require_user)):
    """Manager marks manpower live availability: available | on_job | on_leave. Leave changes are logged."""
    if u.role == "operator" and u.operator_id != oid:
        raise HTTPException(403, "You can only update your own status")
    if u.role not in ("owner", "manager", "staff", "operator"):
        raise HTTPException(403, "Not allowed to update operator status")
    if body.status not in ("available", "on_job", "on_leave"): raise HTTPException(400, "status must be available, on_job or on_leave")
    db = Session()
    try:
        o = db.get(Operator, oid)
        if not o: raise HTTPException(404, "operator not found")
        old = o.status; o.status = body.status
        if old != body.status:
            if body.status == "on_leave":
                db.add(OperatorLog(operator_id=o.id, kind="leave", detail="Marked on leave"))
            elif old == "on_leave":
                db.add(OperatorLog(operator_id=o.id, kind="leave", detail=f"Returned from leave — now {body.status.replace('_', ' ')}"))
        db.commit(); return operator_summary(db, o)
    finally:
        db.close()

@app.post("/api/machines/{mid}/status")
def set_machine_status(mid: int, body: StatusIn, u: User = Depends(require_staff)):
    """Manager marks machinery live availability: available | busy | maintenance (breakdown is set via breakdown reports)."""
    if body.status not in ("available", "busy", "maintenance"): raise HTTPException(400, "status must be available, busy or maintenance")
    db = Session()
    try:
        m = db.get(Machine, mid)
        if not m: raise HTTPException(404, "machine not found")
        m.status = body.status; db.commit(); return d(m)
    finally:
        db.close()

@app.post("/api/machines/{mid}/service")
def do_service(mid: int, body: ServiceIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        m = db.get(Machine, mid)
        if not m: raise HTTPException(404, "not found")
        m.last_service_hours = m.hour_meter; db.commit(); return d(m)
    finally:
        db.close()

@app.get("/api/invoices")
def invoices(u: User = Depends(require_user)):
    if u.role == "operator":
        return []
    db = Session()
    try:
        q = db.query(Invoice).order_by(Invoice.id.desc())
        if u.role == "farmer":
            q = q.filter(Invoice.farmer_id == u.farmer_id) if u.farmer_id else q.filter(Invoice.id == -1)
        out = []
        for inv in q.all():
            f = db.get(Farmer, inv.farmer_id)
            out.append(d(inv, farmer_name=f.name if f else "", village=f.village if f else "",
                         balance=round(inv.amount - inv.paid, 2),
                         status="paid" if inv.paid >= inv.amount else ("partial" if inv.paid else "unpaid")))
        return out
    finally:
        db.close()
@app.post("/api/payments")
def pay(body: PaymentIn, u: User = Depends(require_staff)):
    if body.amount <= 0: raise HTTPException(400, "Payment amount must be greater than zero")
    db = Session()
    try:
        inv = db.get(Invoice, body.invoice_id)
        if not inv: raise HTTPException(404, "invoice not found")
        balance = round(inv.amount - inv.paid, 2)
        if body.amount > balance + 0.01: raise HTTPException(400, f"Payment (₹{body.amount:,.0f}) exceeds remaining balance (₹{balance:,.0f})")
        p = Payment(**body.model_dump()); db.add(p); inv.paid = round(inv.paid + body.amount, 2); db.commit(); db.refresh(p); return d(p)
    finally:
        db.close()
@app.post("/api/invoices/{iid}/remind")
def remind(iid: int, u: User = Depends(require_staff)):
    db = Session()
    try:
        inv = db.get(Invoice, iid)
        if not inv: raise HTTPException(404, "not found")
        inv.reminders += 1; f = db.get(Farmer, inv.farmer_id); db.commit()
        return {"hindi_sms": hindi_reminder(f, inv.amount - inv.paid, inv.id), "reminders": inv.reminders}
    finally:
        db.close()

@app.get("/api/dashboard")
def dashboard(period: str = "season", u: User = Depends(require_user)):
    """Owner view: income & running cost per machine, utilisation, dues by village, operator pay, subsidy."""
    if u.role not in ("owner", "manager", "staff"):
        return {"period": period, "total_income": 0, "machines": [], "dues_by_village": {},
                "total_dues": 0, "operator_pay": [], "subsidy": None,
                "pending_bookings": 0, "late_tools": 0, "share_summary": ""}
    db = Session()
    today = date.today()
    def since(rows, dt):
        if period == "today": return rows if dt.date() == today else None, dt.date() == today
        if period == "week": return rows, dt.date() >= today - timedelta(days=7)
        return rows, True
    total_income = 0.0; machine_rows = []
    for m in db.query(Machine).all():
        jobs = db.query(Job).join(Booking, Job.booking_id == Booking.id).filter(Booking.machine_id == m.id).all()
        period_jobs = [j for j in jobs if since(jobs, j.created_at)[1]]
        inc = sum(j.amount for j in period_jobs)
        hrs = sum(j.hours for j in period_jobs)
        period_diesel = [x for x in db.query(DieselLog).filter(DieselLog.machine_id == m.id).all() if since([], x.at)[1]]
        diesel_litres = sum(x.litres for x in period_diesel)
        diesel_cost = diesel_litres * 95
        machine_rows.append({"machine": m.name, "type": m.mtype, "income": round(inc, 2), "engine_hours": hrs,
                             "utilisation_jobs": len(period_jobs), "diesel_litres": round(diesel_litres, 2),
                             "running_cost_est": round(diesel_cost, 2), "net": round(inc - diesel_cost, 2),
                             "service_due": m.hour_meter - m.last_service_hours >= m.service_interval, "status": m.status})
        total_income += inc
    dues_by_village = {}
    for inv in db.query(Invoice).all():
        bal = inv.amount - inv.paid
        if bal > 0:
            f = db.get(Farmer, inv.farmer_id)
            village = f.village.strip() if f and f.village and f.village.strip() else "Unknown"
            dues_by_village[village] = dues_by_village.get(village, 0) + bal
    op_pay = {}
    for job in db.query(Job).all():
        b = db.get(Booking, job.booking_id)
        if b and b.operator_id: op_pay[b.operator_id] = op_pay.get(b.operator_id, 0) + job.hours * (db.get(Operator, b.operator_id).hourly_wage if db.get(Operator, b.operator_id) else 150)
    operator_pay = [{"operator": (db.get(Operator, oid).name if db.get(Operator, oid) else str(oid)), "pay": round(v, 2)} for oid, v in op_pay.items()]
    sub = db.query(Subsidy).first()
    out = {"period": period, "total_income": round(total_income, 2), "machines": machine_rows,
           "dues_by_village": {k: round(v, 2) for k, v in dues_by_village.items()},
           "total_dues": round(sum(dues_by_village.values()), 2), "operator_pay": operator_pay,
           "subsidy": d(sub, claim_amount=round(sub.asset_cost * sub.claim_pct / 100, 2)) if sub else None,
           "pending_bookings": db.query(Booking).filter(Booking.status == "pending").count(),
           "late_tools": db.query(ToolIssue).filter(ToolIssue.returned_at.is_(None), ToolIssue.expected_return < today.isoformat()).count(),
           "share_summary": ""}
    out["share_summary"] = (f"Dharti Agri Rentals ({period}): income ₹{out['total_income']:,.0f}, "
                            f"dues ₹{out['total_dues']:,.0f} across {len(dues_by_village)} villages, "
                            f"{out['pending_bookings']} bookings pending.")
    db.close(); return out

@app.get("/api/owner/profit")
def owner_profit(owner: User = Depends(require_owner)):
    """Owner dashboard: profit per month for the last 12 months.

    income   = job bills created that month (Job.amount)
    collected= cash/UPI/mandi payments received that month (Payment.amount)
    diesel   = estimated diesel cost that month (litres x ₹95, same estimate as /api/dashboard)
    op_pay   = operator pay earned that month (job hours x hourly wage)
    salary_paid = salary payments actually logged that month (OperatorLog kind=salary)
    profit   = income - diesel - op_pay  (accrued basis; collected is shown for cash view)
    """
    db = Session()
    today = date.today()
    months = []
    y, m = today.year, today.month
    for _ in range(12):
        months.append(f"{y:04d}-{m:02d}")
        m -= 1
        if m == 0: m, y = 12, y - 1
    months.reverse()
    bucket = {k: {"month": k, "income": 0.0, "collected": 0.0, "diesel_cost": 0.0,
                  "operator_pay": 0.0, "salary_paid": 0.0, "jobs": 0} for k in months}

    def key(dt):
        if not dt: return None
        k = dt.strftime("%Y-%m")
        return k if k in bucket else None

    for j in db.query(Job).all():
        k = key(j.created_at)
        if not k: continue
        bucket[k]["income"] += j.amount or 0
        bucket[k]["jobs"] += 1
        b = db.get(Booking, j.booking_id)
        if b and b.operator_id:
            o = db.get(Operator, b.operator_id)
            bucket[k]["operator_pay"] += (j.hours or 0) * (o.hourly_wage if o else 150)
    for x in db.query(DieselLog).all():
        k = key(x.at)
        if k: bucket[k]["diesel_cost"] += (x.litres or 0) * 95
    for p in db.query(Payment).all():
        k = key(p.at)
        if k: bucket[k]["collected"] += p.amount or 0
    for l in db.query(OperatorLog).filter(OperatorLog.kind == "salary").all():
        k = key(l.at)
        if k: bucket[k]["salary_paid"] += l.amount or 0

    out = []
    for k in months:
        r = bucket[k]
        r["income"] = round(r["income"], 2); r["collected"] = round(r["collected"], 2)
        r["diesel_cost"] = round(r["diesel_cost"], 2); r["operator_pay"] = round(r["operator_pay"], 2)
        r["salary_paid"] = round(r["salary_paid"], 2)
        r["profit"] = round(r["income"] - r["diesel_cost"] - r["operator_pay"], 2)
        del r["jobs"]
        out.append(r)
    db.close()
    return {"months": out,
            "totals": {f: round(sum(r[f] for r in out), 2) for f in ("income", "collected", "diesel_cost", "operator_pay", "salary_paid", "profit")}}

MACHINE_CSV_COLUMNS = ["machine", "type", "status", "income", "engine_hours", "utilisation_jobs",
                       "diesel_litres", "running_cost_est", "net", "service_due"]
MACHINE_CSV_NUMERIC = ["income", "engine_hours", "diesel_litres", "running_cost_est", "net"]
MACHINE_CSV_TEXT = ["machine", "type", "status"]

@app.get("/api/dashboard/export.csv")
def export_machines_csv(period: str = "season", u: User = Depends(require_staff)):
    """Machine P&L as CSV, built with pandas.

    Data curation before writing (lossless round-trip): text cells are
    None/NaN -> "" and whitespace-collapsed to one line, numeric columns are
    coerced (bad values -> 0) and rounded to 2dp, service_due -> yes/no.
    QUOTE_MINIMAL then quotes any cell containing a comma/quote/newline
    (e.g. "Combine Harvester CH1 (new, subsidised)") instead of shifting
    columns, which the old hand-joined frontend CSV did.
    """
    rows = dashboard(period, u)["machines"]
    df = pd.DataFrame(rows, columns=MACHINE_CSV_COLUMNS)
    for col in MACHINE_CSV_TEXT:
        df[col] = df[col].fillna("").astype(str).str.strip().str.replace(r"\s+", " ", regex=True)
        df[col] = df[col].map(lambda v: f"'{v}" if v[:1] in ("=", "+", "-", "@", "\t", "\r") else v)
    for col in MACHINE_CSV_NUMERIC:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).round(2)
    df["utilisation_jobs"] = pd.to_numeric(df["utilisation_jobs"], errors="coerce").fillna(0).astype(int)
    df["service_due"] = df["service_due"].fillna(False).map(lambda v: "yes" if v is True or v == True else "no")
    csv_text = df.to_csv(index=False, quoting=csv.QUOTE_MINIMAL, lineterminator="\n")
    return Response(csv_text.encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="dharti-machines-{period}.csv"'})
