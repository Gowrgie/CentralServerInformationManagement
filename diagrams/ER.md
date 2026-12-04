# CSIM-5 — Central Server Entity–Relationship Diagram

**Team 3 · Central Server and Information Management**  
**Implementation:** [Central database schema](../database/migrations/001-schema.sql).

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
        int_unsigned role_id PK
        varchar_32 name UK
    }

    USERS {
        int_unsigned user_id PK
        int_unsigned role_id FK
        varchar_191 identifier UK
        boolean is_active
    }

    DOORS {
        int_unsigned door_id PK
        varchar_8 code UK
    }

    DOOR_PERMISSIONS {
        int_unsigned user_id PK, FK
        int_unsigned door_id PK, FK
    }

    ACCESS_ATTEMPTS {
        char_36 event_id PK "UUID"
        int_unsigned user_id FK "Nullable when the user is unidentified"
        int_unsigned door_id FK
        datetime_3 occurred_at "UTC, with millisecond precision"
        varchar_32 access_method
        varchar_32 result
    }
```

**Key notation:** `PK` = primary key · `FK` = foreign key · `UK` = unique key.

## Model Rules

- **Users and roles.** Each user belongs to one role. The schema seeds the `USER` role. Door permissions are assigned individually, so users with the same role can have access to different doors. `is_active` is true by default and can be set to false to deactivate a user while preserving their history.
- **Door permissions.** `DOORS` contains two records, identified by the codes `EXTERIOR` and `INTERIOR`. Each row in `DOOR_PERMISSIONS` grants one user access to one door. A user can have access to neither door, either door, or both. The composite primary key `(user_id, door_id)` prevents duplicate grants.
- **Central access log.** Each access attempt records the requested door, when the attempt occurred, the access method, and the result. The `user_id` field is nullable so the system can log a rejected attempt even when it cannot identify the user.
- **Synchronization.** The node generates an `event_id` when it records an access attempt and reuses that identifier on every retry. The server uses the primary key to recognize previously received events and prevent duplicate log entries. The `occurred_at` field preserves the original event time if the node reconnects and sends the event later.
