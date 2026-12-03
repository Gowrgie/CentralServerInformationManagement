CREATE USER IF NOT EXISTS 'central_server_app'@'localhost'
    IDENTIFIED BY RANDOM PASSWORD;

GRANT SELECT ON central_server.doors TO 'central_server_app'@'localhost';
