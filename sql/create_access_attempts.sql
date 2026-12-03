-- Apply once after USERS and DOORS exist (signed INT primary keys).
-- DATETIME values in this table are UTC.
CREATE TABLE ACCESS_ATTEMPTS (
    event_id CHAR(36) PRIMARY KEY,
    user_id INT NULL,
    occurred_at DATETIME(6) NOT NULL,
    door_id INT NULL,
    requested_door_code VARCHAR(128) NOT NULL,
    access_method VARCHAR(64) NOT NULL,
    result VARCHAR(32) NOT NULL,
    FOREIGN KEY (user_id) REFERENCES USERS(user_id),
    FOREIGN KEY (door_id) REFERENCES DOORS(door_id)
) ENGINE=InnoDB;
