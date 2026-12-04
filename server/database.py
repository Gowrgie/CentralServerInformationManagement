import os

import mysql.connector


def open_database():
    password = os.environ.get("DB_PASSWORD")
    certificate_authority = os.environ.get("DB_SSL_CA")
    if not password or not certificate_authority:
        raise RuntimeError("Set DB_PASSWORD and DB_SSL_CA for the local MySQL application account.")

    return mysql.connector.connect(
        host="127.0.0.1",
        port=int(os.environ.get("DB_PORT", "3306")),
        user="central_server_app",
        password=password,
        database="central_server",
        ssl_ca=certificate_authority,
        ssl_verify_cert=True,
        autocommit=True,
        connection_timeout=5,
        read_timeout=10,
        write_timeout=10,
    )


def check_database():
    with open_database() as database, database.cursor() as cursor:
        cursor.execute("SELECT CURRENT_USER()")
        (account,) = cursor.fetchone()
        cursor.execute("SELECT code FROM doors ORDER BY code")
        doors = ", ".join(code for (code,) in cursor.fetchall())
    print(f"Connected as {account}. Doors: {doors}")


if __name__ == "__main__":
    check_database()
