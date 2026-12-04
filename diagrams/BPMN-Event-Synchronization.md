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
        store["Attempt an atomic insert for each event using its unique ID"]
        result{"Storage result?"}
        acknowledge["Return confirmed IDs and any event-level errors"]
        error["Return a retryable error"]

        store --> result
        result -->|Inserted| acknowledge
        result -->|Same event already stored| acknowledge
        result -->|Event-level error| acknowledge
        result -->|Temporary failure| error
    end

    send -->|Batch delivered| store
    send -->|Connection failure or receipt timeout| retry
    acknowledge -->|Receipt delivered| confirmed
    error --> retry
```

If the server stores a batch and its receipt is lost, the node retries with the original event IDs. The server confirms previously stored events with matching payloads. The node keeps any event without a matching confirmation.

See [Access Request Processing](BPMN-Access-Request.md) for the process that produces the event.
