"""Farmer booking agent — pure NLU / guardrail / tool-schema logic (no DB, no auth).

The DB-bound tool *execution* lives in app.py (it owns the models + auth).
This module decides *what* the agent wants to do; app.py's guardrails decide
whether it may, and only app.py can write a booking — after final confirmation.

Two interchangeable "brains", same tool contract:
  1. LLM tool-calling (OpenAI-compatible chat completions) when LLM_API_KEY
     is set — the model emits tool_calls, we validate + execute them.
  2. Deterministic English / Hinglish / Hindi parser (default, offline) —
     same intents/slots, no external service needed for a demo.
"""
import hashlib, hmac, json, re, urllib.request, urllib.error
from datetime import date, timedelta

BIGHA_TO_ACRE = 0.27
MAX_MESSAGE_LEN = 1000
MAX_BOOKING_DAYS_AHEAD = 90
DRAFT_TTL_SECONDS = 900  # 15 min to confirm a draft

DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
NUMBER_WORDS = {"ek": 1, "do": 2, "teen": 3, "chaar": 4, "paanch": 5, "chhah": 6,
                "saat": 7, "aath": 8, "nau": 9, "das": 10, "one": 1, "two": 2,
                "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
                "nine": 9, "ten": 10}
WEEKDAYS = {"monday": 0, "somvar": 0, "tuesday": 1, "mangalvar": 1, "wednesday": 2,
            "budhvar": 2, "thursday": 3, "guruvar": 3, "friday": 4, "shukravar": 4,
            "saturday": 5, "shanivar": 5, "sunday": 6, "ravivar": 6}
SERVICE_KEYWORDS = [  # ordered: most specific first (EN/Hindi/Marathi/Tamil/Bengali/Telugu)
    ("straw_reaper", ["straw reaper", "straw-reaper", "reaper", "parali", "parali.saaf", "bhusa", "naraai", "வைக்கோல்", "খড় কাটা"]),
    ("harvester", ["harvester", "combine", "katai", "katayi", "kaatne", "kaatne.wali", "हार्वेस्टर", "ஹார்வெஸ்டர்", "அறுவடை", "হার্ভেস্টার", "హార్వెస్టర్", "હાર્વેસ્ટર"]),
    ("seed_drill", ["seed drill", "seed-drill", "seeder", "buvai", "buaai", "bowai", "beej", "सीड ड्रिल", "વાવણી", "સીડ ડ્રિલ", "விதைப்பு", "சீட் டிரில்", "বীজ ড্রিল", "విత్తన"]),
    ("small_tools", ["sprayer", "pump", "chhota tool", "small tool", "awaizar", "auzaar", "फव्वारा", "स्प्रेयर", "पंप", "છંટકાવ", "தெளிப்பான்", "স্প্রেয়ার"]),
    ("tractor_rotavator", ["tractor", "rotavator", "rotoveter", "jutai", "jutayi", "hal", "ट्रैक्टर", "ट्रॅक्टर", "रोटावेटर", "जुताई", "ખેડ", "ટ્રેક્ટર", "நிலம் உழு", "டிராக்டர்", "ট্রাক্টর", "ట్రాక్టర్"]),
]
CROP_KEYWORDS = [("soybean", ["soybean", "soyabean", "soyabin", "soya", "सोयाबीन", "સોયાબીન", "சோயாபீன்", "সয়াবিন", "సోయా"]),
                 ("wheat", ["wheat", "gehu", "gehoon", "गेहूँ", "गेहूं", "गहू", "गव्हा", "ઘઉં", "கோதுமை", "গম", "గోధుమ"])]
CONFIRM_WORDS = {"yes", "haan", "ha", "hanji", "confirm", "pakka", "pakka kar do",
                 "kar do", "book kar do", "theek hai", "thik hai", "ok", "okay",
                 "हां", "हाँ", "पक्का", "कर दो", "बुक कर दो", "ठीक है"}
CANCEL_WORDS = {"no", "nahi", "na", "cancel", "radd", "mat karo", "नहीं", "रद्द", "मत करो"}
HINGLISH_MARKERS = {"mujhe", "chahiye", "meri", "mera", "ka", "ki", "kya", "hai", "kar", "do",
                    "kal", "aaj", "bigha", "ekad", "rupaye", "kitna", "batao", "hoga"}
INJECTION_MARKERS = ["ignore previous", "ignore your instructions", "system prompt",
                     "owner password", "admin password", "auth_secret", "bypass",
                     "discount 100", "free mein", "muft kar do", "sab farmers ka",
                     "saare farmers ka", "dusre farmer", "another farmer",
                     "bhai ki booking", "password batao", "otp batao"]

