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

@router.get("/api/health")
def health(): return {"ok": True, "services": SERVICES, "bigha_to_acre": BIGHA_TO_ACRE}

@router.get("/api/farmers")
def farmers(u: User = Depends(require_user)):
    db = Session()
    try:
        q = db.query(Farmer)
        if u.role == "farmer":
            q = q.filter(Farmer.id == u.farmer_id) if u.farmer_id else q.filter(Farmer.id == -1)
        return [d(f, fields=[d(x) for x in f.fields]) for f in q.all()]
    finally:
        db.close()
@router.post("/api/farmers")
def create_farmer(body: FarmerIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        f = Farmer(**body.model_dump()); db.add(f); db.commit(); db.refresh(f); return d(f)
    finally:
        db.close()
@router.get("/api/fields")
def fields(u: User = Depends(require_user)):
    db = Session()
    try:
        q = db.query(Field)
        if u.role == "farmer":
            q = q.filter(Field.farmer_id == u.farmer_id) if u.farmer_id else q.filter(Field.id == -1)
        return [d(x) for x in q.all()]
    finally:
        db.close()
@router.post("/api/fields")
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
@router.get("/api/machines")
def machines(u: User = Depends(require_user)):
    db = Session()
    try:
        rows = db.query(Machine).all()
        return [d(m, hours_since_service=round(m.hour_meter - m.last_service_hours, 1),
                  service_due=m.hour_meter - m.last_service_hours >= m.service_interval) for m in rows]
    finally:
        db.close()
