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

@router.get("/api/operators")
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

@router.post("/api/operators")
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

@router.post("/api/operators/{oid}/account")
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

@router.get("/api/admin/accounts")
def admin_accounts(owner: User = Depends(require_owner)):
    """Admin panel: the admin login plus every manager and operator account."""
    db = Session()
    managers = [public_user(u) for u in db.query(User).filter(User.role == "manager").order_by(User.id.asc()).all()]
    ops = [operator_summary(db, o) for o in db.query(Operator).order_by(Operator.id.asc()).all()]
    out = {"admin": public_user(owner), "managers": managers, "operators": ops}
    db.close(); return out

@router.post("/api/admin/managers")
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

@router.post("/api/admin/managers/{uid}/account")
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

@router.post("/api/operators/{oid}/salary")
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

@router.get("/api/operator-logs")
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

