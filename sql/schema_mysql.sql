-- Viajes Aventura - schema for MySQL / MariaDB (Sprint 2: destinations CRUD)
-- Running this script several times is safe (IF NOT EXISTS).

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

-- Minimal packages tables: they exist now so the retire/delete policy of
-- destinations is enforced by the database. They are completed in the packages milestone.
CREATE TABLE IF NOT EXISTS packages (
    id   INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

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
