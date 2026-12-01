# Level 0 DFD — Central Server Context

**Status:** Proposed design.

The central server evaluates access requests for the exterior and interior doors. Each Raspberry Pi sends requests and reports access events. The mobile app submits requests for a selected door and receives the server's decision.

```mermaid
flowchart TD
    EXT["Exterior Raspberry Pi"]
    INT["Interior Raspberry Pi"]
    APP["Mobile app"]
    SERVER(["0. Central access server"])

    EXT -->|"Access requests, live events, queued events"| SERVER
    SERVER -->|"Access decisions, request errors, event receipts"| EXT

    INT -->|"Access requests, live events, queued events"| SERVER
    SERVER -->|"Access decisions, request errors, event receipts"| INT

    APP -->|"Access request for a selected door"| SERVER
    SERVER -->|"Access decision or request error"| APP
```

See [Level 1 — Central Server Processes](DFD-Level-1.md) for the internal data flows.