# Buffered Node Event Synchronization

**Team 3 · Central Server and Information Management**  
**Status:** Proposed process.

Either door node starts synchronization when an event is queued, connectivity returns, or a scheduled retry becomes due.

```mermaid
flowchart TD
    subgraph node["Door node"]
        start((Start))
        pending{"Events pending?"}
        send["Send one event with its original ID, timestamp, and payload"]
        confirmed{"Receipt confirms this event ID?"}
        remove["Remove the confirmed event from the local queue"]
        retry["Keep the event and schedule a retry"]
        done((End))
        deferred(("End until retry"))

        start --> pending
        pending -->|No| done
        pending -->|Yes| send
        confirmed -->|Yes| remove --> pending
        confirmed -->|No| retry --> deferred
    end

    subgraph server["Central server"]
        store["Attempt an atomic insert using the unique event ID"]
        result{"Storage result?"}
        acknowledge["Return confirmation with the event ID"]
        error["Return a retryable error"]

        store --> result
        result -->|Inserted| acknowledge
        result -->|Same event already stored| acknowledge
        result -->|Temporary failure| error
    end

    send -->|Event delivered| store
    send -->|Connection failure or receipt timeout| retry
    acknowledge -->|Receipt delivered| confirmed
    error --> retry
```

If the server stores an event but its receipt is lost, the node retries with the original event ID. The server recognizes the stored event and confirms it. The node removes its local copy only after receiving the matching confirmation.

See [Access Request Processing](BPMN-Access-Request.md) for the process that produces the event.