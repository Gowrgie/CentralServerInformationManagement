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

Expiración de órdenes sin ack (pedido por Equipo 2, EQUIPO3.md 6 dic): si el
nodo recibe una orden y se reinicia (o se cae) antes de confirmarla, antes se
quedaba en _awaiting_ack para siempre y la app veía "authorized" sin fin. Un
hilo en segundo plano (_sweep_forever) revisa cada _SWEEP_INTERVAL_SECONDS y
descarta las que llevan más de COMMAND_ACK_TIMEOUT_SECONDS sin ack,
registrando "opening failed" como si el nodo hubiera fallado al abrir.
"""
import logging
import threading
import time
import uuid

from .database import open_database

logger = logging.getLogger(__name__)

COMMAND_ACK_TIMEOUT_SECONDS = 30
_SWEEP_INTERVAL_SECONDS = 5


class CommandQueue:
    def __init__(self):
        self._condition = threading.Condition()
        self._pending = {}       # node_id -> [command, ...] aún no entregadas
        self._awaiting_ack = {}  # commandId -> (node_id, command, delivered_at) entregada, esperando ack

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
                    self._awaiting_ack[command["commandId"]] = (node_id, command, time.monotonic())
                    return command
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return None
                self._condition.wait(timeout=remaining)

    def ack(self, node_id, command_id):
        """Quita la orden de 'esperando ack' y la regresa, o None si no existe, no es de ese
        nodo, o ya expiró (más de COMMAND_ACK_TIMEOUT_SECONDS: ver expire_stale)."""
        with self._condition:
            entry = self._awaiting_ack.pop(command_id, None)
        if entry is None or entry[0] != node_id:
            return None
        return entry[1]

    def expire_stale(self):
        """Quita y regresa (node_id, command) de las órdenes entregadas hace más de
        COMMAND_ACK_TIMEOUT_SECONDS sin ack. Llamado por el hilo en segundo plano."""
        cutoff = time.monotonic() - COMMAND_ACK_TIMEOUT_SECONDS
        expired = []
        with self._condition:
            stale_ids = [command_id for command_id, (_, _, delivered_at) in self._awaiting_ack.items()
                         if delivered_at < cutoff]
            for command_id in stale_ids:
                node_id, command, _ = self._awaiting_ack.pop(command_id)
                expired.append((node_id, command))
        return expired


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


def _sweep_forever():
    """Corre en un hilo daemon: cada _SWEEP_INTERVAL_SECONDS descarta órdenes
    entregadas y nunca confirmadas, y marca "opening failed" el intento que
    quedó pendiente (si el servidor se detiene, esto simplemente deja de
    correr -- no hay nada que recuperar al reiniciar, igual que _pending)."""
    while True:
        time.sleep(_SWEEP_INTERVAL_SECONDS)
        try:
            for _node_id, command in COMMANDS.expire_stale():
                logger.warning(
                    "Orden %s para nodo %s expiró sin ack (requestId=%s); marcando 'opening failed'",
                    command["commandId"], _node_id, command["requestId"],
                )
                update_attempt_result(command["requestId"], "opening failed")
        except Exception:
            logger.exception("Error expirando órdenes sin ack")


threading.Thread(target=_sweep_forever, daemon=True, name="command-ack-sweeper").start()
