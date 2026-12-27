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

@router.get("/api/bookings")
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

@router.post("/api/bookings")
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

@router.post("/api/bookings/{bid}/assign")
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

@router.post("/api/bookings/{bid}/reschedule")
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

@router.post("/api/bookings/reschedule-today")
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

@router.post("/api/bookings/{bid}/status")
def set_status(bid: int, body: StatusIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        b = db.get(Booking, bid)
        if not b: raise HTTPException(404, "not found")
        b.status = body.status; db.commit(); return d(b)
    finally:
        db.close()