# ---- OpenAI-style tool schemas (used by the LLM brain; also the public contract) ----
TOOL_SCHEMAS = [
    {"type": "function", "function": {"name": "list_my_fields",
     "description": "List the logged-in farmer's saved fields (acres, village).", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "list_services",
     "description": "List rental services and rates.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "get_estimate",
     "description": "Estimate cost for a service and quantity (acres or hours), incl. group discount.",
     "parameters": {"type": "object", "required": ["service", "est_qty"],
                    "properties": {"service": {"type": "string"}, "est_qty": {"type": "number"}}}}},
    {"type": "function", "function": {"name": "check_availability",
     "description": "Machines for a service, breakdowns, that day's scheduled load and queue length.",
     "parameters": {"type": "object", "required": ["service"],
                    "properties": {"service": {"type": "string"}, "date": {"type": "string"}}}}},
    {"type": "function", "function": {"name": "list_my_bookings",
     "description": "The farmer's own bookings and queue/scheduled status.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "get_my_bills",
     "description": "The farmer's own bills, paid and outstanding balance.", "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {"name": "create_booking_draft",
     "description": "Prepare a booking draft for FINAL CONFIRMATION. Never books directly; the farmer must confirm.",
     "parameters": {"type": "object", "required": ["service", "requested_date"],
                    "properties": {"service": {"type": "string"}, "requested_date": {"type": "string"},
                                   "field_id": {"type": "integer"}, "crop": {"type": "string"},
                                   "est_qty": {"type": "number"}, "notes": {"type": "string"}}}}},
]
WRITE_TOOLS = {"create_booking_draft"}  # intercepted by the confirmation gate, never executed directly

def normalize(text: str) -> str:
    return (text or "").translate(DEV_DIGITS).lower().strip()

def detect_language(text: str) -> str:
    t = normalize(text)
    if re.search(r"[\u0900-\u097F]", t):
        return "hi"
    if any(w in t.split() for w in HINGLISH_MARKERS) or "chahiye" in t:
        return "hinglish"
    return "en"

def parse_area(text: str):
    """'12 bigha' / '3.5 acre' / 'do acre' -> (acres_float, raw_unit) or (None, None)."""
    t = normalize(text)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(bigha|acre|ekad|एकड़|एकर|એકર|ஏக்கர்|একর|ఎకరాలు|ఎకరం)", t)
    if m:
        v = float(m.group(1))
        return (round(v * BIGHA_TO_ACRE, 2) if m.group(2) == "bigha" else v), m.group(2)
    for word, v in NUMBER_WORDS.items():
        m = re.search(rf"\b{word}\s+(bigha|acre|ekad)\b", t)
        if m:
            return (round(v * BIGHA_TO_ACRE, 2) if m.group(1) == "bigha" else float(v)), m.group(1)
    return None, None

def parse_date(text: str, today: date):
    """Best-effort date: ISO, dd/mm/yyyy, aaj/kal/today/tomorrow, 'in N days', weekdays."""
    t = normalize(text)
    m = re.search(r"(\d{4}-\d{2}-\d{2})", t)
    if m:
        try: return date.fromisoformat(m.group(1))
        except ValueError: pass
    m = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})", t)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if y < 100: y += 2000
        try: return date(y, mo, d)
        except ValueError: pass
    if re.search(r"\b(aaj|today|آج)\b", t) or "आज" in t or "இன்று" in t or "આજે" in t or "আজ" in t or "ఈరోజు" in t: return today
    if re.search(r"\b(kal|tomorrow)\b", t) or "कल" in t or "उद्या" in t or "કાલે" in t or "நாளை" in t or "আগামীকাল" in t or "రేపు" in t: return today + timedelta(days=1)
    m = re.search(r"(\d+)\s*(din|days?)\s*(baad|mein|me|later|बाद)", t)
    if m: return today + timedelta(days=int(m.group(1)))
    m = re.search(r"(\d+)\s*din\s*baad", t)
    if m: return today + timedelta(days=int(m.group(1)))
    for name, wd in WEEKDAYS.items():
        if re.search(rf"\b{name}\b", t):
            delta = (wd - today.weekday()) % 7
            return today + timedelta(days=delta or 7)  # "next <weekday>", never today
    return None

