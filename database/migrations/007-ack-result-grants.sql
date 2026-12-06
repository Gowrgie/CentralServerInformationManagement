-- El ack de una orden de apertura (POST /api/v1/nodes/{nodeId}/commands/{commandId}/ack,
-- server.node_commands.update_attempt_result) actualiza el resultado ya
-- guardado de un intento de acceso -- antes solo se otorgaba INSERT sobre
-- access_attempts, nunca UPDATE, así que el ack siempre fallaba con
-- "UPDATE command denied".
GRANT UPDATE (result) ON central_server.access_attempts TO 'central_server_app'@'localhost';
