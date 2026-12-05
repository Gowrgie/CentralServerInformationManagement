"""CLI de un solo uso para dar de alta el token de un nodo de puerta.

Esto lo corre alguien de Equipo 3 a mano, una vez por nodo -- el servidor en
ejecución nunca crea tokens por sí mismo (migración 006 solo le da SELECT
sobre `nodes`, a propósito). Por eso este script se conecta con una cuenta
administradora de MySQL (como `root`, la misma que aplica las migraciones),
no con `server.database.open_database()` -- esa usa la cuenta restringida
`central_server_app`, que no tiene permiso de escribir en `nodes`.

Solo se guarda en MySQL el hash SHA-256 del token; el token en texto plano se
imprime UNA sola vez y hay que dárselo al equipo del nodo por fuera del
chat/correo (ej. en persona o por un gestor de contraseñas).

Uso:
    python -m scripts.issue_node_token nodo-exterior-1 EXTERIOR
    python -m scripts.issue_node_token nodo-interior-1 INTERIOR --admin-user root
"""
import argparse
import getpass
import hashlib
import secrets
import sys

import mysql.connector


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("node_id", help="Identificador único del nodo, ej. nodo-exterior-1")
    parser.add_argument("door", choices=("EXTERIOR", "INTERIOR"))
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3306)
    parser.add_argument(
        "--admin-user",
        default="root",
        help="Cuenta de MySQL con permiso de escribir en `nodes` (default: root).",
    )
    args = parser.parse_args()

    password = getpass.getpass(f"Contraseña de '{args.admin_user}' en MySQL: ")

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    try:
        connection = mysql.connector.connect(
            host=args.host,
            port=args.port,
            user=args.admin_user,
            password=password,
            database="central_server",
        )
    except mysql.connector.Error as error:
        sys.exit(f"No se pudo conectar como '{args.admin_user}': {error}")

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO nodes (node_id, door_id, token_hash)
                SELECT %s, door_id, %s FROM doors WHERE code = %s
                """,
                (args.node_id, token_hash, args.door),
            )
            if cursor.rowcount != 1:
                connection.rollback()
                sys.exit(f"No existe la puerta {args.door} (¿aplicaste la migración 001?).")
        connection.commit()
    finally:
        connection.close()

    print(f"Nodo {args.node_id} ({args.door}) dado de alta.")
    print(f"Token (dárselo al equipo del nodo una sola vez, no guardarlo en chat/correo):\n{token}")


if __name__ == "__main__":
    main()
