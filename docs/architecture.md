# Architecture

## Layers

```mermaid
flowchart TD
    routes["api/routes<br/>HTTP, validation, limits"] --> services["services<br/>checks, accounts, second factor"]
    services --> ports["domain<br/>entities and interfaces"]
    infra["infrastructure<br/>SQL, Redis"] -. implements .-> ports
    deps["api/deps and main<br/>composition root"] -. wires .-> services
    deps -. chooses .-> infra
    routes --> ml["foresight_ml<br/>features and prediction, one package per check"]
    ml --> files[("artifacts/<br/>model files, sealed with SHA-256")]
```

- **One package per check** (`engines`, `fleet`, `tools`, `disks`, `bearings`, `anomaly`). A new check is a new
  package, a route and a page; the others do not change.
- **Services depend on interfaces** (`domain/ports.py`), so tests replace a store without patching.
- **Serving needs no training library.** PyTorch and scikit-learn are only imported by the training scripts; the
  networks run through ONNX Runtime, the trees through LightGBM.
- **A missing model is not a crash.** Its route answers "not available" in words and the rest keeps working.

## One check

```mermaid
sequenceDiagram
    participant B as Browser
    participant P as nginx
    participant A as API
    participant R as Redis
    participant M as Model
    participant D as PostgreSQL
    B->>P: POST /api/v1/bearings/check (recording)
    P->>P: per-address limit, size limit
    P->>A: least busy replica
    A->>A: host, size, token or API key
    A->>R: per-user limit
    A->>A: read the file, refuse what cannot be judged
    A->>M: features, prediction
    A->>D: keep what needs doing, never the file
    A-->>B: result and what to do next
```

## Decisions worth knowing

| Decision | Why | Cost |
|---|---|---|
| Uploaded files are read and thrown away | They can hold production data; nothing to leak later | A check cannot be re-run without the file |
| Only findings go on the to-do list | The list answers "what needs doing", not "what was looked at" | No history of healthy results |
| Gradient-boosted trees for most checks | Best or equal on tables, fast on a small machine, explainable | |
| Trees plus two small networks for engines | The networks see the shape of the last 30 flights, which averages miss | Slower to train |
| The disk model's error counts can only raise the risk | A disk with more bad sectors must never look safer | A little accuracy where the data says otherwise |
| Anomaly detection learns from the user's own healthy rows | It works on machines the project has never seen | The first rows must be healthy |
| Model files are text or ONNX with a SHA-256 | Loading one cannot run code, and a changed file is refused | |
| Short access token in memory, refresh token in an `HttpOnly` cookie | A script injected into the page cannot read the session | A reload asks the server again |
