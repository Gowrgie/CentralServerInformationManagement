from . import DOOR_CODES


def find_user_by_identifier(database, identifier):
    with database.cursor() as cursor:
        cursor.execute(
            """
            SELECT u.user_id, u.identifier, u.is_active, r.name, d.code
            FROM users u
            JOIN roles r ON r.role_id = u.role_id
            LEFT JOIN door_permissions p ON p.user_id = u.user_id
            LEFT JOIN doors d ON d.door_id = p.door_id
            WHERE u.identifier = %s
            ORDER BY d.code
            """,
            (identifier,),
        )
        rows = cursor.fetchall()

    if not rows:
        return None
    user_id, identifier, is_active, role, _ = rows[0]
    return {
        "id": user_id,
        "identifier": identifier,
        "role": role,
        "is_active": bool(is_active),
        "permissions": [row[4] for row in rows if row[4] is not None],
    }


def create_user(database, identifier, *, role="USER", permissions=()):
    if not isinstance(identifier, str) or not identifier.strip() or len(identifier) > 191:
        raise ValueError("A non-empty user identifier of up to 191 characters is required.")
    if not isinstance(permissions, (list, tuple)) or any(door not in DOOR_CODES for door in permissions):
        raise ValueError("Permissions must contain only EXTERIOR or INTERIOR.")

    database.start_transaction()
    try:
        with database.cursor() as cursor:
            cursor.execute("SELECT role_id FROM roles WHERE name = %s", (role,))
            role_row = cursor.fetchone()
            if role_row is None:
                raise ValueError("Unknown user role.")

            cursor.execute(
                "INSERT INTO users (role_id, identifier) VALUES (%s, %s)",
                (role_row[0], identifier),
            )
            user_id = cursor.lastrowid
            for door in dict.fromkeys(permissions):
                cursor.execute(
                    """
                    INSERT INTO door_permissions (user_id, door_id)
                    SELECT %s, door_id FROM doors WHERE code = %s
                    """,
                    (user_id, door),
                )
                if cursor.rowcount != 1:
                    raise RuntimeError(f"Door {door} is missing from the database.")

        user = find_user_by_identifier(database, identifier)
        database.commit()
        return user
    except Exception:
        database.rollback()
        raise


def deactivate_user(database, identifier):
    with database.cursor() as cursor:
        cursor.execute(
            "UPDATE users SET is_active = FALSE WHERE identifier = %s AND is_active = TRUE",
            (identifier,),
        )
        return cursor.rowcount == 1
