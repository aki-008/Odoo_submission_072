from datetime import datetime, timedelta, date
from fastapi import APIRouter, HTTPException, Request, Depends
from dharti.database import Session
from dharti.models import *
from dharti.constants import *
from dharti.utils import *
from dharti.security import *
from dharti.schemas import *
from dharti.operations import *

router = APIRouter()

import csv
from io import BytesIO
import pandas as pd
from fastapi.responses import Response

@router.get("/api/invoices")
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
@router.post("/api/payments")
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
@router.post("/api/invoices/{iid}/remind")
def remind(iid: int, u: User = Depends(require_staff)):
    db = Session()
    try:
        inv = db.get(Invoice, iid)
        if not inv: raise HTTPException(404, "not found")
        inv.reminders += 1; f = db.get(Farmer, inv.farmer_id); db.commit()
        return {"hindi_sms": hindi_reminder(f, inv.amount - inv.paid, inv.id), "reminders": inv.reminders}
    finally:
        db.close()

@router.get("/api/dashboard")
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

@router.get("/api/owner/profit")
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

@router.get("/api/dashboard/export.csv")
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

