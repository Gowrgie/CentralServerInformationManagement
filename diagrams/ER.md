# CSIM-5 — Central Server Entity–Relationship Diagram

**Team 3 · Central Server and Information Management**  
**Status:** Proposed draft. Validation is pending until the database schema is implemented.

This model represents system users, their access permissions for the exterior and interior doors, and the central log of access attempts.

## Entity–Relationship Diagram

```mermaid
erDiagram
    ROLES ||--o{ USERS : "is assigned to"
    USERS ||--o{ DOOR_PERMISSIONS : holds
    DOORS ||--o{ DOOR_PERMISSIONS : "is referenced by"
    USERS o|--o{ ACCESS_ATTEMPTS : makes
    DOORS ||--o{ ACCESS_ATTEMPTS : "is requested in"

    ROLES {
        int role_id PK
        string name
    }

    USERS {
        int user_id PK
        int role_id FK
        string identifier UK
    }

    DOORS {
        int door_id PK
        string code UK
    }

    DOOR_PERMISSIONS {
        int user_id PK, FK
        int door_id PK, FK
    }

    ACCESS_ATTEMPTS {
        uuid event_id PK
        int user_id FK "Nullable when the user is unidentified"
        int door_id FK
        datetime occurred_at
        string access_method
        string result
    }
```

**Key notation:** `PK` = primary key · `FK` = foreign key · `UK` = unique key.

## Proposed Model Rules

- **Users and roles.** Each user belongs to one role. Door permissions are assigned individually, so users with the same role can have access to different doors.
- **Door permissions.** `DOORS` contains two records, identified by the codes `EXTERIOR` and `INTERIOR`. Each row in `DOOR_PERMISSIONS` grants one user access to one door. A user can have access to neither door, either door, or both. The composite primary key `(user_id, door_id)` prevents duplicate grants.
- **Central access log.** Each access attempt records the requested door, when the attempt occurred, the access method, and the result. The `user_id` field is nullable so the system can log a rejected attempt even when it cannot identify the user.
- **Synchronization.** The node generates an `event_id` when it records an access attempt and reuses that identifier on every retry. The server uses the primary key to recognize previously received events and prevent duplicate log entries. The `occurred_at` field preserves the original event time if the node reconnects and sends the event later.

## Acceptance Criteria

Once the central database is implemented, compare this diagram with the SQL schema. Verify all tables, columns, data types, keys, nullable fields, and relationship cardinalities. CSIM-5 is complete when the diagram accurately represents the full implemented schema.