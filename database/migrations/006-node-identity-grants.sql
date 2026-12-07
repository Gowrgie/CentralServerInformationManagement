-- El servidor solo necesita LEER nodes para autenticar un token entrante.
-- Dar de alta un nodo (asignarle su token) es una acción de administración
-- que se hace aparte con scripts/issue_node_token.py, no algo que el
-- servidor en ejecución haga por sí mismo -- por eso no se otorga
-- INSERT/UPDATE aquí.
GRANT SELECT ON central_server.nodes TO 'central_server_app'@'localhost';
