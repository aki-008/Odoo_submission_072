"""SQLAlchemy engine/session/base + light sqlite migrations."""
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
from dharti.config import DB_URL

engine = create_engine(DB_URL, connect_args={"check_same_thread": False} if DB_URL.startswith("sqlite") else {})
Base = declarative_base()
Session = sessionmaker(bind=engine)

def ensure_user_link_columns():
    """Lightweight migration for DBs created before role-linked logins existed."""
    if not DB_URL.startswith("sqlite"):
        return
    with engine.begin() as conn:
        cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(users)")}
        if "operator_id" not in cols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN operator_id INTEGER")
        if "farmer_id" not in cols:
            conn.exec_driver_sql("ALTER TABLE users ADD COLUMN farmer_id INTEGER")
        op_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(operators)")}
        if "login_email" not in op_cols:
            conn.exec_driver_sql("ALTER TABLE operators ADD COLUMN login_email VARCHAR DEFAULT ''")
        if "login_password" not in op_cols:
            conn.exec_driver_sql("ALTER TABLE operators ADD COLUMN login_password VARCHAR DEFAULT ''")
        if "is_deleted" not in op_cols:
            conn.exec_driver_sql("ALTER TABLE operators ADD COLUMN is_deleted BOOLEAN DEFAULT 0")
        if "deleted_at" not in op_cols:
            conn.exec_driver_sql("ALTER TABLE operators ADD COLUMN deleted_at DATETIME")
        job_cols = {row[1] for row in conn.exec_driver_sql("PRAGMA table_info(jobs)")}
        if "photo_data" not in job_cols:
            conn.exec_driver_sql("ALTER TABLE jobs ADD COLUMN photo_data VARCHAR DEFAULT ''")
# NOTE: ensure_user_link_columns() is called by dharti.main.create_app() AFTER create_all().

