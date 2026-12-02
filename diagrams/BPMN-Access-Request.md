# Access Request Processing

**Team 3 · Central Server and Information Management**  
**Status:** Proposed process.

The process starts when a door node detects presence and the user submits an access request through the node or the mobile app. The request identifies the user, the selected door, and the access method.

```mermaid
flowchart TD
    subgraph requester["Requester · Door node or mobile app"]
        start((Start))
        submit["Submit access request for the selected door"]
        denied["Display rejection"]
        granted["Display authorization"]
        start --> submit
    end

    subgraph server["Central server"]
        validate["Look up the user and check permission for the selected door"]
        authorized{"Access authorized?"}
        reject["Record rejected attempt and return denial"]
        approve["Return grant and notify the target door node"]
        validate --> authorized
        authorized -->|No| reject
        authorized -->|Yes| approve
    end

    subgraph node["Target door node"]
        interlock["Check door states and interlock"]
        safe{"Safe to open?"}
        blocked["Keep door locked and capture the reason"]
        openDoor["Attempt opening and capture the actual outcome"]
        buffer["Queue event with its ID, door, occurrence time, and outcome"]
        deliver["Start event synchronization"]
        interlock --> safe
        safe -->|No| blocked
        safe -->|Yes| openDoor
        blocked --> buffer
        openDoor --> buffer
        buffer --> deliver
    end

    submit --> validate
    reject --> denied --> endDenied((End))
    approve --> granted
    approve --> interlock
    deliver --> endAccess((End))
```

The server records authorization denials. After a grant, the door node records the physical outcome, including an interlock block or an opening failure.

See [Buffered Node Event Synchronization](BPMN-Event-Synchronization.md) for event delivery and retry handling.