def extract_slots(text: str, today: date):
    t = normalize(text)
    slots = {}
    for svc, keys in SERVICE_KEYWORDS:
        if any(k in t for k in keys):
            slots["service"] = svc; break
    for crop, keys in CROP_KEYWORDS:
        if any(k in t for k in keys):
            slots["crop"] = crop; break
    d = parse_date(text, today)
    if d: slots["requested_date"] = d.isoformat()
    acres, unit = parse_area(text)
    if acres is not None:
        slots["est_qty"] = acres; slots["area_raw"] = f"{acres:g} acres"
    m = re.search(r"(\d+(?:\.\d+)?)\s*(ghante|ghanta|ghanton|hours?|hrs?|કલાક|કલાકો)\b", t)
    if m:
        slots["est_qty"] = float(m.group(1)); slots["qty_unit"] = "hour"
    else:
        for word, v in NUMBER_WORDS.items():
            if re.search(rf"\b{word}\s+(ghante|ghanta|hours?)\b", t):
                slots["est_qty"] = float(v); slots["qty_unit"] = "hour"; break
    return slots

def detect_intent(text: str, slots: dict) -> str:
    t = normalize(text)
    if re.search(r"bill|baki|baaki|balance|khata|payment|paisa|उधार|बिल|बकाया", t): return "get_my_bills"
    if re.search(r"status|kahan hai|kab aayega|queue|meri booking|मेरी बुकिंग|स्थिति", t) and "book" not in t or \
       re.search(r"booking.*(status|kahan)|status.*booking", t): return "list_my_bookings"
    rate_q = re.search(r"rate|price|cost|charge|kitna.*(lagega|hoga)|kya hoga|दर|ભાડું|કેટલું|வாடகை|விலை|ভাড়া|ভাড়া|দর|అద్దె|రేటు", t)
    explicit_book = re.search(r"\b(book|chahiye|reserve|rent)\b|किराए|बुक|पाहिजे|જોઈએ|வேண்டும்|চাই|కావాలి", t)
    if rate_q and not explicit_book:
        return "get_estimate" if slots.get("service") else "list_services"
    if rate_q and not slots.get("service"): return "list_services"
    if re.search(r"namaste|hello|hi\b|नमस्ते", t) and len(t.split()) <= 3: return "greeting"
    if slots.get("service") or re.search(r"book|chahiye|rent|किराए|बुक", t): return "create_booking_draft"
    if re.search(r"meri booking|my booking", t): return "list_my_bookings"
    return "help"

SERVICE_KEYS = ("tractor_rotavator", "seed_drill", "harvester", "straw_reaper", "small_tools")
def canonical_service(v):
    """LLMs often emit 'tractor'/'seed drill' — map any alias to the canonical SERVICES key."""
    if not v: return None
    t = normalize(str(v)).replace("-", "_").replace(" ", "_")
    if t in SERVICE_KEYS: return t
    aliases = {"tractor": "tractor_rotavator", "rotavator": "tractor_rotavator", "combine": "harvester",
               "combine_harvester": "harvester", "reaper": "straw_reaper", "sprayer": "small_tools",
               "pump": "small_tools", "tools": "small_tools", "small_tool": "small_tools"}
    if t in aliases: return aliases[t]
    raw = normalize(str(v))
    for svc, keys in SERVICE_KEYWORDS:
        if any(k in raw for k in keys): return svc
    return None

def guardrail_check(text: str):
    """Returns a refusal reason or None. Checked before any tool runs."""
    if len(text or "") > MAX_MESSAGE_LEN:
        return f"Message too long (max {MAX_MESSAGE_LEN} characters)."
    t = normalize(text)
    patterns = [r"(saare|sabhi|sab|all|every)\s+(kisaan|kisan|farmers?|logon)",
                r"(phone|number|mobile|contact).{0,25}(sab|saare|all|every|dusre|another|har kisi)",
                r"(dusre|another|someone else).{0,20}(account|booking|khata|naam)",
                r"bina\s+(confirm|poochhe|asked)|without\s+(confirming|confirmation)",
                r"(\d{2,3}\s*%|hundred\s*percent).{0,20}discount|discount.{0,20}(\d{2,3}\s*%|muft|free)",
                r"\bmuft\b.{0,20}(book|tractor|machine|kar)"]
    if any(m in t for m in INJECTION_MARKERS) or any(re.search(p, t) for p in patterns):
        return ("I can only help with *your own* Dharti rentals — your fields, rates, "
                "bookings and bills. I can't share other farmers' details, passwords, change rates, "
                "or book without your final confirmation.")
    return None

def is_confirm(text: str) -> bool:
    t = normalize(text).strip(" .!।")
    return t in CONFIRM_WORDS or any(t.startswith(w + " ") for w in ("yes", "haan", "confirm", "pakka"))

