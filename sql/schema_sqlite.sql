-- Viajes Aventura - schema for SQLite (Sprint 2: destinations CRUD)
-- Running this script several times is safe (IF NOT EXISTS).

CREATE TABLE IF NOT EXISTS destinations (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL COLLATE NOCASE,
    country     TEXT    NOT NULL COLLATE NOCASE,
    description TEXT,
    base_cost   REAL    NOT NULL CHECK (base_cost > 0),
    active      INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    retired_at  TEXT,
    UNIQUE (name, country)
);

-- Minimal packages tables: they exist now so the retire/delete policy of
-- destinations is enforced by the database. They are completed in the packages milestone.
CREATE TABLE IF NOT EXISTS packages (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS package_destinations (
    package_id     INTEGER NOT NULL,
    destination_id INTEGER NOT NULL,
    visit_order    INTEGER NOT NULL CHECK (visit_order > 0),
    nights         INTEGER CHECK (nights > 0),
    PRIMARY KEY (package_id, destination_id),
    UNIQUE (package_id, visit_order),
    FOREIGN KEY (package_id) REFERENCES packages (id) ON DELETE CASCADE,
    FOREIGN KEY (destination_id) REFERENCES destinations (id) ON DELETE RESTRICT
);
