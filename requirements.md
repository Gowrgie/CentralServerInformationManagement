## Functional Requirements

- **FR-01** — The server shall create, retrieve, and deactivate user accounts while preserving their access history.
- **FR-02** — The server shall manage each user's permissions independently for the exterior and interior doors.
- **FR-03** — The server shall receive access requests from both Raspberry Pi nodes and return a decision to the requesting node.
- **FR-04** — The server shall use one central authorization function to evaluate requests from buttons, the GUI, facial recognition, and the mobile app.
- **FR-05** — The server shall record each access attempt with its event ID, user when known, timestamp, door, access method, and result.
- **FR-06** — The server shall create, validate, and close mobile sessions and reject expired sessions.
- **FR-07** — The server shall allow the mobile app to check presence at a selected door, submit an access request, and retrieve its status.
- **FR-08** — The server shall send authorized mobile opening commands to the target door node and record the physical outcome reported by that node, including `alarm active`. If a delivered command remains unacknowledged for more than 30 seconds, the server shall expire it at the next periodic check and record `opening failed` against its request ID.
- **FR-09** — The server shall receive events buffered during a network interruption and return the IDs of confirmed events and any individual failures.

## Non-Functional Requirements

- **NFR-01** — Equivalent requests shall produce the same authorization decision across all access methods using the shared vocabulary `authorized`, `no permission`, `not recognized`, and `system error`.
- **NFR-02** — Replaying an event with the same ID and payload shall preserve a single record. Reusing that ID with different data shall return `EVENT_ID_CONFLICT` and preserve the original record.
- **NFR-03** — Each synchronized event shall retain its original ID and UTC occurrence time. Each mobile request shall remain traceable to its physical outcome through its request ID.
- **NFR-04** — Protected node operations shall require a valid Bearer token and a matching `X-Node-Id`. Each live access request shall target the authenticated node's registered door.
- **NFR-05** — The deployed API shall use HTTPS, and the server shall connect to MySQL with certificate verification and a least-privilege database account.
- **NFR-06** — Both nodes shall use the agreed API contract for door codes, access methods, request identifiers, results, and errors.
- **NFR-07** — Authorization, central logging, and event synchronization shall be demonstrable with simulated node and mobile clients without physical hardware.