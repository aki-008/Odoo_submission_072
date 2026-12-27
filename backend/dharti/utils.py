"""Serialisation, billing and Hindi SMS helpers."""
from dharti.constants import SERVICES

def d(obj, **extra):
    out = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    out.update(extra)
    return out
def bill_amount(service, qty, discount_pct):
    return round(qty * SERVICES[service]["rate"] * (1 - discount_pct / 100), 2)
def hindi_booking(farmer, service, when, acres):
    return (f"नमस्ते {farmer.name} जी, आपकी बुकिंग पक्की है: {SERVICES[service]['label']}, "
            f"{when}, {acres} एकड़ खेत ({farmer.village})। धन्यवाद — धरती एग्री रेंटल्स।")
def hindi_reminder(farmer, amount, inv_id):
    return (f"नमस्ते {farmer.name} जी, बिल #{inv_id} का ₹{amount:,.0f} बकाया है। "
            f"फसल बिकने पर भुगतान करें। धन्यवाद — धरती एग्री रेंटल्स।")
def hindi_reschedule(farmer, service, when, reason):
    return (f"नमस्ते {farmer.name} जी, आपकी बुकिंग का समय बदला गया है: {SERVICES[service]['label']}, "
            f"नई तारीख़ {when}। कारण: {reason}। धन्यवाद — धरती एग्री रेंटल्स।")

