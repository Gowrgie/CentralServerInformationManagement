"""Valores cerrados del contrato de API (Equipo 2 <-> Equipo 3, 4 dic 2026).

Un solo lugar para estas listas, para que node_requests.py y api.py validen
exactamente lo mismo y no se desincronicen si el contrato cambia otra vez.
"""

# Los cuatro valores que el SERVIDOR puede producir al decidir una solicitud
# en vivo (CSIM-11). Los otros cinco ("door opened", "interlock blocked",
# "opening failed", "no presence", "alarm active") son resultados físicos que
# el propio nodo reporta después, solo a través de /api/v1/events/sync -- el
# servidor nunca los genera, porque el servidor no toca la puerta.
LIVE_RESULTS = ("authorized", "no permission", "not recognized", "system error")

# Lista cerrada completa de "result" aceptada en /api/v1/events/sync (acuerdo
# #3 del contrato): las cuatro de arriba más los cinco resultados físicos.
# "alarm active" se agregó a petición de Equipo 2 (EQUIPO3.md, 6 dic): antes
# su nodo reportaba la alarma del interbloqueo como "interlock blocked" sin
# distinguirla de un bloqueo normal.
SYNCED_RESULTS = LIVE_RESULTS + (
    "door opened",
    "interlock blocked",
    "opening failed",
    "no presence",
    "alarm active",
)

# accessMethod válido tanto en una solicitud en vivo como en un evento
# sincronizado (acuerdo #3).
ACCESS_METHODS = ("buttons", "GUI", "facial", "mobile")

# Los cuatro resultados FÍSICOS que únicamente un nodo puede reportar (nunca
# el servidor) -- lo que un POST .../commands/{commandId}/ack debe traer en
# "outcome" (propuesta de Equipo 4, sección 4 del contrato de Equipo 2).
PHYSICAL_RESULTS = tuple(result for result in SYNCED_RESULTS if result not in LIVE_RESULTS)
