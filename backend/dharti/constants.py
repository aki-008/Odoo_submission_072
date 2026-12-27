"""Shared constants (rates, travel buffer, bigha factor)."""
SERVICES = {
    "tractor_rotavator": {"label": "Tractor + Rotavator", "rate": 1000, "unit": "hour"},
    "seed_drill": {"label": "Seed Drill", "rate": 900, "unit": "acre"},
    "harvester": {"label": "Combine Harvester", "rate": 2000, "unit": "acre"},
    "straw_reaper": {"label": "Straw Reaper", "rate": 800, "unit": "acre"},
    "small_tools": {"label": "Small Tools", "rate": 300, "unit": "day"},
}
TRAVEL_BUFFER_MIN = 60
BIGHA_TO_ACRE = 0.27  # Madhya Pradesh bigha ~0.27 acre (district-varying, shown in UI)
