-- Cuenta aparte para el panel de administración del nodo de Equipo 2
-- (nodo-acceso/src/gui.py + src/scripts_db/servidor_central_usuarios.py), que da de alta,
-- da de baja, reactiva y cambia las puertas de los usuarios directo en nuestra base,
-- sin pasar por nuestra API (acordado con Equipo 2, EQUIPO3.md 7 dic, sección 6 de su
-- docs/CONTRATO_API.md).
--
-- Es una cuenta DISTINTA de central_server_app (la que usa este servidor en ejecución):
-- no ve nodes, access_attempts ni nada de sesiones. Mismas reglas que server/users.py --
-- alta con rol USER, baja/reactivación con is_active, nunca DELETE en users (access_attempts
-- apunta a users). La única diferencia real contra el grant de central_server_app (003) es
-- DELETE en door_permissions, para que el panel pueda desmarcar una puerta.

CREATE USER IF NOT EXISTS 'control_acceso_central'@'localhost'
    IDENTIFIED BY RANDOM PASSWORD;

GRANT SELECT ON central_server.doors TO 'control_acceso_central'@'localhost';
GRANT SELECT ON central_server.roles TO 'control_acceso_central'@'localhost';

GRANT SELECT, INSERT (role_id, identifier), UPDATE (is_active)
    ON central_server.users TO 'control_acceso_central'@'localhost';

GRANT SELECT, INSERT, DELETE ON central_server.door_permissions
    TO 'control_acceso_central'@'localhost';
