"""CLI de un solo uso para dar de alta el token de un nodo de puerta.

Esto lo corre alguien de Equipo 3 a mano, una vez por nodo -- el servidor en
ejecución nunca crea tokens por sí mismo. Solo se guarda en MySQL el hash
SHA-256 del token; el token en texto plano se imprime UNA vez y hay que
dárselo al equipo del nodo por fuera del chat/correo (ej. en persona o por
un gestor de contraseñas).

Uso:
    python -m scripts.issue_node_token nodo-exterior-1 EXTERIOR
    python -m scripts.issue_node_token nodo-interior-1 INTERIOR
"""
import hashlib
import secrets
import sys

from server.database import open_database


def main():
    if len(sys.argv) != 3:
        sys.exit(f"Uso: {sys.argv[0]} <node_id> <EXTERIOR|INTERIOR>")
    node_id, door = sys.argv[1], sys.argv[2]

    if door not in ("EXTERIOR", "INTERIOR"):
        sys.exit("El segundo argumento debe ser EXTERIOR o INTERIOR.")

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    with open_database() as database, database.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO nodes (node_id, door_id, token_hash)
            SELECT %s, door_id, %s FROM doors WHERE code = %s
            """,
            (node_id, token_hash, door),
        )

    print(f"Nodo {node_id} ({door}) dado de alta.")
    print(f"Token (dárselo al equipo del nodo una sola vez, no guardarlo en chat/correo):\n{token}")


if __name__ == "__main__":
    main()
