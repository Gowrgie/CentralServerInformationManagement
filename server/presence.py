"""Presencia (PIR) por puerta, reportada por los nodos (pedido 3.3 de Equipo 4).

En memoria y con vencimiento corto: si un nodo no ha reportado hace poco, se
asume que NO hay presencia -- falla cerrado (la app no deja pedir acceso) en
vez de quedarse con un "sí" viejo si el nodo se cayó o dejó de reportar.
"""
import threading
from datetime import datetime, timedelta, timezone

PRESENCE_TTL = timedelta(seconds=5)

_lock = threading.Lock()
_state = {}  # door -> {"present": bool, "reported_at": datetime}


def report(door, present):
    with _lock:
        _state[door] = {"present": bool(present), "reported_at": datetime.now(timezone.utc)}


def is_present(door):
    with _lock:
        entry = _state.get(door)
    if entry is None:
        return False
    if datetime.now(timezone.utc) - entry["reported_at"] > PRESENCE_TTL:
        return False
    return entry["present"]
