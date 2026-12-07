-- Contrato de API del Equipo 2: cada nodo físico de puerta tiene su propia
-- identidad y token (bearer), y cada intento de acceso queda ligado al nodo
-- que lo generó (útil para auditoría y, más adelante, para enrutar comandos
-- de apertura de puerta por nodo).

USE central_server;

CREATE TABLE nodes (
    node_id     VARCHAR(64) PRIMARY KEY,
    door_id     INT UNSIGNED NOT NULL,
    token_hash  CHAR(64) NOT NULL,
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_nodes_token_hash (token_hash),
    FOREIGN KEY (door_id) REFERENCES doors(door_id)
);

ALTER TABLE access_attempts
    ADD COLUMN node_id VARCHAR(64) NULL AFTER door_id,
    ADD FOREIGN KEY (node_id) REFERENCES nodes(node_id) ON DELETE SET NULL;
