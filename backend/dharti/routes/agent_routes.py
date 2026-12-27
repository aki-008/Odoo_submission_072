"""Farmer booking agent + voice endpoints."""
from fastapi import APIRouter, WebSocket

router = APIRouter()
import asyncio, base64, json, os, secrets, time
from types import SimpleNamespace
from datetime import timedelta, date
from fastapi import HTTPException, Depends
from websockets.asyncio.client import connect as ws_connect
from fastapi.responses import Response, JSONResponse
from dharti import agent as farmer_agent
from dharti import voice as sarvam_voice
from dharti.database import Session
from dharti.models import *
from dharti.constants import *
from dharti.utils import *
from dharti.security import *
from dharti.schemas import *
from pydantic import BaseModel

# ---------------- farmer booking agent (tool calls + final confirmation + guardrails) ----------------
# Brain: LLM tool-calling when LLM_API_KEY is set, else the offline parser in agent.py.
# Guardrails (enforced server-side, never by the model):
#  * farmer_id always comes from the login token — never from the message/LLM args.
#  * create_booking is a WRITE tool: the agent can only *draft* it. A booking row is
#    created solely by POST /api/agent/confirm with a valid HMAC token (15-min TTL)
#    bound to the exact draft + farmer + session, after re-validation.
#  * scope/injection filter, message-length cap, per-farmer rate limit, service/crop
#    allow-lists, date window (today..+90d), field-ownership, duplicate warning,
#    estimates labelled as estimates, every tool call written to agent_logs.
AGENT_SESSION_TTL = 1800
AGENT_RATE_LIMIT = 30        # messages per session window
AGENT_RATE_WINDOW = 600      # seconds
_agent_sessions: dict = {}

class AgentChatIn(BaseModel):
    message: str; session_id: str | None = None
class AgentConfirmIn(BaseModel):
    session_id: str; confirmation_token: str

def _agent_session(sid, farmer_id):
    now = time.time()
    s = _agent_sessions.get(sid) if sid else None
    if not s or s["farmer_id"] != farmer_id or now - s["touched"] > AGENT_SESSION_TTL:
        sid = secrets.token_hex(12)
        s = {"farmer_id": farmer_id, "slots": {}, "draft": None, "history": [],
             "hits": [], "touched": now}
        _agent_sessions[sid] = s
    s["touched"] = now
    return sid, s

def _agent_log(db, farmer_id, action, detail=""):
    db.add(AgentLog(farmer_id=farmer_id, action=action, detail=str(detail)[:500]))

def _agent_farmer(db, u):
    """The farmer the agent acts for — from the token only. Booking needs a linked farmer."""
    if u.role == "farmer" and u.farmer_id:
        return db.get(Farmer, u.farmer_id)
    return None

def _tool_execute(db, u, name, args):
    """Read tools execute immediately; create_booking_draft is intercepted by the caller."""
    f = _agent_farmer(db, u)
    if name == "list_my_fields":
        return {"fields": [d(x) for x in (f.fields if f else [])]}
    if name == "list_services":
        return SERVICES
    if name == "get_estimate":
        svc, qty = farmer_agent.canonical_service(args.get("service")), float(args.get("est_qty") or 0)
        if svc not in SERVICES: return {"error": "unknown service"}
        amt = bill_amount(svc, qty, (f.group_discount_pct or 0) if f else 0)
        return {"service": svc, "label": SERVICES[svc]["label"], "rate": SERVICES[svc]["rate"],
                "unit": SERVICES[svc]["unit"], "qty": qty, "estimate": amt,
                "discount_pct": (f.group_discount_pct or 0) if f else 0,
                "note": "Estimate only — final bill follows the recorded job."}
    if name == "check_availability":
        svc = farmer_agent.canonical_service(args.get("service"))
        type_map = {"tractor_rotavator": "tractor", "seed_drill": "seed_drill",
                    "harvester": "harvester", "straw_reaper": "straw_reaper"}
        ms = [m for m in db.query(Machine).all() if m.mtype == type_map.get(svc, svc)] \
             if svc in SERVICES else []
        day = args.get("date")
        busy = db.query(Booking).filter(Booking.requested_date == day, Booking.status == "scheduled").count() if day else 0
        return {"machines": [{"name": m.name, "status": m.status} for m in ms],
                "usable": sum(1 for m in ms if m.status != "breakdown"),
                "broken_down": [m.name for m in ms if m.status == "breakdown"],
                "scheduled_that_day": busy,
                "pending_queue_ahead": db.query(Booking).filter(Booking.status == "pending").count()}
    if name == "list_my_bookings":
        if not f: return {"bookings": []}
        rows = db.query(Booking).filter(Booking.farmer_id == f.id).order_by(Booking.id.desc()).limit(10).all()
        return {"bookings": [d(b, service_label=SERVICES.get(b.service, {}).get("label", b.service)) for b in rows]}
    if name == "get_my_bills":
        if not f: return {"bills": [], "outstanding": 0}
        invs = db.query(Invoice).filter(Invoice.farmer_id == f.id).order_by(Invoice.id.desc()).all()
        return {"bills": [d(i, balance=round(i.amount - i.paid, 2)) for i in invs],
                "outstanding": round(sum(i.amount - i.paid for i in invs), 2)}
    return {"error": f"unknown tool {name}"}

