# CentralServerInformationManagement

This repository provides the central MySQL schema, migrations, and Python data
access functions. The backend integrates these functions into its own services
for the Raspberry Pi nodes and the mobile application.

## Local installation

Use Python 3.10 or later and MySQL 8.0.18 or later on the same computer.
Run these PowerShell commands from the repository root.

### Set up MySQL

Sign in with the separate MySQL administrator account created during setup
(`root` by default). The client prompts for its password.

```powershell
mysql -u root -p
```

From the MySQL prompt, apply the migrations in order.

```sql
SOURCE database/migrations/001-schema.sql
SOURCE database/migrations/002-runtime-account.sql
SOURCE database/migrations/003-user-management-grants.sql
SOURCE database/migrations/004-event-sync-grants.sql
SHOW GRANTS FOR 'central_server_app'@'localhost';
SELECT @@datadir, @@ssl_ca;
EXIT
```

The second migration prints the generated application password when it first
creates the account. Save it locally for the next step. If the account already
exists and its password is unavailable, the administrator can rotate it with
`ALTER USER 'central_server_app'@'localhost' IDENTIFIED BY RANDOM PASSWORD;`.

### Verify the database connection

Use the MySQL server's CA certificate (`ca.pem` in the data directory by
default). If necessary, ask the administrator to copy the certificate to a
path the application can read.

```powershell
python -m venv .venv
$python = '.\.venv\Scripts\python.exe'
& $python -m pip install -r requirements.txt
$env:DB_SSL_CA = 'C:\path\to\ca.pem'
$dbSecret = Read-Host 'MySQL application password' -AsSecureString
$env:DB_PASSWORD = [pscredential]::new('central_server_app', $dbSecret).GetNetworkCredential().Password
& $python -m server.database
```

The check should report `central_server_app@localhost` and both door codes.
The application account can read doors and roles, create and deactivate users,
read and assign door permissions, and read and append access events. Setup and
schema changes use the administrator account.

## Backend integration

The Python data access package is `server`. The backend uses the restricted
MySQL account configured above. The local setup assumes the backend and MySQL
run on the same computer.

| Function | Data the backend sends or receives |
| --- | --- |
| `server.database.open_database()` | Opens a MySQL connection for the user management functions. |
| `server.users.create_user(database, identifier, *, role="USER", permissions=())` | Creates a user with the selected door codes and returns the user record. |
| `server.users.find_user_by_identifier(database, identifier)` | Returns the user record with `id`, `identifier`, `role`, `is_active`, and `permissions`. Returns `None` for an unknown identifier. |
| `server.users.deactivate_user(database, identifier)` | Returns whether an active user changed status and preserves the user's permissions and history. |
| `server.events.synchronize_events(events)` | Appends buffered events and returns the confirmed IDs and per-event failures. |

Valid door codes are `EXTERIOR` and `INTERIOR`. An empty permissions list grants
neither door. To make an access decision, the backend uses the user's
`is_active` flag and checks for the requested door code in `permissions`.

## Offline event synchronization

Call `synchronize_events` with a list of 1 to 100 events. Each event carries its
original UUID in `eventId`, its original UTC timestamp in `occurredAt`, the
`door` code, `accessMethod`, and `result`. Pass the database `userId` for a known
user or `None` for an unidentified user.

The result contains `confirmed` event IDs and `failed` entries with an
`eventId` and a `code`. The same UUID and payload are confirmed again while
preserving a single row. A changed payload for an existing UUID returns
`EVENT_ID_CONFLICT` and preserves the original row. Invalid batches raise
`InvalidBatch` before writes. If a MySQL error interrupts synchronization,
the backend can retry with the original event IDs.

## Database integration tests

Set the connection variables for an isolated MySQL database. The tests create
sample users and access events, then query the stored rows to verify that
replaying a batch preserves one row per event.

```powershell
& $python -m unittest discover -s tests -v
```