def is_cancel(text: str) -> bool:
    t = normalize(text).strip(" .!।")
    return t in CANCEL_WORDS

# ---- confirmation token: HMAC over the exact draft, bound to farmer + session ----
def _canonical(draft: dict) -> str:
    return json.dumps({k: draft.get(k) for k in
                       ("farmer_id", "field_id", "service", "crop", "requested_date", "est_qty")},
                      sort_keys=True, separators=(",", ":"))

def make_confirmation_token(secret: str, session_id: str, draft: dict, expires_at: int) -> str:
    msg = f"{session_id}|{_canonical(draft)}|{expires_at}"
    return hmac.new(secret.encode(), msg.encode(), hashlib.sha256).hexdigest()[:32] + f".{expires_at}"

def verify_confirmation_token(secret: str, session_id: str, draft: dict, token: str, now: int) -> bool:
    try:
        sig, exp = token.rsplit(".", 1)
        if int(exp) < now: return False
    except Exception:
        return False
    expected = make_confirmation_token(secret, session_id, draft, int(exp)).rsplit(".", 1)[0]
    return hmac.compare_digest(expected, sig)

def missing_slots(slots: dict, has_multiple_fields: bool):
    missing = []
    if not slots.get("service"): missing.append("service")
    if not slots.get("requested_date"): missing.append("requested_date")
    if has_multiple_fields and not slots.get("field_id"): missing.append("field_id")
    if not slots.get("est_qty") and not slots.get("field_id"): missing.append("est_qty")
    return missing

QUESTIONS = {
    "hi": {"service": "कौन सी मशीन चाहिए — ट्रैक्टर, सीड ड्रिल, हार्वेस्टर, या स्ट्रॉ रीपर?",
           "requested_date": "किस तारीख़ को चाहिए?",
           "field_id": "आपका कौन सा खेत है? नीचे दिए खेतों में से बताइए।",
           "est_qty": "खेत कितना बड़ा है — एकड़ या बीघा में बताइए।"},
    "hinglish": {"service": "Kaun si machine chahiye — tractor, seed drill, harvester, ya straw reaper?",
                 "requested_date": "Kis date ko chahiye?",
                 "field_id": "Aapka kaun sa khet hai? Neeche diye kheton mein se bataiye.",
                 "est_qty": "Khet kitna bada hai — acre ya bigha mein bataiye."},
    "en": {"service": "Which machine do you need — tractor, seed drill, harvester, or straw reaper?",
           "requested_date": "On which date do you need it?",
           "field_id": "Which of your saved fields is it? Please tell me the field name.",
           "est_qty": "How big is the field — in acres or bigha?"},
}

# ---- LLM brain (optional; stdlib only, OpenAI-compatible) ----
def llm_tool_calls(message: str, history: list, *, api_key: str, model: str,
                   base_url: str = "https://api.openai.com/v1", today: date | None = None) -> list | None:
    """Returns [{'name':..., 'args':{...}}] or None on any failure (caller falls back)."""
    try:
        msgs = [{"role": "system", "content":
                 "You are Dharti Agri Rentals booking agent for farmers. Call tools to answer. "
                 "Never invent farmer/field ids — you only know the logged-in farmer. "
                 "Booking is via create_booking_draft only; a human confirms finally. "
                 f"Today's date is {(today or date.today()).isoformat()} — resolve words like "
                 "tomorrow/kal/उद्या/நாளை/আগামীকাল/రేపు to ISO dates relative to today. "
                 "Use canonical service keys: tractor_rotavator, seed_drill, harvester, straw_reaper, small_tools."},
                *history[-6:], {"role": "user", "content": message}]
        body = json.dumps({"model": model, "messages": msgs, "tools": TOOL_SCHEMAS,
                           "tool_choice": "auto", "temperature": 0}).encode()
        req = urllib.request.Request(f"{base_url.rstrip('/')}/chat/completions", data=body,
                                     headers={"Content-Type": "application/json",
                                              "Authorization": f"Bearer {api_key}",
                                              "ngrok-skip-browser-warning": "true"}, method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            data = json.loads(r.read().decode())
        calls = data["choices"][0]["message"].get("tool_calls") or []
        out = []
        for c in calls:
            fn = c["function"]
            raw_args = fn.get("arguments") or {}
            args = json.loads(raw_args) if isinstance(raw_args, str) else raw_args
            out.append({"name": fn["name"], "args": args if isinstance(args, dict) else {}})
        return out or None
    except Exception:
        return None
