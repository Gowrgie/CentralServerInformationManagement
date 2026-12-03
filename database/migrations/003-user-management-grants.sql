GRANT SELECT ON central_server.roles TO 'central_server_app'@'localhost';

GRANT SELECT, INSERT (role_id, identifier), UPDATE (is_active)
    ON central_server.users TO 'central_server_app'@'localhost';

GRANT SELECT, INSERT ON central_server.door_permissions
    TO 'central_server_app'@'localhost';
