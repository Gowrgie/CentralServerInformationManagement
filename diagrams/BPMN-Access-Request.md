# Access Request Processing

**Team 3 · Central Server and Information Management**
**Status:** Implemented (`server/api.py`, `server/node_commands.py`).

The process starts when a door node detects presence and the user submits an access request through the node or the mobile app. The request identifies the user, the selected door, and the access method.

A node request already runs on the node itself, so the server's decision is enough for it to act immediately. A mobile-app request does not: the app is not the thing that opens anything, so an authorized decision only takes effect once the server separately tells the target door node to open it, over the command channel below.

```mermaid
flowchart TD
    subgraph requester["Requester · Door node or mobile app"]
        start((Start))
        submit["Submit access request for the selected door"]
        denied["Display rejection"]
        granted["Display the server's decision"]
        pollStatus["App only: poll GET /access/mobile/{requestId} for the physical outcome"]
        start --> submit
    end

    subgraph server["Central server"]
        validate["Look up the user and check permission for the selected door"]
        authorized{"Access authorized?"}
        reject["Record rejected attempt and return denial"]
        approve["Record the decision and return it to the requester"]
        fromApp{"Request came from the app, not the node itself?"}
        enqueue["Queue an open command for the door's node (server/node_commands.py)"]
        updateResult["POST .../commands/{id}/ack updates the stored result"]
        expire["Expire delivered command and store opening failed for its requestId"]
        validate --> authorized
        authorized -->|No| reject
        authorized -->|Yes| approve
        approve --> fromApp
        fromApp -->|No, the node already knows| toInterlock(("continue in the node below"))
        fromApp -->|Yes| enqueue
    end

    subgraph node["Target door node"]
        poll["GET /api/v1/nodes/{nodeId}/commands -- long-poll for a pending command"]
        interlock["Check door states and interlock"]
        safe{"Safe to open?"}
        blocked["Keep door locked and report alarm active or interlock blocked as applicable"]
        openDoor["Attempt opening and capture the actual outcome"]
        ack["App-originated only: ack the command with the outcome"]
        buffer["Queue event with its ID, door, occurrence time, and outcome"]
        deliver["Start event synchronization"]
        interlock --> safe
        safe -->|No| blocked
        safe -->|Yes| openDoor
        blocked --> buffer
        openDoor --> buffer
        buffer --> deliver
        buffer -.->|if this request came from the app| ack
    end

    submit --> validate
    reject --> denied --> endDenied((End))
    approve --> granted
    toInterlock --> interlock
    enqueue --> poll --> interlock
    poll -.->|delivered command still awaiting ACK after 30 s at periodic check| expire
    expire --> pollStatus
    ack --> updateResult --> pollStatus
    granted -.->|app only| pollStatus
    deliver --> endAccess((End))
```

The server records authorization denials. After a grant, the door node records the physical outcome, including an interlock block or an opening failure, in both cases below:

- **Node-originated request:** the node already has the decision from the server's synchronous response, so it checks the interlock and acts right away. The outcome only reaches the server later, through the normal buffered-event sync.
- **Mobile-app-originated request:** the app only gets the server's decision (`authorized` / `no permission` / ...), not a physical result. An `authorized` decision makes the server queue a command for the door's node (`server/node_commands.py`); the node picks it up with its long-poll, acts, and acks the outcome, which the server stores against the same `requestId` the app already has. The app reads the final, physical result with `GET /access/mobile/{requestId}`.

The server checks outstanding delivered commands every five seconds. If more than 30 seconds have elapsed since delivery and the command still awaits acknowledgment, the server records `opening failed`. In this case the physical outcome was unconfirmed. The app can retrieve the updated status with the original request ID.

See [Buffered Node Event Synchronization](BPMN-Event-Synchronization.md) for event delivery and retry handling, and the main [README](../README.md#http-api-contrato-v1) for every route's exact shape.
