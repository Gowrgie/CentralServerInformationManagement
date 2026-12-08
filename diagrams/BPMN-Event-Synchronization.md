# Buffered Node Event Synchronization

**Team 3 · Central Server and Information Management**  
**Implementation:** [Offline event synchronization](../README.md#offline-event-synchronization).

Either door node starts synchronization when an event is queued, connectivity returns, or a scheduled retry becomes due.

```mermaid
flowchart TD
    subgraph node["Door node"]
        start((Start))
        pending{"Events pending?"}
        send["Send a batch with each event's original ID, timestamp, and payload"]
        confirmed{"Receipt arrived?"}
        remove["Remove only confirmed IDs from the local queue"]
        remaining{"Events from the batch still pending?"}
        retry["Keep the event and schedule a retry"]
        done((End))
        deferred(("End until retry"))

        start --> pending
        pending -->|No| done
        pending -->|Yes| send
        confirmed -->|Yes| remove --> remaining
        remaining -->|No| pending
        remaining -->|Yes| retry
        confirmed -->|No| retry --> deferred
    end

    subgraph server["Central server"]
        store["Process the batch using each event's original ID"]
        result{"Could the server process the batch?"}
        acknowledge["Return confirmed IDs and per-event errors"]
        error["Return a batch error"]

        store --> result
        result -->|Yes| acknowledge
        result -->|No| error
    end

    send -->|Batch delivered| store
    send -->|Connection failure or receipt timeout| retry
    acknowledge -->|Receipt delivered| confirmed
    error --> retry
```

A processed batch can have zero confirmed events. For example, if every event reuses an existing ID with different data, the server returns a conflict for each event.

If the server stores a batch and its receipt is lost, the node retries with the original event IDs. The server confirms previously stored events with matching payloads. The node keeps any event without a matching confirmation.

See [Access Request Processing](BPMN-Access-Request.md) for the process that produces the event.
