-- Viajes Aventura - schema for MySQL / MariaDB
-- Running this script several times is safe (IF NOT EXISTS).

-- Users: one table, the role decides the permissions (ADMIN or CUSTOMER).
-- password_hash stores 'pbkdf2_sha256$iterations$salt$hash', never the password.
CREATE TABLE IF NOT EXISTS users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    full_name     VARCHAR(100) NOT NULL,
    email         VARCHAR(150) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role          VARCHAR(10)  NOT NULL,
    registered_at DATETIME     NOT NULL,
    CONSTRAINT uq_users_email UNIQUE (email),
    CONSTRAINT ck_users_role CHECK (role IN ('ADMIN', 'CUSTOMER'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS destinations (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100)  NOT NULL,
    country     VARCHAR(60)   NOT NULL,
    description VARCHAR(500),
    base_cost   DECIMAL(12,2) NOT NULL,
    active      TINYINT(1)    NOT NULL DEFAULT 1,
    retired_at  DATETIME NULL,
    CONSTRAINT uq_destinations_name_country UNIQUE (name, country),
    CONSTRAINT ck_destinations_base_cost CHECK (base_cost > 0),
    CONSTRAINT ck_destinations_active CHECK (active IN (0, 1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS packages (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    description VARCHAR(500)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Route of a package: its destinations in visiting order.
CREATE TABLE IF NOT EXISTS package_destinations (
    package_id     INT NOT NULL,
    destination_id INT NOT NULL,
    visit_order    INT NOT NULL,
    nights         INT NULL,
    PRIMARY KEY (package_id, destination_id),
    CONSTRAINT uq_package_visit_order UNIQUE (package_id, visit_order),
    CONSTRAINT ck_package_destinations_order CHECK (visit_order > 0),
    CONSTRAINT ck_package_destinations_nights CHECK (nights IS NULL OR nights > 0),
    CONSTRAINT fk_pd_package FOREIGN KEY (package_id) REFERENCES packages (id) ON DELETE CASCADE,
    CONSTRAINT fk_pd_destination FOREIGN KEY (destination_id) REFERENCES destinations (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- A scheduled trip of a package: its own dates, price and seats.
CREATE TABLE IF NOT EXISTS departures (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    package_id       INT           NOT NULL,
    start_date       DATE          NOT NULL,
    end_date         DATE          NOT NULL,
    price_per_person DECIMAL(12,2) NOT NULL,
    total_seats      INT           NOT NULL,
    CONSTRAINT uq_departures_package_start UNIQUE (package_id, start_date),
    CONSTRAINT ck_departures_dates CHECK (end_date >= start_date),
    CONSTRAINT ck_departures_price CHECK (price_per_person > 0),
    CONSTRAINT ck_departures_seats CHECK (total_seats > 0),
    CONSTRAINT fk_departures_package FOREIGN KEY (package_id) REFERENCES packages (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Bookings: price_per_person and total_cost are a copy of the conditions contracted on the booking date.
CREATE TABLE IF NOT EXISTS bookings (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    customer_id      INT           NOT NULL,
    departure_id     INT           NOT NULL,
    booking_date     DATE          NOT NULL,
    passenger_count  INT           NOT NULL,
    price_per_person DECIMAL(12,2) NOT NULL,
    total_cost       DECIMAL(12,2) NOT NULL,
    status           VARCHAR(10)   NOT NULL DEFAULT 'CONFIRMED',
    CONSTRAINT ck_bookings_passengers CHECK (passenger_count > 0),
    CONSTRAINT ck_bookings_price CHECK (price_per_person > 0),
    CONSTRAINT ck_bookings_total CHECK (total_cost > 0),
    CONSTRAINT ck_bookings_status CHECK (status IN ('CONFIRMED', 'CANCELLED')),
    CONSTRAINT fk_bookings_customer FOREIGN KEY (customer_id) REFERENCES users (id) ON DELETE RESTRICT,
    CONSTRAINT fk_bookings_departure FOREIGN KEY (departure_id) REFERENCES departures (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- People who travel in a booking.
CREATE TABLE IF NOT EXISTS passengers (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    booking_id  INT          NOT NULL,
    full_name   VARCHAR(100) NOT NULL,
    document_id VARCHAR(20)  NOT NULL,
    CONSTRAINT uq_passengers_booking_document UNIQUE (booking_id, document_id),
    CONSTRAINT fk_passengers_booking FOREIGN KEY (booking_id) REFERENCES bookings (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Progress of each passenger on each stage (stop) of the route. One row per passenger and stage:
-- it keeps the last status with its date and the administrator who registered it.
-- A stage without a row is "PENDING".
CREATE TABLE IF NOT EXISTS stage_progress (
    id             INT AUTO_INCREMENT PRIMARY KEY,
    passenger_id   INT         NOT NULL,
    package_id     INT         NOT NULL,
    destination_id INT         NOT NULL,
    status         VARCHAR(12) NOT NULL,
    recorded_at    DATETIME    NOT NULL,
    recorded_by    INT         NOT NULL,
    CONSTRAINT uq_progress_passenger_stage UNIQUE (passenger_id, destination_id),
    CONSTRAINT ck_progress_status CHECK (status IN ('PENDING', 'IN_PROGRESS', 'COMPLETED')),
    CONSTRAINT fk_progress_passenger FOREIGN KEY (passenger_id) REFERENCES passengers (id) ON DELETE RESTRICT,
    CONSTRAINT fk_progress_stop FOREIGN KEY (package_id, destination_id) REFERENCES package_destinations (package_id, destination_id) ON DELETE RESTRICT,
    CONSTRAINT fk_progress_admin FOREIGN KEY (recorded_by) REFERENCES users (id) ON DELETE RESTRICT
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
