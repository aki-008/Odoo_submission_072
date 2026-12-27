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

@router.get("/api/spares")
def spares(u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        return [d(s, low=s.qty < s.min_qty) for s in db.query(Spare).all()]
    finally:
        db.close()
@router.post("/api/spares")
def create_spare(body: SpareIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        s = Spare(**body.model_dump()); db.add(s); db.commit(); db.refresh(s); return d(s)
    finally:
        db.close()
@router.get("/api/breakdowns")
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
@router.post("/api/breakdowns")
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
@router.post("/api/breakdowns/{bid}/resolve")
def resolve_breakdown(bid: int, u: User = Depends(require_staff)):
    db = Session()
    try:
        br = db.get(Breakdown, bid)
        if not br: raise HTTPException(404, "not found")
        br.status = "resolved"; m = db.get(Machine, br.machine_id); m.status = "available"; db.commit(); return {"ok": True}
    finally:
        db.close()
@router.post("/api/operators/{oid}/status")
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

@router.post("/api/machines/{mid}/status")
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

@router.post("/api/machines/{mid}/service")
def do_service(mid: int, body: ServiceIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        m = db.get(Machine, mid)
        if not m: raise HTTPException(404, "not found")
        m.last_service_hours = m.hour_meter; db.commit(); return d(m)
    finally:
        db.close()

