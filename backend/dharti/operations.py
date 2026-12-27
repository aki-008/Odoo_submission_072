"""Shared domain helpers used by several route modules."""
from datetime import datetime, timedelta, date
from fastapi import HTTPException
from dharti.constants import SERVICES, TRAVEL_BUFFER_MIN
from dharti.models import *
from dharti.utils import bill_amount, d

__all__ = ["operator_summary", "_slot_conflict", "_shift_booking", "_validate_photo_data",
           "_finalize_job", "_session_out", "_close_stuck", "MAX_PHOTO_DATA_LEN"]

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

