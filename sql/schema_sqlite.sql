-- Viajes Aventura - schema for SQLite
-- Running this script several times is safe (IF NOT EXISTS).

-- Users: one table, the role decides the permissions (ADMIN or CUSTOMER).
-- password_hash stores 'pbkdf2_sha256$iterations$salt$hash', never the password.
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name     TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('ADMIN', 'CUSTOMER')),
    registered_at TEXT NOT NULL
);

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

CREATE TABLE IF NOT EXISTS packages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL,
    description TEXT
);

-- Route of a package: its destinations in visiting order.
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

-- A scheduled trip of a package: its own dates, price and seats.
CREATE TABLE IF NOT EXISTS departures (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    package_id       INTEGER NOT NULL,
    start_date       TEXT    NOT NULL,
    end_date         TEXT    NOT NULL,
    price_per_person REAL    NOT NULL CHECK (price_per_person > 0),
    total_seats      INTEGER NOT NULL CHECK (total_seats > 0),
    CHECK (end_date >= start_date),
    UNIQUE (package_id, start_date),
    FOREIGN KEY (package_id) REFERENCES packages (id) ON DELETE RESTRICT
);

-- Bookings: price_per_person and total_cost are a copy of the conditions contracted on the booking date.
CREATE TABLE IF NOT EXISTS bookings (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id      INTEGER NOT NULL,
    departure_id     INTEGER NOT NULL,
    booking_date     TEXT    NOT NULL,
    passenger_count  INTEGER NOT NULL CHECK (passenger_count > 0),
    price_per_person REAL    NOT NULL CHECK (price_per_person > 0),
    total_cost       REAL    NOT NULL CHECK (total_cost > 0),
    status           TEXT    NOT NULL DEFAULT 'CONFIRMED' CHECK (status IN ('CONFIRMED', 'CANCELLED')),
    FOREIGN KEY (customer_id) REFERENCES users (id) ON DELETE RESTRICT,
    FOREIGN KEY (departure_id) REFERENCES departures (id) ON DELETE RESTRICT
);

-- People who travel in a booking.
CREATE TABLE IF NOT EXISTS passengers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id  INTEGER NOT NULL,
    full_name   TEXT    NOT NULL,
    document_id TEXT    NOT NULL,
    UNIQUE (booking_id, document_id),
    FOREIGN KEY (booking_id) REFERENCES bookings (id) ON DELETE RESTRICT
);

-- Progress of each passenger on each stage (stop) of the route. One row per passenger and stage:
-- it keeps the last status with its date and the administrator who registered it.
-- A stage without a row is "PENDING".
CREATE TABLE IF NOT EXISTS stage_progress (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    passenger_id   INTEGER NOT NULL,
    package_id     INTEGER NOT NULL,
    destination_id INTEGER NOT NULL,
    status         TEXT    NOT NULL CHECK (status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED')),
    recorded_at    TEXT    NOT NULL,
    recorded_by    INTEGER NOT NULL,
    UNIQUE (passenger_id, destination_id),
    FOREIGN KEY (passenger_id) REFERENCES passengers (id) ON DELETE RESTRICT,
    FOREIGN KEY (package_id, destination_id) REFERENCES package_destinations (package_id, destination_id) ON DELETE RESTRICT,
    FOREIGN KEY (recorded_by) REFERENCES users (id) ON DELETE RESTRICT
);
