"""Valores cerrados del contrato de API (Equipo 2 <-> Equipo 3, 4 dic 2026).

Un solo lugar para estas listas, para que node_requests.py y api.py validen
exactamente lo mismo y no se desincronicen si el contrato cambia otra vez.
"""

# Los cuatro valores que el SERVIDOR puede producir al decidir una solicitud
# en vivo (CSIM-11). Los otros cuatro ("door opened", "interlock blocked",
# "opening failed", "no presence") son resultados físicos que el propio nodo
# reporta después, solo a través de /api/v1/events/sync -- el servidor nunca
# los genera, porque el servidor no toca la puerta.
LIVE_RESULTS = ("authorized", "no permission", "not recognized", "system error")

# Lista cerrada completa de "result" aceptada en /api/v1/events/sync (acuerdo
# #3 del contrato): las cuatro de arriba más los cuatro resultados físicos.
SYNCED_RESULTS = LIVE_RESULTS + (
    "door opened",
    "interlock blocked",
    "opening failed",
    "no presence",
)

# accessMethod válido tanto en una solicitud en vivo como en un evento
# sincronizado (acuerdo #3).
ACCESS_METHODS = ("buttons", "GUI", "facial", "mobile")

# Los cuatro resultados FÍSICOS que únicamente un nodo puede reportar (nunca
# el servidor) -- lo que un POST .../commands/{commandId}/ack debe traer en
# "outcome" (propuesta de Equipo 4, sección 4 del contrato de Equipo 2).
PHYSICAL_RESULTS = tuple(result for result in SYNCED_RESULTS if result not in LIVE_RESULTS)
