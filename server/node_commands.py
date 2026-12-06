"""Canal de órdenes servidor -> nodo (sección 4 del contrato, pedido por Equipo 4).

Cuando la app autoriza un acceso, el servidor NO abre la puerta -- solo
encola una orden para el nodo que atiende esa puerta. El nodo la recoge con
un long-poll (GET /api/v1/nodes/{nodeId}/commands) y confirma el resultado
físico con POST .../ack. Esto vive en memoria, igual que las sesiones de
sessions.py: no sobrevive un reinicio del servidor, lo cual basta para el
alcance del laboratorio.

Esto es una PROPUESTA de Equipo 3 sobre lo que ya traía el contrato de
Equipo 2 (sección 4, antes dejada pendiente) -- Equipo 2 todavía tiene que
implementar el lado del nodo que llama a estas dos rutas.
"""
import threading
import time
import uuid

from .database import open_database


class CommandQueue:
    def __init__(self):
        self._condition = threading.Condition()
        self._pending = {}       # node_id -> [command, ...] aún no entregadas
        self._awaiting_ack = {}  # commandId -> (node_id, command) entregada, esperando ack

    def enqueue(self, node_id, *, door, request_id, identifier, user_id):
        command = {
            "commandId": str(uuid.uuid4()),
            "type": "open",
            "door": door,
            "requestId": request_id,
            "identifier": identifier,
            "userId": user_id,
        }
        with self._condition:
            self._pending.setdefault(node_id, []).append(command)
            self._condition.notify_all()
        return command

    def wait(self, node_id, timeout):
        """Bloquea hasta `timeout` segundos esperando una orden para node_id."""
        deadline = time.monotonic() + timeout
        with self._condition:
            while True:
                queue = self._pending.get(node_id)
                if queue:
                    command = queue.pop(0)
                    self._awaiting_ack[command["commandId"]] = (node_id, command)
                    return command
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                self._condition.wait(timeout=remaining)

    def ack(self, node_id, command_id):
        """Quita la orden de 'esperando ack' y la regresa, o None si no existe o no es de ese nodo."""
        with self._condition:
            entry = self._awaiting_ack.pop(command_id, None)
        if entry is None or entry[0] != node_id:
            return None
        return entry[1]


COMMANDS = CommandQueue()


def node_for_door(door):
    """El node_id activo dado de alta para `door`, o None si ninguno lo atiende."""
    with open_database() as database, database.cursor(dictionary=True) as cursor:
        cursor.execute(
            """
            SELECT nodes.node_id AS node_id
            FROM nodes JOIN doors ON doors.door_id = nodes.door_id
            WHERE doors.code = %s AND nodes.is_active = TRUE
            LIMIT 1
            """,
            (door,),
        )
        row = cursor.fetchone()
    return row["node_id"] if row else None


def update_attempt_result(request_id, result):
    """Actualiza el resultado ya guardado de un intento, por su event_id.

    Regresa True si se actualizó una fila; False si ese requestId no existe
    (el nodo mandó un ack para algo que el servidor nunca registró).
    """
    with open_database() as database, database.cursor() as cursor:
        cursor.execute(
            "UPDATE access_attempts SET result = %s WHERE event_id = %s",
            (result, request_id),
        )
        return cursor.rowcount == 1
