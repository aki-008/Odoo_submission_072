"""Route registration."""
from dharti.routes import auth, catalog, admin, bookings, jobs, tools, maintenance, billing, agent_routes

def register_routes(app):
    for m in (auth, catalog, admin, bookings, jobs, tools, maintenance, billing, agent_routes):
        app.include_router(m.router)
