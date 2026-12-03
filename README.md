# CentralServerInformationManagement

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
SHOW GRANTS FOR 'central_server_app'@'localhost';
SELECT @@datadir, @@ssl_ca;
EXIT
```

The second migration prints the generated application password when it first
creates the account. Save it locally for the next step. If the account already
exists and its password is unavailable, the administrator can rotate it with
`ALTER USER 'central_server_app'@'localhost' IDENTIFIED BY RANDOM PASSWORD;`.

### Verify the application connection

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
The application account starts with read access to `doors`. Setup and schema
changes use the administrator account.
