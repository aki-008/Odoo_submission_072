"""Database seeding + first-start admin bootstrap."""
from dharti.database import Session
from dharti.models import *
from dharti.security import *
from dharti.security import _write_admin_creds  # underscore name: not picked up by star import

# ---------------- seed ----------------
def seed(db):
    if db.query(Farmer).count(): return
    ops = [Operator(name=n, phone=f"98{i:08d}", hourly_wage=150) for i, n in enumerate(
        ["Suresh Yadav","Mohan Lal","Rafiq Khan","Bablu Singh","Kamlesh Patel","Arjun Verma","Devendra Rao","Imran Sheikh","Gopal Sharma","Vinod Kumar"], 1)]
    ops[8].status = "on_leave"; ops[9].status = "on_leave"  # two operators home sowing their own fields
    db.add_all(ops)
    machines = []
    for i in range(1, 9): machines.append(Machine(name=f"Tractor T{i}", mtype="tractor", registration=f"MP09-T{i}", hour_meter=400 + i * 137, last_service_hours=i * 40))
    for i in range(1, 6): machines.append(Machine(name=f"Seed Drill SD{i}", mtype="seed_drill", hour_meter=200 + i * 61, last_service_hours=i * 30))
    h1 = Machine(name="Combine Harvester CH1 (new, subsidised)", mtype="harvester", hour_meter=80, last_service_hours=0)
    h2 = Machine(name="Combine Harvester CH2", mtype="harvester", hour_meter=1930, last_service_hours=1650)
    h2.status = "breakdown"  # snapped belt, service 80h overdue (1930-1650=280 > 250 interval)
    machines += [h1, h2, Machine(name="Straw Reaper SR1", mtype="straw_reaper"), Machine(name="Straw Reaper SR2", mtype="straw_reaper")]
    db.add_all(machines); db.flush()
    farmers = [
        Farmer(name="Ramesh Patel", phone="9826000001", village="Borda", group_name="Sarpanch group", group_discount_pct=10),
        Farmer(name="Sunita Bai", phone="9826000002", village="Khandwa Road"),
        Farmer(name="Lakhan Singh", phone="9826000003", village="Hatod"),
        Farmer(name="Farhan Sheikh", phone="9826000004", village="Borda"),
        Farmer(name="Kishore Malviya", phone="9826000005", village="Sanwer"),
    ]
    db.add_all(farmers); db.flush()
    fields = [Field(farmer_id=f.id, name=f"{f.name.split()[0]}-1", village=f.village, acres=a)
              for f, a in zip(farmers, [3.2, 2.0, 4.5, 1.8, 5.0])]
    db.add_all(fields); db.flush()
    tools = [Tool(name="Battery Sprayer", serial=f"SP-{i:02d}", kind="sprayer") for i in range(1, 13)] + \
            [Tool(name="Water Pump", serial=f"WP-{i:02d}", kind="pump") for i in range(1, 7)]
    db.add_all(tools)
    db.add_all([Spare(name="Harvester belt", qty=0, min_qty=2), Spare(name="Tractor tyre tube", qty=4, min_qty=2),
                Spare(name="Seed drill tine", qty=18, min_qty=10), Spare(name="Engine oil filter", qty=1, min_qty=4)])
    db.add(Breakdown(machine_id=h2.id, description="Snapped belt mid-field; 3 farmers waiting; service 80 engine-hours overdue.", mechanic_notified=True, farmers_notified=3))
    db.add(Subsidy(asset="Combine Harvester CH1", asset_cost=2400000, claim_pct=40, status="filed — 40% = ₹9,60,000 claim"))
    # sample bookings: a missed call, a WhatsApp request, fair queue after rain
    db.add_all([
        Booking(farmer_id=farmers[0].id, field_id=fields[0].id, service="tractor_rotavator", crop="soybean", source="missed_call",
                requested_date="2026-06-05", est_qty=3.2, notes="12 bigha reported — saved as 3.2 acres"),
        Booking(farmer_id=farmers[1].id, field_id=fields[1].id, service="seed_drill", crop="soybean", source="whatsapp",
                requested_date="2026-06-06", est_qty=2.0),
        Booking(farmer_id=farmers[2].id, field_id=fields[2].id, service="harvester", crop="wheat", source="call",
                requested_date="2026-03-10", est_qty=4.5, machine_id=h2.id, status="pending", notes="Waiting behind broken CH2"),
    ])
    db.commit()

_initialized = False

def _ensure_initialized():
    global _initialized
    if _initialized:
        return
    _startup()
    _initialized = True

def _startup():
    global _initialized
    db = Session()
    try:
        seed(db)
        # Remove the old hard-coded demo logins: only farmers self-signup;
        # admin creates manager/operator credentials.
        for u in db.query(User).filter(User.email.in_(LEGACY_DEMO_EMAILS)).all():
            if u.role != "owner":
                db.delete(u)
        for op in db.query(Operator).filter(Operator.login_email == "operator@dharti.in").all():
            op.login_email = ""; op.login_password = ""
        db.flush()
        owner = db.query(User).filter(User.role == "owner").order_by(User.id.asc()).first()
        needs_new = (
            owner is None
            or owner.email.lower() != ADMIN_EMAIL.lower()
            or not verify_pw(ADMIN_PASSWORD, owner.password_hash)
        )
        if needs_new:
            email, password = ADMIN_EMAIL, ADMIN_PASSWORD
            if owner is None:
                owner = User(name="Dharti Admin", role="owner")
                db.add(owner)
            else:
                owner.name = owner.name or "Dharti Admin"
            owner.email, owner.password_hash = email, hash_pw(password)
            db.commit()
        _write_admin_creds(ADMIN_EMAIL, ADMIN_PASSWORD)
        db.commit()
        _initialized = True
    finally: db.close()

