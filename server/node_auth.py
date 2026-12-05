"""Per-node authentication for the live API (contrato de API, Equipo 2).

Cada nodo se autentica con un token Bearer. Ese token es lo que de verdad
identifica al nodo -- el header X-Node-Id y el campo "nodeId" del cuerpo de
la petición solo se comparan contra lo que dice el token (acuerdo #2 del
contrato: "El servidor saca el node_id de la credencial; X-Node-Id y nodeId
solo se comparan"); si cualquiera de los dos no coincide, se rechaza con 403.

Solo se guarda y se compara el hash SHA-256 del token -- el token en texto
plano lo genera una sola vez scripts/issue_node_token.py y se entrega al
equipo del nodo por fuera del chat/correo.
"""
import hashlib

from .database import open_database


class NodeAuthError(ValueError):
    """El token falta, es desconocido, está inactivo, o no coincide con la petición."""


def authenticate_node(authorization_header, node_id_header, door=None, payload_node_id=None):
    """Regresa la identidad autenticada del nodo, o lanza NodeAuthError.

    authorization_header: el header "Authorization" tal cual, se espera
        "Bearer <token>".
    node_id_header: el header "X-Node-Id" tal cual.
    door: si se da ("EXTERIOR" | "INTERIOR"), confirma además que el nodo del
        token está dado de alta para esa puerta específica -- un nodo no
        puede operar una puerta para la que no se le emitió token.
    payload_node_id: si se da, confirma que el "nodeId" del cuerpo de la
        petición también coincide con el nodo del token (acuerdo #2).

    Regresa {"node_id": str, "door": str}.
    """
    token = _extract_bearer(authorization_header)
    if not node_id_header:
        raise NodeAuthError("El header X-Node-Id es obligatorio.")

    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    with open_database() as database, database.cursor(dictionary=True) as cursor:
        cursor.execute(
            """
            SELECT nodes.node_id AS node_id, nodes.is_active AS is_active, doors.code AS door
            FROM nodes
            JOIN doors ON doors.door_id = nodes.door_id
            WHERE nodes.token_hash = %s
            """,
            (token_hash,),
        )
        row = cursor.fetchone()

    if row is None:
        raise NodeAuthError("Token desconocido.")
    if not row["is_active"]:
        raise NodeAuthError("El token de este nodo fue revocado.")
    if row["node_id"] != node_id_header:
        raise NodeAuthError("X-Node-Id no coincide con el nodo dueño de este token.")
    if payload_node_id is not None and row["node_id"] != payload_node_id:
        raise NodeAuthError("El nodeId del cuerpo no coincide con el nodo dueño de este token.")
    if door is not None and row["door"] != door:
        raise NodeAuthError(f"Este nodo no está dado de alta para la puerta {door}.")

    return {"node_id": row["node_id"], "door": row["door"]}


def _extract_bearer(authorization_header):
    if not authorization_header or not authorization_header.startswith("Bearer "):
        raise NodeAuthError("Falta el header Authorization o tiene un formato inválido.")
    token = authorization_header[len("Bearer "):].strip()
    if not token:
        raise NodeAuthError("Falta el header Authorization o tiene un formato inválido.")
    return token
