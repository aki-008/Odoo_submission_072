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

from dharti.seed import _ensure_initialized

@router.post("/api/auth/register")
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

@router.post("/api/auth/login")
def login(body: LoginIn):
    _ensure_initialized()
    db = Session(); u = db.query(User).filter(User.email == body.email.strip().lower()).first()
    if not u or not verify_pw(body.password, u.password_hash): db.close(); raise HTTPException(401, "Invalid email or password")
    if u.role == "operator" and u.operator_id:  # manager sees every operator login time
        db.add(OperatorLog(operator_id=u.operator_id, kind="login", detail=f"Logged in as {u.email}"))
        db.commit()
    out = {"token": make_token(u), "user": public_user(u)}; db.close(); return out

@router.get("/api/auth/me")
def me(request: Request):
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "): raise HTTPException(401, "Not logged in")
    db = Session(); u = user_from_token(db, auth[7:])
    if not u: db.close(); raise HTTPException(401, "Session expired — please log in again")
    out = public_user(u); db.close(); return out

