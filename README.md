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
SOURCE database/migrations/005-node-identity.sql
SOURCE database/migrations/006-node-identity-grants.sql
SOURCE database/migrations/007-ack-result-grants.sql
SHOW GRANTS FOR 'central_server_app'@'localhost';
SELECT @@datadir, @@ssl_ca;
EXIT
```

The second migration prints the generated application password when it first
creates the account. Save it locally for the next step. If the account already
exists and its password is unavailable, the administrator can rotate it with
`ALTER USER 'central_server_app'@'localhost' IDENTIFIED BY RANDOM PASSWORD;`.
Migrations 005-007 add the `nodes` table, `access_attempts.node_id`, and the
`UPDATE` grant a command's ack needs -- all used by the HTTP API below. Give
each door node its token with an administrator account (it needs to write to
`nodes`, which the application account intentionally cannot):

```powershell
& $python -m scripts.issue_node_token nodo-exterior-1 EXTERIOR --admin-user root
```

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

`requirements.txt` also installs `fastapi`, `uvicorn`, and `httpx` -- needed to
run and test the HTTP API in the next section.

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
| `server.node_commands.COMMANDS` / `node_for_door(door)` | In-memory queue of door-open commands for a node to long-poll, and the lookup from a door code to the node registered for it. |
| `server.presence.report(door, present)` / `is_present(door)` | In-memory PIR presence per door, reported by a node and read by the app, with a 5-second expiry. |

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

## HTTP API (contrato v1)

`server.api` (FastAPI) is the network-facing layer the other teams call
directly. Run it with TLS -- a self-signed certificate is enough for the lab:

```powershell
& $python -m uvicorn server.api:app --host 0.0.0.0 --port 8443 `
    --ssl-keyfile certs/server.key --ssl-certfile certs/server.crt
```

| Route | Who calls it | What it does |
| --- | --- | --- |
| `GET /api/v1/health` | Equipo 1 / Equipo 2 | Heartbeat. |
| `POST /api/v1/access-requests` | Equipo 1 / Equipo 2 | Live access decision for a node; `requestId` is the idempotency key. |
| `POST /api/v1/events/sync` | Equipo 1 / Equipo 2 | Buffered-event batch sync, wraps `synchronize_events`. |
| `GET /api/v1/nodes/{nodeId}/commands` | Equipo 1 / Equipo 2 | Long-poll: the node asks for a pending door-open command. |
| `POST /api/v1/nodes/{nodeId}/commands/{commandId}/ack` | Equipo 1 / Equipo 2 | The node reports the physical outcome of a command. |
| `POST /api/v1/nodes/{nodeId}/presence` | Equipo 1 / Equipo 2 | The node reports its PIR state for that door. |
| `POST /auth/login` / `POST /auth/logout` | Equipo 4 | Start/end a mobile session. |
| `GET /presence` | Equipo 4 | Presence for a door, before letting the app request access (criterio C3). |
| `POST /access/mobile` | Equipo 4 | Door-aware access request from the app; accepts the app's own `requestId`. |
| `GET /access/mobile/{requestId}` | Equipo 4 | Poll the final result -- the server's decision at first, the node's physical outcome once it acks. |

Node routes (`/api/v1/*` above) require a per-node Bearer token plus
`X-Node-Id`, issued with `scripts/issue_node_token.py`. See
[`diagrams/BPMN-Access-Request.md`](diagrams/BPMN-Access-Request.md) for how
`/access/mobile` and the command channel fit into the whole access-request
flow.

## Database integration tests

Set the connection variables for an isolated MySQL database. The tests create
sample users and access events, then query the stored rows to verify that
replaying a batch preserves one row per event.

```powershell
& $python -m unittest discover -s tests -v
```


## Joint test with Team 2

Run `python -m scripts.create_test_users --demo` against the test database. Identifiers `1111` and `1112` have access to both doors, `1113` has exterior access only, and `1121` has neither permission.
