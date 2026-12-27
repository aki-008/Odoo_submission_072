"""SQLAlchemy models."""
from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from dharti.database import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True); name = Column(String); email = Column(String, unique=True)
    password_hash = Column(String); role = Column(String, default="staff")  # owner|manager|operator|farmer|staff
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True)  # links operator logins to their fleet profile
    farmer_id = Column(Integer, ForeignKey("farmers.id"), nullable=True)      # links farmer logins to their khata profile
    created_at = Column(DateTime, default=datetime.utcnow)

class Farmer(Base):
    __tablename__ = "farmers"
    id = Column(Integer, primary_key=True); name = Column(String); phone = Column(String)
    village = Column(String); group_name = Column(String, default=""); group_discount_pct = Column(Float, default=0)
    fields = relationship("Field", back_populates="farmer")
class Field(Base):
    __tablename__ = "fields"
    id = Column(Integer, primary_key=True); farmer_id = Column(Integer, ForeignKey("farmers.id"))
    farmer = relationship("Farmer", back_populates="fields")
    name = Column(String); village = Column(String); acres = Column(Float)
class Machine(Base):
    __tablename__ = "machines"
    id = Column(Integer, primary_key=True); name = Column(String); mtype = Column(String)
    registration = Column(String, default=""); hour_meter = Column(Float, default=0)
    last_service_hours = Column(Float, default=0); service_interval = Column(Float, default=250)
    status = Column(String, default="available")  # available|busy|breakdown|maintenance
    diesel_litres_total = Column(Float, default=0)
class Operator(Base):
    __tablename__ = "operators"
    id = Column(Integer, primary_key=True); name = Column(String); phone = Column(String)
    status = Column(String, default="available")  # available|on_job|on_leave
    hourly_wage = Column(Float, default=150)
    login_email = Column(String, default="")     # manager-visible credential, kept even after deletion
    login_password = Column(String, default="")  # manager-visible password for future use (MVP; reset stores new one)
    is_deleted = Column(Boolean, default=False)  # soft-delete: archived with all details for future use
    deleted_at = Column(DateTime, nullable=True)
class Booking(Base):
    __tablename__ = "bookings"
    id = Column(Integer, primary_key=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id")); field_id = Column(Integer, ForeignKey("fields.id"), nullable=True)
    machine_id = Column(Integer, ForeignKey("machines.id"), nullable=True); operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True)
    service = Column(String); crop = Column(String, default="soybean"); source = Column(String, default="call")
    requested_date = Column(String); scheduled_start = Column(DateTime, nullable=True); scheduled_end = Column(DateTime, nullable=True)
    est_qty = Column(Float, default=0); status = Column(String, default="pending")
    notes = Column(String, default=""); created_at = Column(DateTime, default=datetime.utcnow)
