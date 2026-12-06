"""CLI para dar de alta usuarios de prueba (identifier + permisos de puerta).

A diferencia de issue_node_token.py, esto SÍ se conecta con la cuenta
restringida de la aplicación (server.database.open_database(), la misma que
usa el servidor en ejecución) porque la migración 003 ya le da permiso de
INSERT en `users` y `door_permissions` -- dar de alta un usuario no es una
acción solo de administrador, a diferencia de dar de alta un nodo.

Por eso necesita las mismas variables de entorno que el propio servidor:
    DB_PASSWORD, DB_SSL_CA  (y opcionalmente DB_PORT)

Uso:
    # un usuario a la mano, con los permisos de puerta que se le den (o
    # ninguno, para un usuario sin acceso):
    python -m scripts.create_test_users 1113 EXTERIOR

    # los 4 usuarios de prueba que pidió Equipo 2 para la prueba conjunta
    # (EQUIPO3.md, 6 dic): 1111/1112 ambas puertas, 1113 solo exterior,
    # 1121 ninguna:
    python -m scripts.create_test_users --demo
"""
import argparse
import sys

from server.database import open_database
from server.users import create_user, find_user_by_identifier

DEMO_USERS = (
    ("1111", ("EXTERIOR", "INTERIOR")),
    ("1112", ("EXTERIOR", "INTERIOR")),  # "admin" en la Raspberry; aquí es solo permisos de puerta
    ("1113", ("EXTERIOR",)),
    ("1121", ()),
)


def _create_or_report(database, identifier, permissions):
    existing = find_user_by_identifier(database, identifier)
    if existing is not None:
        print(f"Ya existía {identifier} (permisos: {existing['permissions'] or 'ninguno'}); no se tocó.")
        return
    user = create_user(database, identifier, permissions=list(permissions))
    print(f"Usuario {identifier} creado (id={user['id']}, permisos: {user['permissions'] or 'ninguno'}).")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("identifier", nargs="?", help="Identificador del usuario, ej. 1111")
    parser.add_argument("doors", nargs="*", choices=(["EXTERIOR", "INTERIOR"]), metavar="door",
                         help="EXTERIOR y/o INTERIOR (vacío = sin acceso a ninguna puerta)")
    parser.add_argument("--demo", action="store_true",
                         help="Crear los 4 usuarios de prueba de la prueba conjunta con Equipo 2")
    args = parser.parse_args()

    if args.demo == bool(args.identifier):
        sys.exit("Usa --demo, o un identifier (con 0+ puertas), no ambos ni ninguno.")

    try:
        with open_database() as database:
            if args.demo:
                for identifier, permissions in DEMO_USERS:
                    _create_or_report(database, identifier, permissions)
            else:
                _create_or_report(database, args.identifier, tuple(dict.fromkeys(args.doors)))
    except RuntimeError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