def _resolve_field(db, f, slots):
    """Field from slot id (ownership-checked), name/village hint, or the only saved field."""
    my = list(f.fields) if f else []
    if slots.get("field_id"):
        hit = next((x for x in my if x.id == slots["field_id"]), None)
        if hit: return hit, None
        return None, "That field isn't yours — pick one of your saved fields."
    hint = farmer_agent.normalize(slots.get("field_hint") or "")
    if hint:
        hit = next((x for x in my if hint in farmer_agent.normalize(x.name)
                    or hint in farmer_agent.normalize(x.village or "")), None)
        if hit: return hit, None
    if len(my) == 1: return my[0], None
    if slots.get("est_qty"):
        hit = next((x for x in my if abs((x.acres or 0) - slots["est_qty"]) < 0.01), None)
        if hit: return hit, None
    return None, None

def _validate_draft(db, f, slots):
    """Returns (draft, error). Pure validation — no writes."""
    if not f: return None, "Your login isn't linked to a farmer profile yet — ask the Dharti office to link it before booking."
    slots = {**slots, "service": farmer_agent.canonical_service(slots.get("service")) or slots.get("service")}
    if slots.get("service") not in SERVICES:
        return None, None  # missing, handled by clarifying questions
    crop = slots.get("crop") or "soybean"  # shown in the draft for the farmer to correct
    if crop not in ("soybean", "wheat", "other"): return None, "Crop must be soybean, wheat or other."
    try: want = date.fromisoformat(slots.get("requested_date") or "")
    except ValueError: return None, None
    if want < date.today(): return None, f"That date ({want}) is in the past — please give a future date."
    if want > date.today() + timedelta(days=farmer_agent.MAX_BOOKING_DAYS_AHEAD):
        return None, f"Bookings open up to {farmer_agent.MAX_BOOKING_DAYS_AHEAD} days ahead — please pick a nearer date."
    field, err = _resolve_field(db, f, slots)
    if err: return None, err
    qty = slots.get("est_qty") or (field.acres if field else None)
    if not qty or not (0 < float(qty) <= 100):
        return None, None  # missing/invalid qty -> ask
    draft = {"farmer_id": f.id, "field_id": field.id if field else None, "service": slots["service"],
             "crop": crop, "source": "agent", "requested_date": want.isoformat(),
             "est_qty": float(qty), "notes": f"Booked via Dharti agent (field {field.name if field else '—'})"}
    dup = db.query(Booking).filter(Booking.farmer_id == f.id, Booking.service == draft["service"],
            Booking.requested_date == draft["requested_date"], Booking.status.in_(["pending", "scheduled", "confirmed"])).first()
    draft["duplicate_warning"] = (f"You already have booking #{dup.id} for this machine on this date."
                                  if dup else "")
    return draft, None

def _book_from_draft(db, f, s):
    """Re-validate a draft against fresh DB state, then write the booking. Returns (booking, error)."""
    draft = {k: v for k, v in s["draft"].items() if not k.startswith("_")}
    fresh, err = _validate_draft(db, f, {**draft, "field_id": draft.get("field_id")})
    if err or not fresh: return None, err or "Booking details are no longer valid — please redraft"
    b = Booking(**{k: fresh[k] for k in ("farmer_id","field_id","service","crop","source","requested_date","est_qty","notes")})
    db.add(b); db.commit(); db.refresh(b)
    _agent_log(db, f.id, "confirmed", f"booking #{b.id}"); db.commit()
    s["draft"] = None; s["slots"] = {}
    return b, None

