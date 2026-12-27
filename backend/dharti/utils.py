"""Serialisation, billing and Hindi SMS helpers."""
from dharti.constants import SERVICES

def d(obj, **extra):
    out = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    out.update(extra)
    return out
def bill_amount(service, qty, discount_pct):
    return round(qty * SERVICES[service]["rate"] * (1 - discount_pct / 100), 2)
_HI_MONTHS = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून",
              "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
def _hi_date(when) -> str:
    """2026-12-28 -> 28 दिसंबर 2026 (falls back to the raw value when unparseable)."""
    try:
        from datetime import date as _date
        d = _date.fromisoformat(str(when)[:10])
        return f"{d.day} {_HI_MONTHS[d.month - 1]} {d.year}"
    except Exception:
        return str(when)
def _fmt_num(v) -> str:
    """50.0 -> '50', 3.20 -> '3.2' (never leak Python float formatting into messages)."""
    try: return f"{float(v):g}"
    except (TypeError, ValueError): return str(v)
def hindi_booking(farmer, service, when, acres):
    village = (getattr(farmer, "village", "") or "").strip()
    place = f" ({village})" if village else ""
    return (f"नमस्ते {farmer.name} जी, आपकी बुकिंग पक्की है: {SERVICES[service]['label']}, "
            f"{_hi_date(when)}, {_fmt_num(acres)} एकड़ खेत{place}। धन्यवाद — धरती एग्री रेंटल्स।")
def hindi_reminder(farmer, amount, inv_id):
    return (f"नमस्ते {farmer.name} जी, बिल #{inv_id} का ₹{amount:,.0f} बकाया है। "
            f"फसल बिकने पर भुगतान करें। धन्यवाद — धरती एग्री रेंटल्स।")
def hindi_reschedule(farmer, service, when, reason):
    return (f"नमस्ते {farmer.name} जी, आपकी बुकिंग का समय बदला गया है: {SERVICES[service]['label']}, "
            f"नई तारीख़ {when}। कारण: {reason}। धन्यवाद — धरती एग्री रेंटल्स।")

