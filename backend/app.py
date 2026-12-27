"""Entrypoint for `uvicorn app:app` / Vercel (`app:app`).
Implementation lives in the dharti package: dharti.main (factory), dharti/routes/*
(auth, catalog, admin, bookings, jobs, tools, maintenance, billing, agent_routes),
dharti/models.py, security.py, operations.py, seed.py, agent.py, voice.py.
"""
from dharti.main import app

__all__ = ["app"]
