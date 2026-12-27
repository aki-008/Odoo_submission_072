"""Pydantic request schemas."""
from datetime import datetime
from fastapi import HTTPException
from pydantic import BaseModel

class RegisterIn(BaseModel):
    name: str; email: str; password: str; role: str = "farmer"
class LoginIn(BaseModel):
    email: str; password: str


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


