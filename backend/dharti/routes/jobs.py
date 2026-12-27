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

@router.get("/api/jobs")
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

@router.post("/api/jobs")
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
@router.get("/api/job-sessions")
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

@router.post("/api/job-sessions")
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

@router.post("/api/job-sessions/{sid}/stuck")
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

@router.post("/api/job-sessions/{sid}/stop")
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

@router.post("/api/job-sessions/{sid}/complete")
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

@router.post("/api/diesel")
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
@router.get("/api/diesel")
def diesel_list(u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        rows = db.query(DieselLog).order_by(DieselLog.id.desc()).all()
        return [d(x) for x in rows]
    finally:
        db.close()

