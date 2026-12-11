
import os

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

_engine = None


def get_engine():
    global _engine

    if _engine is None:

        database_url = URL.create(
            drivername="postgresql+psycopg2",
            username="agent_app",
            password=os.environ["AGENT_APP_DB_PASSWORD"],
            host="app-db",
            port=5432,
            database="shopease"
        )

        _engine = create_engine(
            database_url,
            pool_pre_ping=True
        )

    return _engine


def fetch_all(sql: str, params: dict | None = None):

    with get_engine().connect() as conn:

        rows = conn.execute(
            text(sql),
            params or {}
        ).mappings().all()

        return [dict(row) for row in rows]


def fetch_one(sql: str, params: dict | None = None):

    rows = fetch_all(sql, params)

    return rows[0] if rows else None
