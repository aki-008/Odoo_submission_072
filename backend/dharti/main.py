"""Dharti Agri Rentals API — application factory + entrypoint wiring."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dharti import database, seed
import dharti.models  # noqa: F401  (register all tables on Base)
from dharti.routes import register_routes

def create_app() -> FastAPI:
    database.Base.metadata.create_all(database.engine)
    database.ensure_user_link_columns()
    app = FastAPI(title="Dharti Agri Rentals API")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    register_routes(app)

    @app.on_event("startup")
    def _startup():
        seed._startup()

    return app

app = create_app()
