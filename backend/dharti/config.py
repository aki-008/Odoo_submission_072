"""Environment loading + database URL."""
import os

def _load_dotenv():
    """Load repo .env (../.env, ./.env, backend/.env) when vars aren't already set —
    so plain `uv run uvicorn app:app --port 8000` works without --env-file.
    Real environment variables always win (Vercel sets them directly)."""
    here = os.path.dirname(os.path.abspath(__file__))  # backend/dharti/
    for path in (os.path.join(here, "..", "..", ".env"), os.path.join(here, "..", ".env"),
                 os.path.join(os.getcwd(), ".env"), os.path.join(os.path.dirname(os.getcwd()), ".env")):
        try:
            with open(path, encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line: continue
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            return
        except OSError:
            continue
_load_dotenv()

DB_URL = os.environ.get("DATABASE_URL") or (
    "sqlite:////tmp/dharti.db" if os.environ.get("VERCEL") else "sqlite:///dharti.db"
)
