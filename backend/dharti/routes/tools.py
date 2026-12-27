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

@router.get("/api/tools")
def tools(u: User = Depends(require_user)):
    if u.role == "farmer":
        return []
    db = Session()
    try:
        return [d(t) for t in db.query(Tool).all()]
    finally:
        db.close()
@router.post("/api/tools")
def create_tool(body: ToolIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        t = Tool(**body.model_dump()); db.add(t); db.commit(); db.refresh(t); return d(t)
    finally:
        db.close()
@router.get("/api/tool-issues")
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
@router.post("/api/tool-issues")
def checkout(body: IssueIn, u: User = Depends(require_staff)):
    db = Session()
    try:
        t = db.get(Tool, body.tool_id)
        if not t or t.status != "available": raise HTTPException(409, "tool not available")
        t.status = "with_farmer"; t.condition = body.out_condition
        issue = ToolIssue(**body.model_dump()); db.add(issue); db.commit(); db.refresh(issue); return d(issue)
    finally:
        db.close()
@router.post("/api/tool-issues/{iid}/return")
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

