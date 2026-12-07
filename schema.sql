-- Livestock Health Record Management - database schema (SQLite)
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    farm_name     TEXT,
    phone         TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS animals (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    animal_code TEXT NOT NULL,              -- e.g. COW001
    name        TEXT NOT NULL,
    type        TEXT NOT NULL,              -- Cow, Buffalo, Goat ...
    breed       TEXT,
    age_years   REAL,
    gender      TEXT,
    farm_details TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (user_id, animal_code)
);

CREATE TABLE IF NOT EXISTS health_records (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id   INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    visit_date  TEXT NOT NULL,              -- YYYY-MM-DD
    symptoms    TEXT NOT NULL,
    treatment   TEXT,                       -- as advised by a veterinarian
    vet_name    TEXT,
    vet_phone   TEXT,
    notes       TEXT,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS vaccinations (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    animal_id    INTEGER NOT NULL REFERENCES animals(id) ON DELETE CASCADE,
    vaccine_name TEXT NOT NULL,
    given_date   TEXT NOT NULL,             -- YYYY-MM-DD
    next_due_date TEXT,                     -- as advised by a veterinarian
    vet_name     TEXT,
    vet_phone    TEXT,
    notes        TEXT,
    created_at   TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_animals_user   ON animals(user_id);
CREATE INDEX IF NOT EXISTS idx_health_animal  ON health_records(animal_id);
CREATE INDEX IF NOT EXISTS idx_vacc_animal    ON vaccinations(animal_id);
CREATE INDEX IF NOT EXISTS idx_vacc_due       ON vaccinations(next_due_date);
