CREATE DATABASE IF NOT EXISTS central_server
    CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_cs;

USE central_server;

CREATE TABLE IF NOT EXISTS roles (
    role_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(32) NOT NULL UNIQUE
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS users (
    user_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    role_id INT UNSIGNED NOT NULL,
    identifier VARCHAR(191) NOT NULL UNIQUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT chk_users_is_active CHECK (is_active IN (0, 1)),
    CONSTRAINT fk_users_role FOREIGN KEY (role_id) REFERENCES roles (role_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS doors (
    door_id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(8) CHARACTER SET ascii COLLATE ascii_bin NOT NULL UNIQUE,
    CONSTRAINT chk_doors_code CHECK (code IN ('EXTERIOR', 'INTERIOR'))
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS door_permissions (
    user_id INT UNSIGNED NOT NULL,
    door_id INT UNSIGNED NOT NULL,
    PRIMARY KEY (user_id, door_id),
    CONSTRAINT fk_permissions_user FOREIGN KEY (user_id) REFERENCES users (user_id),
    CONSTRAINT fk_permissions_door FOREIGN KEY (door_id) REFERENCES doors (door_id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS access_attempts (
    event_id CHAR(36) CHARACTER SET ascii COLLATE ascii_bin PRIMARY KEY,
    user_id INT UNSIGNED NULL,
    door_id INT UNSIGNED NOT NULL,
    occurred_at DATETIME(3) NOT NULL,
    access_method VARCHAR(32) NOT NULL,
    result VARCHAR(32) NOT NULL,
    CONSTRAINT fk_attempts_user FOREIGN KEY (user_id) REFERENCES users (user_id),
    CONSTRAINT fk_attempts_door FOREIGN KEY (door_id) REFERENCES doors (door_id)
) ENGINE=InnoDB;

INSERT INTO roles (name) VALUES ('USER')
    ON DUPLICATE KEY UPDATE role_id = role_id;

INSERT INTO doors (code) VALUES ('EXTERIOR'), ('INTERIOR')
    ON DUPLICATE KEY UPDATE door_id = door_id;
