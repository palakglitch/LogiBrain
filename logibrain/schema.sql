CREATE TABLE IF NOT EXISTS users (
    user_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    phone         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS parcels (
    parcel_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_id        TEXT NOT NULL UNIQUE,
    user_id            INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    parcel_name        TEXT NOT NULL,
    courier_name       TEXT NOT NULL,
    origin             TEXT NOT NULL,
    destination        TEXT NOT NULL,
    current_status     TEXT NOT NULL,
    dispatch_date      TEXT,
    estimated_delivery TEXT,
    source             TEXT NOT NULL DEFAULT 'demo',
    last_synced        TEXT
);

CREATE TABLE IF NOT EXISTS tracking_history (
    history_id  INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_id TEXT NOT NULL REFERENCES parcels(tracking_id) ON DELETE CASCADE,
    location    TEXT NOT NULL,
    status      TEXT NOT NULL,
    timestamp   TEXT NOT NULL,
    details     TEXT
);

CREATE TABLE IF NOT EXISTS addresses (
    address_id   INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    address_type TEXT NOT NULL,
    full_address TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS delivery_schedules (
    schedule_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    tracking_id     TEXT NOT NULL REFERENCES parcels(tracking_id) ON DELETE CASCADE,
    preferred_date  TEXT NOT NULL,
    preferred_time  TEXT NOT NULL,
    schedule_status TEXT NOT NULL DEFAULT 'Confirmed',
    delivery_address TEXT
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_schedule_parcel ON delivery_schedules(tracking_id);

CREATE TABLE IF NOT EXISTS notifications (
    notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
    message         TEXT NOT NULL,
    timestamp       TEXT NOT NULL,
    is_read         INTEGER NOT NULL DEFAULT 0
);
