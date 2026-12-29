-- =====================================================================
-- E-Ticketing System - MySQL 8 schema
-- Mirrors backend/app/models.py.
--   mysql -u root -p < database/schema.sql
-- Change the password below before running.
-- =====================================================================
CREATE DATABASE IF NOT EXISTS eticketing_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER IF NOT EXISTS 'eticket_user'@'localhost' IDENTIFIED BY 'Change@2026';
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER, REFERENCES
  ON eticketing_db.* TO 'eticket_user'@'localhost';
USE eticketing_db;

CREATE TABLE users (
  user_id        INT AUTO_INCREMENT PRIMARY KEY,
  full_name      VARCHAR(100) NOT NULL,
  email          VARCHAR(120) NOT NULL UNIQUE,
  phone          VARCHAR(15)  NOT NULL,
  password_hash  VARCHAR(255) NOT NULL,
  role           ENUM('customer','admin') NOT NULL DEFAULT 'customer',
  is_active      BOOLEAN NOT NULL DEFAULT TRUE,
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE categories (
  category_id    INT AUTO_INCREMENT PRIMARY KEY,
  name           VARCHAR(50) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE venues (
  venue_id       INT AUTO_INCREMENT PRIMARY KEY,
  name           VARCHAR(120) NOT NULL,
  address        VARCHAR(255) NOT NULL,
  city           VARCHAR(60)  NOT NULL,
  capacity       INT NOT NULL,
  CONSTRAINT chk_venue_capacity CHECK (capacity > 0)
) ENGINE=InnoDB;

CREATE TABLE events (
  event_id       INT AUTO_INCREMENT PRIMARY KEY,
  title          VARCHAR(150) NOT NULL,
  description    TEXT NOT NULL,
  category_id    INT NOT NULL,
  venue_id       INT NOT NULL,
  start_datetime DATETIME NOT NULL,
  end_datetime   DATETIME NOT NULL,
  status         ENUM('Scheduled','Cancelled','Completed') NOT NULL DEFAULT 'Scheduled',
  created_by     INT NULL,
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_event_category FOREIGN KEY (category_id) REFERENCES categories(category_id),
  CONSTRAINT fk_event_venue    FOREIGN KEY (venue_id)    REFERENCES venues(venue_id),
  CONSTRAINT fk_event_creator  FOREIGN KEY (created_by)  REFERENCES users(user_id),
  CONSTRAINT chk_event_dates   CHECK (end_datetime > start_datetime),
  INDEX idx_event_start (start_datetime)
) ENGINE=InnoDB;

CREATE TABLE ticket_types (
  ticket_type_id     INT AUTO_INCREMENT PRIMARY KEY,
  event_id           INT NOT NULL,
  name               VARCHAR(50) NOT NULL,
  price              DECIMAL(10,2) NOT NULL,
  total_quantity     INT NOT NULL,
  available_quantity INT NOT NULL,
  CONSTRAINT fk_tt_event FOREIGN KEY (event_id) REFERENCES events(event_id) ON DELETE CASCADE,
  CONSTRAINT uq_ticket_type_event_name UNIQUE (event_id, name),
  CONSTRAINT chk_ticket_price     CHECK (price >= 0),
  CONSTRAINT chk_ticket_total     CHECK (total_quantity > 0),
  CONSTRAINT chk_ticket_available CHECK (available_quantity >= 0 AND available_quantity <= total_quantity)
) ENGINE=InnoDB;

CREATE TABLE bookings (
  booking_id     INT AUTO_INCREMENT PRIMARY KEY,
  booking_ref    VARCHAR(12) NOT NULL UNIQUE,
  user_id        INT NOT NULL,
  event_id       INT NOT NULL,
  total_amount   DECIMAL(10,2) NOT NULL,
  status         ENUM('Confirmed','Cancelled') NOT NULL DEFAULT 'Confirmed',
  booked_at      DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  cancelled_at   DATETIME NULL,
  CONSTRAINT fk_booking_user  FOREIGN KEY (user_id)  REFERENCES users(user_id),
  CONSTRAINT fk_booking_event FOREIGN KEY (event_id) REFERENCES events(event_id)
) ENGINE=InnoDB;

CREATE TABLE booking_items (
  item_id        INT AUTO_INCREMENT PRIMARY KEY,
  booking_id     INT NOT NULL,
  ticket_type_id INT NOT NULL,
  quantity       INT NOT NULL,
  unit_price     DECIMAL(10,2) NOT NULL,
  CONSTRAINT fk_item_booking FOREIGN KEY (booking_id) REFERENCES bookings(booking_id) ON DELETE CASCADE,
  CONSTRAINT fk_item_type    FOREIGN KEY (ticket_type_id) REFERENCES ticket_types(ticket_type_id),
  CONSTRAINT chk_item_quantity CHECK (quantity > 0)
) ENGINE=InnoDB;

CREATE TABLE tickets (
  ticket_id      INT AUTO_INCREMENT PRIMARY KEY,
  ticket_code    VARCHAR(16) NOT NULL UNIQUE,
  booking_id     INT NOT NULL,
  ticket_type_id INT NOT NULL,
  status         ENUM('Valid','Used','Cancelled') NOT NULL DEFAULT 'Valid',
  checked_in_at  DATETIME NULL,
  CONSTRAINT fk_ticket_booking FOREIGN KEY (booking_id) REFERENCES bookings(booking_id) ON DELETE CASCADE,
  CONSTRAINT fk_ticket_type    FOREIGN KEY (ticket_type_id) REFERENCES ticket_types(ticket_type_id)
) ENGINE=InnoDB;
