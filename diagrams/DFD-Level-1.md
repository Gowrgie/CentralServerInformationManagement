# Level 1 DFD — Central Server Processes

**Status:** Proposed design.

This diagram expands process 0 from the [Level 0 context diagram](DFD-Level-0.md). **Access node** represents either Raspberry Pi. Each request identifies the target door, and the server returns its response to the client that submitted it.

```mermaid
flowchart TD
    NODE["Access node (exterior or interior)"]
    APP["Mobile app"]

    P1(["1.0 Validate access request"])
    P2(["2.0 Evaluate door permission"])
    P3(["3.0 Record live event"])
    P4(["4.0 Synchronize queued events"])

    D1[("D1. Users")]
    D2[("D2. Doors and permissions")]
    D3[("D3. Central access log")]

    NODE -->|"User identifier, door, access method"| P1
    APP -->|"User identifier, selected door, mobile method"| P1
    P1 -->|"User lookup key"| D1
    D1 -->|"User lookup result"| P1
    P1 -->|"Rejection or request error"| NODE
    P1 -->|"Rejection or request error"| APP

    P1 -->|"Validated user, requested door, requesting client"| P2
    P2 -->|"User and door lookup keys"| D2
    D2 -->|"Door and permission lookup result"| P2
    P2 -->|"Grant or denial for node request"| NODE
    P2 -->|"Grant or denial for mobile request"| APP

    NODE -->|"Live event with ID, door, time, and outcome"| P3
    P3 -->|"Access event keyed by event ID"| D3
    D3 -->|"Storage result"| P3
    P3 -->|"Event receipt or error"| NODE

    NODE -->|"Queued events with original IDs and timestamps"| P4
    P4 -->|"Access events keyed by original event ID"| D3
    D3 -->|"Storage result for each event"| P4
    P4 -->|"Confirmed and failed event IDs"| NODE
```

## Authorization and event recording

A grant means the user has permission to use the requested door. The node reports the outcome separately so the central log can record what happened at the door.

## Offline synchronization

When a node reconnects, it resends queued events with their original IDs and timestamps. A unique event ID allows the server to recognize an event it has already stored. The server confirms both newly stored and previously recorded events so the node can remove confirmed entries from its queue.

## Data stores

| Data store | Tables in the [proposed ER diagram](ER.md) |
| --- | --- |
| D1. Users | `USERS` |
| D2. Doors and permissions | `DOORS`, `DOOR_PERMISSIONS` |
| D3. Central access log | `ACCESS_ATTEMPTS` |