"""Auth: pbkdf2 + HMAC tokens, role guards, static admin login (stdlib only)."""
import base64, hashlib, hmac, json as _json, os, secrets, time
from fastapi import HTTPException, Request
from dharti.database import Session
from dharti.models import User

AUTH_SECRET = os.environ.get("AUTH_SECRET")
if not AUTH_SECRET:
    raise RuntimeError("AUTH_SECRET environment variable must be set before starting the API.")
def hash_pw(pw: str) -> str:
    salt = secrets.token_hex(16)
    return f"{salt}${hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), 120_000).hex()}"
def verify_pw(pw: str, stored: str) -> bool:
    try:
        salt, h = stored.split("$", 1)
        return hmac.compare_digest(hashlib.pbkdf2_hmac('sha256', pw.encode(), bytes.fromhex(salt), 120_000).hex(), h)
    except Exception: return False
def make_token(u) -> str:
    payload = base64.urlsafe_b64encode(_json.dumps({"sub": u.id, "email": u.email, "role": u.role, "exp": int(time.time()) + 7 * 86400}).encode()).decode()
    sig = hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
    return f"{payload}.{sig}"
def user_from_token(db, token: str):
    try:
        payload, sig = token.rsplit(".", 1)
        if not hmac.compare_digest(hmac.new(AUTH_SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest(), sig): return None
        data = _json.loads(base64.urlsafe_b64decode(payload.encode()))
        if data["exp"] < time.time(): return None
        return db.get(User, data["sub"])
    except Exception: return None
def public_user(u): return {"id": u.id, "name": u.name, "email": u.email, "role": u.role,
                             "operator_id": u.operator_id, "farmer_id": u.farmer_id}

# ---------------- admin credentials (static login ID + password) ----------------
ADMIN_CRED_FILE = os.path.join(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "admin_credentials.txt")
ADMIN_EMAIL = "admin-f0748b9d@dharti.in"
ADMIN_PASSWORD = "3zLLJiK5zfssrJ"
LEGACY_DEMO_EMAILS = ("owner@dharti.in", "manager@dharti.in", "operator@dharti.in", "farmer@dharti.in")
def _read_admin_creds():
    return {"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
def _write_admin_creds(email: str = ADMIN_EMAIL, password: str = ADMIN_PASSWORD):
    try:
        with open(ADMIN_CRED_FILE, "w", encoding="utf-8") as f:
            f.write(f"email={email}\npassword={password}\n")
        saved_msg = f"  Saved to: {ADMIN_CRED_FILE}"
    except OSError:
        saved_msg = "  (Read-only filesystem — skipped saving credentials file)"
    print("\n" + "=" * 68)
    print("DHARTI ADMIN LOGIN CREDENTIALS (keep these safe)")
    print(f"  Login ID: {email}")
    print(f"  Password: {password}")
    print(saved_msg)
    print("=" * 68 + "\n")
def _bearer_user(request: Request, db):
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise HTTPException(401, "Not logged in")
    u = user_from_token(db, auth[7:])
    if not u:
        raise HTTPException(401, "Session expired — please log in again")
    return u
def require_user(request: Request):
    db = Session()
    try:
        return _bearer_user(request, db)
    finally:
        db.close()
def require_staff(request: Request):
    db = Session()
    try:
        u = _bearer_user(request, db)
        if u.role not in ("owner", "manager", "staff"):
            raise HTTPException(403, "Manager or owner access only")
        return u
    finally:
        db.close()
def require_owner(request: Request):
    db = Session()
    try:
        u = _bearer_user(request, db)
        if u.role != "owner":
            raise HTTPException(403, "Admin (owner) access only")
        return u
    finally:
        db.close()

