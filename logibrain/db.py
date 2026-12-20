import sqlite3
from flask import g, current_app


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_error=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db():
    conn = get_db()
    with current_app.open_resource("schema.sql") as f:
        conn.executescript(f.read().decode("utf-8"))
    # upgrade databases created by earlier versions
    for table, column, ddl in (
        ("delivery_schedules", "delivery_address", "TEXT"),
        ("parcels", "source", "TEXT NOT NULL DEFAULT 'demo'"),
        ("parcels", "last_synced", "TEXT"),
        ("tracking_history", "details", "TEXT"),
    ):
        cols = [r["name"] for r in conn.execute(f"PRAGMA table_info({table})")]
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")
    conn.commit()


def init_app(app):
    app.teardown_appcontext(close_db)
    with app.app_context():
        init_db()  # safe to repeat: schema uses IF NOT EXISTS