class Job(Base):
    __tablename__ = "jobs"
    id = Column(Integer, primary_key=True); booking_id = Column(Integer, ForeignKey("bookings.id"))
    start_meter = Column(Float); end_meter = Column(Float); stuck_hours = Column(Float, default=0)
    hours = Column(Float); area_acres = Column(Float, default=0); photo_name = Column(String, default="")
    photo_data = Column(String, default="")  # downscaled JPEG data-URL uploaded by the operator (MVP)
    diesel_litres = Column(Float, default=0); farmer_confirmed = Column(Boolean, default=False); amount = Column(Float, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
class JobSession(Base):
    """Live field session behind the operator's Start/Stop-meter buttons.
    One active session per booking/operator: running <-> stuck (excluded timer) -> stopped -> completed (creates the Job + bill)."""
    __tablename__ = "job_sessions"
    id = Column(Integer, primary_key=True); booking_id = Column(Integer, ForeignKey("bookings.id"))
    operator_id = Column(Integer, ForeignKey("operators.id"), nullable=True); machine_id = Column(Integer, ForeignKey("machines.id"), nullable=True)
    status = Column(String, default="running")  # running|stuck|stopped|completed
    start_meter = Column(Float); end_meter = Column(Float, nullable=True)
    started_at = Column(DateTime, default=datetime.utcnow); stopped_at = Column(DateTime, nullable=True); completed_at = Column(DateTime, nullable=True)
    stuck_started_at = Column(DateTime, nullable=True); stuck_seconds = Column(Float, default=0)  # accumulated closed stuck intervals
class DieselLog(Base):
    __tablename__ = "diesel_logs"
    id = Column(Integer, primary_key=True); machine_id = Column(Integer, ForeignKey("machines.id"))
    booking_id = Column(Integer, ForeignKey("bookings.id"), nullable=True)
    litres = Column(Float); cost = Column(Float); at = Column(DateTime, default=datetime.utcnow)
class Tool(Base):
    __tablename__ = "tools"
    id = Column(Integer, primary_key=True); name = Column(String); serial = Column(String)
    kind = Column(String); status = Column(String, default="available"); condition = Column(String, default="good")
class ToolIssue(Base):
    __tablename__ = "tool_issues"
    id = Column(Integer, primary_key=True); tool_id = Column(Integer, ForeignKey("tools.id")); farmer_id = Column(Integer, ForeignKey("farmers.id"))
    out_condition = Column(String, default="good"); out_at = Column(DateTime, default=datetime.utcnow)
    expected_return = Column(String); returned_at = Column(DateTime, nullable=True); in_condition = Column(String, default="")
    deposit = Column(Float, default=1000); damage_charge = Column(Float, default=0); late_days = Column(Integer, default=0); late_charge = Column(Float, default=0)
    rent_days = Column(Integer, default=1)
class OperatorLog(Base):
    __tablename__ = "operator_logs"
    id = Column(Integer, primary_key=True); operator_id = Column(Integer, ForeignKey("operators.id"))
    kind = Column(String, default="note")  # login|work|leave|salary|account|created
    detail = Column(String, default=""); amount = Column(Float, default=0)
    at = Column(DateTime, default=datetime.utcnow)
class Spare(Base):
    __tablename__ = "spares"
    id = Column(Integer, primary_key=True); name = Column(String); qty = Column(Integer, default=0); min_qty = Column(Integer, default=1)
class Breakdown(Base):
    __tablename__ = "breakdowns"
    id = Column(Integer, primary_key=True); machine_id = Column(Integer, ForeignKey("machines.id"))
    description = Column(String); status = Column(String, default="reported"); mechanic_notified = Column(Boolean, default=False)
    farmers_notified = Column(Integer, default=0); at = Column(DateTime, default=datetime.utcnow)
class Invoice(Base):
    __tablename__ = "invoices"
    id = Column(Integer, primary_key=True); farmer_id = Column(Integer, ForeignKey("farmers.id"))
    booking_id = Column(Integer, ForeignKey("bookings.id"), nullable=True); tool_issue_id = Column(Integer, nullable=True)
    lines = Column(String, default="")  # human-readable bill lines
    amount = Column(Float); paid = Column(Float, default=0); gst_pct = Column(Float, default=0)  # machine hire: no GST
    due_date = Column(String); reminders = Column(Integer, default=0); created_at = Column(DateTime, default=datetime.utcnow)
class Payment(Base):
    __tablename__ = "payments"
    id = Column(Integer, primary_key=True); invoice_id = Column(Integer, ForeignKey("invoices.id"))
    amount = Column(Float); method = Column(String)  # cash|upi|mandi  (mandi = pay after crop sale)
    at = Column(DateTime, default=datetime.utcnow)
class AgentLog(Base):
    """Audit trail for the farmer booking agent: every tool call + confirmation decision."""
    __tablename__ = "agent_logs"
    id = Column(Integer, primary_key=True); farmer_id = Column(Integer, nullable=True)
    action = Column(String)  # tool name | draft_created | confirmed | cancelled | blocked
    detail = Column(String, default=""); at = Column(DateTime, default=datetime.utcnow)
class Subsidy(Base):
    __tablename__ = "subsidy"
    id = Column(Integer, primary_key=True); asset = Column(String); asset_cost = Column(Float)
    claim_pct = Column(Float, default=40); status = Column(String, default="filed")