@router.post("/api/agent/chat")
def agent_chat(body: AgentChatIn, u: User = Depends(require_user)):
    if u.role not in ("farmer", "owner", "manager", "staff"):
        raise HTTPException(403, "Only farmers can use the booking agent")
    db = Session()
    try:
        f = _agent_farmer(db, u)
        sid, s = _agent_session(body.session_id, f.id if f else 0)
        now = time.time(); s["hits"] = [t for t in s["hits"] if now - t < AGENT_RATE_WINDOW]
        if len(s["hits"]) >= AGENT_RATE_LIMIT:
            raise HTTPException(429, "Too many messages — please wait a few minutes")
        s["hits"].append(now); s["history"].append({"role": "user", "content": body.message})
        lang = farmer_agent.detect_language(body.message)
        def reply(text, **kw):
            s["history"].append({"role": "assistant", "content": text})
            return {"session_id": sid, "reply": text, "state": kw.get("state", "idle"),
                    "intent": kw.get("intent", ""), "slots": s["slots"], "missing": kw.get("missing", []),
                    "tool_calls": kw.get("tool_calls", []), "draft": kw.get("draft"),
                    "confirmation_token": kw.get("confirmation_token"), "language": lang}
        blocked = farmer_agent.guardrail_check(body.message)
        if blocked:
            _agent_log(db, f.id if f else None, "blocked", blocked); db.commit()
            return reply("🛡️ " + blocked, state="blocked")
        # --- final-confirmation gate: an explicit yes (or the Confirm button) books,
        #     but only after the draft was shown and is re-validated in _book_from_draft ---
        if s["draft"] and farmer_agent.is_confirm(body.message):
            if time.time() > s.get("draft_exp", 0):
                s["draft"] = None
                return reply("That draft expired (15 minutes) — please tell me the machine and date again and I'll prepare a fresh one.")
            b, err2 = _book_from_draft(db, f, s)
            if err2: return reply(err2, intent="create_booking_draft")
            return reply(f"✅ Booking #{b.id} confirmed — {SERVICES[b.service]['label']} on {b.requested_date}. "
                         "It joins the fair first-come-first-served queue. " + hindi_booking(f, b.service, b.requested_date, b.est_qty),
                         intent="create_booking_draft", tool_calls=[{"name": "create_booking", "args": {"booking_id": b.id}, "result": {"booking_id": b.id}}])
        if s["draft"] and farmer_agent.is_cancel(body.message):
            _agent_log(db, f.id, "cancelled", str(s["draft"])); db.commit()
            s["draft"] = None; s["slots"] = {}
            return reply("Draft cancelled — nothing was booked. Tell me if you'd like a different machine or date.")

        # --- brain: LLM tool-calls if configured, else deterministic parser ---
        tool_calls = []
        llm_key, llm_model = os.environ.get("LLM_API_KEY"), os.environ.get("LLM_MODEL", "gpt-4o-mini")
        if llm_key:
            got = farmer_agent.llm_tool_calls(body.message, s["history"][:-1],
                            api_key=llm_key, model=llm_model,
                            base_url=os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1"), today=date.today())
            if got: tool_calls = got
        today = date.today()
        parsed = farmer_agent.extract_slots(body.message, today)
        intent = farmer_agent.detect_intent(body.message, {**s["slots"], **parsed})
        if not tool_calls:  # deterministic route mirrors the same tool names
            tool_calls = [{"name": intent, "args": parsed}] if intent not in ("help", "greeting") else []

        executed, draft_out, token = [], None, None
        wants_booking = intent == "create_booking_draft" or any(c["name"] in farmer_agent.WRITE_TOOLS for c in tool_calls)
        for c in tool_calls:
            name, args = c["name"], c.get("args") or {}
            if name in farmer_agent.WRITE_TOOLS:
                for k, v in args.items():  # LLM args are hints only — re-validated below
                    if v not in (None, ""): s["slots"][k] = v
                wants_booking = True; continue
            if name not in ("list_my_fields", "list_services", "get_estimate", "check_availability",
                            "list_my_bookings", "get_my_bills", "create_booking_draft"):
                _agent_log(db, f.id if f else None, "blocked", f"unknown tool {name}"); db.commit()
                return reply(f"🛡️ I don't have a tool called “{name}” — I can only check your fields, rates, "
                             "availability, bookings and bills, and draft a booking for your confirmation.")
            if args.get("service"):
                args["service"] = farmer_agent.canonical_service(args["service"]) or args["service"]  # 'tractor' -> 'tractor_rotavator'
            if name in ("get_estimate", "check_availability") and args.get("service") not in SERVICES:
                args["service"] = parsed.get("service") or s["slots"].get("service")  # LLM omitted/invalid — fall back to parsed slots
            if name == "get_estimate" and not args.get("est_qty"):
                args["est_qty"] = parsed.get("est_qty") or s["slots"].get("est_qty")
            res = _tool_execute(db, u, name, args)
            executed.append({"name": name, "args": args, "result": res})
            _agent_log(db, f.id if f else None, name, str(args))

        if intent == "greeting" and not wants_booking:
            return reply("Namaste! 🙏 Main Dharti booking assistant hoon. Bataiye — kaun si machine, kis date ko chahiye? "
                         "Example: “Mujhe kal seed drill chahiye, 4 acre” · For rates ask “Rate kya hai?”",
                         intent="greeting", tool_calls=executed)
        if intent == "help" and not wants_booking and not executed:
            return reply("I can help you book a machine, check rates/availability, see your booking status or your bill. "
                         "Try: “Kal tractor chahiye” · “Rate kya hai?” · “Meri booking kahan hai?” · “Mera bill kitna baki hai?”",
                         intent="help", tool_calls=executed)

        # --- read-only intents answer straight from tool results ---
        if not wants_booking and executed:
            r0 = executed[-1]["result"]; name0 = executed[-1]["name"]
            if name0 == "get_my_bills":
                txt = (f"Your outstanding balance is ₹{r0['outstanding']:,.0f} across {len(r0['bills'])} bill(s) "
                       "(no GST on machine hire). Pay by cash, UPI or after crop sale at the mandi." if lang == "en" else
                       f"आपका बकाया ₹{r0['outstanding']:,.0f} है ({len(r0['bills'])} बिल) — मशीन किराए पर कोई GST नहीं।")
            elif name0 == "list_my_bookings":
                txt = "You have no bookings yet." if not r0["bookings"] else "Your latest bookings:\n" + "\n".join(
                    f"• #{b['id']} {b['service_label']} — {b['status']} · needed {b['requested_date']}" for b in r0["bookings"][:5])
            elif name0 == "list_services":
                txt = "Our rates (operator included, no GST):\n" + "\n".join(
                    f"• {v['label']} — ₹{v['rate']:,}/{v['unit']}" for v in SERVICES.values())
            elif name0 == "get_estimate":
                txt = (f"{r0['label']} estimate: ₹{r0['estimate']:,.0f} (estimate only; final bill follows the recorded job)."
                       if "estimate" in r0 else "Which machine's rate do you want — tractor, seed drill, harvester or straw reaper?")
            else:
                txt = "Here's what I found — tell me the machine and date if you'd like to book."
            db.commit()
            return reply(txt, intent=intent, tool_calls=executed)

        # --- booking path: merge slots, resolve, validate, then DRAFT (never write) ---
        s["slots"].update({k: v for k, v in parsed.items() if v not in (None, "")})
        if not f:
            db.commit()
            return reply("Your login isn't linked to a farmer profile yet — ask the Dharti office to link it before booking.",
                         intent=intent, tool_calls=executed)
        if "field_hint" not in s["slots"]:
            for fld in f.fields:
                if farmer_agent.normalize(fld.name) in farmer_agent.normalize(body.message) or \
                   (fld.village and farmer_agent.normalize(fld.village) in farmer_agent.normalize(body.message)):
                    s["slots"]["field_hint"] = fld.name
        if len(f.fields) == 1 and not s["slots"].get("field_id"):
            s["slots"]["field_id"] = f.fields[0].id  # only saved field — no need to ask
        draft, err = _validate_draft(db, f, s["slots"])
        if err:
            db.commit(); return reply(err, intent="create_booking_draft", tool_calls=executed)
        # availability + fields as supporting tool calls on the booking path
        if s["slots"].get("service") and not any(c["name"] == "check_availability" for c in executed):
            executed.append({"name": "check_availability",
                             "args": {"service": s["slots"]["service"], "date": s["slots"].get("requested_date")},
                             "result": _tool_execute(db, u, "check_availability",
                                                     {"service": s["slots"]["service"], "date": s["slots"].get("requested_date")})})
            executed.append({"name": "list_my_fields", "args": {},
                             "result": _tool_execute(db, u, "list_my_fields", {})})
        missing = farmer_agent.missing_slots({**s["slots"], "field_id": draft["field_id"] if draft else s["slots"].get("field_id")},
                                             len(f.fields) > 1)
        if not draft and missing:
            db.commit()
            q = farmer_agent.QUESTIONS[lang][missing[0]]
            return reply(q, intent="create_booking_draft", missing=missing, tool_calls=executed)
        if not draft:
            db.commit(); return reply("Please confirm the field size in acres/bigha so I can prepare the booking.",
                                      intent="create_booking_draft", tool_calls=executed)

        est = _tool_execute(db, u, "get_estimate", {"service": draft["service"], "est_qty": draft["est_qty"]})
        draft = {**draft, "_estimate": est, "estimate": est["estimate"], "discount_pct": est["discount_pct"]}
        exp = int(time.time()) + farmer_agent.DRAFT_TTL_SECONDS
        token = farmer_agent.make_confirmation_token(AUTH_SECRET, sid, draft, exp)
        s["draft"], s["draft_exp"] = draft, exp
        _agent_log(db, f.id, "draft_created", f"{draft['service']} {draft['requested_date']} {draft['est_qty']}")
        db.commit()
        fld = next((x for x in f.fields if x.id == draft["field_id"]), None)
        warn = f"\n⚠️ {draft['duplicate_warning']}" if draft["duplicate_warning"] else ""
        txt = (f"Please check this booking draft:\n• {SERVICES[draft['service']]['label']} for {draft['crop']}\n"
               f"• Field: {fld.name if fld else '—'} ({draft['est_qty']:g} acres) · Date: {draft['requested_date']}\n"
               f"• Estimated cost: ₹{est['estimate']:,.0f} ({est['qty']:g} {est['unit']} × ₹{est['rate']:,}"
               f"{f' −{est['discount_pct']:g}% group discount' if est['discount_pct'] else ''}) — estimate only{warn}\n"
               "Nothing is booked yet. Tap “Confirm booking” to book, or “Cancel”.")
        return reply(txt, intent="create_booking_draft", state="awaiting_confirmation",
                     tool_calls=executed, draft={k: v for k, v in draft.items() if not k.startswith("_")},
                     confirmation_token=token)
    finally:
        db.close()

@router.post("/api/agent/confirm")
def agent_confirm(body: AgentConfirmIn, u: User = Depends(require_user)):
    """The ONLY write path: valid final-confirmation token -> re-validate -> create booking."""
    db = Session()
    try:
        f = _agent_farmer(db, u)
        s = _agent_sessions.get(body.session_id)
        if not f or not s or s["farmer_id"] != f.id or not s.get("draft"):
            raise HTTPException(409, "No active booking draft — please describe your booking again")
        draft = {k: v for k, v in s["draft"].items() if not k.startswith("_")}
        if not farmer_agent.verify_confirmation_token(AUTH_SECRET, body.session_id, s["draft"],
                                                      body.confirmation_token, int(time.time())):
            _agent_log(db, f.id, "blocked", "invalid/expired confirmation token"); db.commit()
            raise HTTPException(403, "Confirmation expired or draft changed — please confirm the latest draft")
        if time.time() > s.get("draft_exp", 0):
            raise HTTPException(403, "Confirmation expired — please describe your booking again")
        b, err = _book_from_draft(db, f, s)
        if err:
            raise HTTPException(400, err)
        return {**d(b), "hindi_sms": hindi_booking(f, b.service, b.requested_date, b.est_qty),
                "message": f"Booking #{b.id} confirmed ✓ — it joins the fair queue."}
    finally:
        db.close()

@router.post("/api/agent/cancel-draft")
def agent_cancel_draft(body: AgentConfirmIn, u: User = Depends(require_user)):
    db = Session()
    try:
        f = _agent_farmer(db, u); s = _agent_sessions.get(body.session_id)
        if s and f and s["farmer_id"] == f.id:
            _agent_log(db, f.id, "cancelled", str(s.get("draft"))); db.commit()
            s["draft"] = None; s["slots"] = {}
        return {"ok": True, "message": "Draft cancelled — nothing was booked."}
    finally:
        db.close()

# ---------------- voice layer (Sarvam STT/TTS around the same chat agent) ----------------
MAX_VOICE_BYTES = 5_000_000  # ~30s clip cap enforced by Sarvam REST anyway
VOICE_LANGS = {"auto", "hi-IN", "mr-IN", "gu-IN", "ta-IN", "bn-IN", "te-IN", "en-IN"}

@router.post("/api/agent/voice/transcribe")
async def agent_voice_transcribe(request: Request, language_code: str = "auto",
                                 u: User = Depends(require_user)):
    """Raw mic clip body (Content-Type: audio/*) -> Sarvam Saaras transcript, fed into /api/agent/chat by the UI."""
    if u.role not in ("farmer", "owner", "manager", "staff"):
        raise HTTPException(403, "Only farmers can use the booking agent")
    audio = await request.body()
    if not audio: raise HTTPException(400, "Empty recording — please tap the mic and speak again")
    if len(audio) > MAX_VOICE_BYTES: raise HTTPException(400, "Recording too long — keep it under 30 seconds")
    lang = language_code if language_code in VOICE_LANGS else "auto"
    ctype = (request.headers.get("content-type") or "audio/webm").split(";")[0].strip()
    ext = "wav" if "wav" in ctype else "mp4" if "mp4" in ctype else "webm"
    try:
        res = sarvam_voice.transcribe(audio, f"voice.{ext}", ctype, lang)
    except sarvam_voice.VoiceUnavailable as e:
        raise HTTPException(503, str(e))
    db = Session()
    try:
        f = _agent_farmer(db, u); _agent_log(db, f.id if f else None, "voice_transcribe", res.get("language_code"))
        db.commit()
    finally: db.close()
    return {"transcript": (res.get("transcript") or "").strip(),
            "language_code": res.get("language_code") or lang}

class SpeakIn(BaseModel):
    text: str; language_code: str = "hi-IN"

@router.websocket("/api/agent/voice/stream")
async def agent_voice_stream(ws: WebSocket):
    """Realtime hands-free line: browser PCM16 -> Sarvam Saaras (streaming) -> agent -> reply text.
    The browser then speaks the reply via /speak (auto-play). Auth: ?token=<login token> (WS can't set headers)."""
    db = Session()
    try:
        u = user_from_token(db, ws.query_params.get("token", ""))
        me = SimpleNamespace(id=u.id, name=u.name, email=u.email, role=u.role,
                             operator_id=u.operator_id, farmer_id=u.farmer_id) if u else None
    finally:
        db.close()
    if not me or me.role not in ("farmer", "owner", "manager", "staff"):
        await ws.close(code=1008); return
    await ws.accept()
    lang = ws.query_params.get("lang", "auto")
    lang = lang if lang in VOICE_LANGS else "auto"
    sid = ws.query_params.get("session_id") or None
    try:
        sarvam = await ws_connect(sarvam_voice.realtime_stt_url(lang),
                                  additional_headers={"api-subscription-key": sarvam_voice.api_key()},
                                  open_timeout=20, ping_interval=None)
    except Exception as e:
        await ws.send_json({"type": "error", "message": f"Realtime voice unavailable: {e}"})
        await ws.close(code=1011); return
    await ws.send_json({"type": "ready", "language_code": lang})

    async def pump_in():  # browser PCM frames -> Sarvam audio_input events
        while True:
            data = await ws.receive_bytes()
            await sarvam.send(json.dumps({"event": "audio_input",
                                          "audio": base64.b64encode(data).decode()}))

    async def pump_out():  # Sarvam events -> client; finals run the agent
        nonlocal sid
        async for raw in sarvam:
            try: ev = json.loads(raw)
            except Exception: continue
            kind, text = ev.get("event"), (ev.get("text") or "").strip()
            if kind == "transcript.partial" and text:
                await ws.send_json({"type": "partial", "text": text})
            elif kind == "transcript.final" and text:
                await ws.send_json({"type": "final", "text": text,
                                    "language_code": ev.get("language") or ""})
                try:
                    r = await asyncio.to_thread(agent_chat, AgentChatIn(message=text, session_id=sid), me)
                except Exception as e:
                    await ws.send_json({"type": "error", "message": f"Agent error: {e}"}); continue
                sid = r.get("session_id") or sid
                await ws.send_json({"type": "reply", "session_id": sid, "reply": r["reply"],
                                    "state": r["state"], "language": r.get("language"),
                                    "draft": r.get("draft"), "confirmation_token": r.get("confirmation_token"),
                                    "tool_calls": r.get("tool_calls", [])})

    tasks = [asyncio.create_task(pump_in()), asyncio.create_task(pump_out())]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    except Exception:
        pass
    finally:
        for t in tasks: t.cancel()
        try: await sarvam.close()
        except Exception: pass
        try: await ws.close()
        except Exception: pass

# ---------------- Sarvam voice-agent tools (server-to-server, secret-guarded) ----------------
# The hosted Sarvam agent calls these over HTTPS with header X-Tool-Secret
# (== DHARTI_TOOL_SECRET) and the logged-in farmer's id as an agent variable.
# Booking still needs the spoken-confirmation round trip: create_booking_draft
# only stores a draft + returns a confirmation token; confirm_booking books it.
class SarvamToolIn(BaseModel):
    farmer_id: int | None = None; service: str | None = None; requested_date: str | None = None
    crop: str | None = None; field_id: int | None = None; est_qty: float | None = None
    draft_id: str | None = None; confirmation_token: str | None = None; notes: str = ""

def _sarvam_tool_auth(request: Request):
    secret = os.environ.get("DHARTI_TOOL_SECRET", "")
    if not secret:
        raise HTTPException(503, "DHARTI_TOOL_SECRET is not configured on the server")
    import hmac as _hmac
    if not _hmac.compare_digest(request.headers.get("x-tool-secret", ""), secret):
        raise HTTPException(401, "bad tool secret")

@router.post("/api/agent/sarvam/tools/{tool}")
def sarvam_tool(tool: str, body: SarvamToolIn, request: Request):
    _sarvam_tool_auth(request)
    db = Session()
    try:
        f = db.get(Farmer, body.farmer_id) if body.farmer_id else None
        me = SimpleNamespace(id=0, name=f.name if f else "", email="", role="farmer",
                             operator_id=None, farmer_id=f.id if f else None)
        if tool in ("list_my_fields", "list_my_bookings", "get_my_bills",
                    "create_booking_draft", "confirm_booking") and not f:
            raise HTTPException(404, "farmer not found — pass the logged-in farmer_id")
        if tool == "list_my_fields":
            return _tool_execute(db, me, "list_my_fields", {})
        if tool == "list_services":
            return {"services": SERVICES}
        if tool == "get_estimate":
            return _tool_execute(db, me, "get_estimate",
                                 {"service": body.service, "est_qty": body.est_qty or 0})
        if tool == "check_availability":
            return _tool_execute(db, me, "check_availability",
                                 {"service": body.service, "date": body.requested_date})
        if tool == "list_my_bookings":
            return _tool_execute(db, me, "list_my_bookings", {})
        if tool == "get_my_bills":
            return _tool_execute(db, me, "get_my_bills", {})
        if tool == "create_booking_draft":
            slots = {"service": body.service, "requested_date": body.requested_date,
                     "crop": body.crop or "soybean", "field_id": body.field_id,
                     "est_qty": body.est_qty, "field_hint": ""}
            draft, err = _validate_draft(db, f, slots)
            if err: return {"error": err}
            if not draft:
                return {"error": "missing details — ask the farmer for machine, date and field size",
                        "missing": farmer_agent.missing_slots(slots, len(f.fields) > 1)}
            sid, s = _agent_session(secrets.token_hex(12), f.id)
            exp = int(time.time()) + farmer_agent.DRAFT_TTL_SECONDS
            s["draft"], s["draft_exp"] = draft, exp
            token = farmer_agent.make_confirmation_token(AUTH_SECRET, sid, draft, exp)
            _agent_log(db, f.id, "draft_created", f"sarvam:{draft['service']} {draft['requested_date']}")
            db.commit()
            est = _tool_execute(db, me, "get_estimate", {"service": draft["service"], "est_qty": draft["est_qty"]})
            fld = next((x for x in f.fields if x.id == draft["field_id"]), None)
            return {"draft": {k: v for k, v in draft.items() if not k.startswith("_")},
                    "field_name": fld.name if fld else "", "estimate": est.get("estimate"),
                    "draft_id": sid, "confirmation_token": token,
                    "instruction": "Read the draft to the farmer and ask for a clear yes before confirm_booking."}
        if tool == "confirm_booking":
            s = _agent_sessions.get(body.draft_id or "")
            if not s or s["farmer_id"] != f.id or not s.get("draft"):
                raise HTTPException(409, "no active draft — create a new draft and confirm again")
            if time.time() > s.get("draft_exp", 0):
                raise HTTPException(403, "confirmation expired — redraft please")
            if not farmer_agent.verify_confirmation_token(AUTH_SECRET, body.draft_id, s["draft"],
                                                          body.confirmation_token or "", int(time.time())):
                raise HTTPException(403, "invalid confirmation token")
            b, err = _book_from_draft(db, f, s)
            if err: raise HTTPException(400, err)
            return {"booking_id": b.id, "status": b.status, "service": b.service,
                    "requested_date": b.requested_date,
                    "message": f"Booking #{b.id} confirmed"}
        raise HTTPException(404, f"unknown tool {tool}")
    finally:
        db.close()

# Hosted Sarvam voice agent (configured via MCP): SDK config + signed-URL proxy.
SARVAM_ORG_ID = os.environ.get("SARVAM_ORG_ID", "01a2b4c6-8300-7300-8cee-29d7fc0ecb74")
SARVAM_WORKSPACE_ID = os.environ.get("SARVAM_WORKSPACE_ID", "01a2b4c6-830a-7dae-bb2a-d1656caa1c8b")
SARVAM_APP_ID = os.environ.get("SARVAM_APP_ID", "Conversatio-ef2d1632-45ed")
SARVAM_APP_VERSION = int(os.environ.get("SARVAM_APP_VERSION", "6"))

@router.get("/api/agent/voice/agent-config")
def agent_voice_config(u: User = Depends(require_user)):
    """Public-safe Sarvam agent coordinates for the Web SDK (no secrets)."""
    return {"enabled": bool(os.environ.get("SARVAM_API_KEY")), "org_id": SARVAM_ORG_ID,
            "workspace_id": SARVAM_WORKSPACE_ID, "app_id": SARVAM_APP_ID, "version": SARVAM_APP_VERSION}

@router.get("/api/sarvam-proxy/orgs/{org_id}/workspaces/{workspace_id}/apps/{app_id}/url")
def sarvam_signed_url_proxy(org_id: str, workspace_id: str, app_id: str, request: Request,
                            version: int | None = None, u: User = Depends(require_user)):
    """SDK proxy contract: GET .../url -> {url, reference_id}. Calls Sarvam with the
    server-side key (the browser sends only our login token via customHeaders)."""
    try:
        data = sarvam_voice.signed_url(org_id, workspace_id, app_id, version or SARVAM_APP_VERSION)
    except sarvam_voice.VoiceUnavailable as e:
        raise HTTPException(502, str(e))
    return JSONResponse(data)

@router.post("/api/agent/voice/speak")
def agent_voice_speak(body: SpeakIn, u: User = Depends(require_user)):
    """Agent reply text -> Sarvam Bulbul (male 'shubh') WAV audio, played by the chat UI."""
    if u.role not in ("farmer", "owner", "manager", "staff"):
        raise HTTPException(403, "Only farmers can use the booking agent")
    if len(body.text) > 1000: raise HTTPException(400, "Text too long to speak")
    lang = body.language_code if body.language_code in VOICE_LANGS and body.language_code != "auto" else "hi-IN"
    try:
        wav = sarvam_voice.speak(body.text, lang)
    except sarvam_voice.VoiceUnavailable as e:
        raise HTTPException(503, str(e))
    return Response(wav, media_type="audio/wav")
