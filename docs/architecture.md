<img src="../frontend/public/kubepilot.svg" alt="KubePilot" width="32" height="32">

# Architecture and safety

```mermaid
flowchart LR
  UI[React dashboard] <-->|HTTP and WebSocket| API[FastAPI]
  API --> O[Agent orchestration]
  O --> S[(SQLite)]
  O --> M[Monitoring and incident detection]
  M --> K[Local Kubernetes API]
  API --> H[Prometheus history]
  H --> X[Gateway and namespace metrics exporter]
  X --> K
  O --> D[Diagnosis and expert system]
  D --> P[SWI-Prolog]
  O --> E[Search, CSP and optimization]
  O --> V[Tesseract and OpenCV]
  O --> R[Recovery and verification]
  R --> K
  R --> C[Capacity preflight]
  C -->|Read-only identity| K
```

## Data and agents

The monitoring agent uses the Kubernetes Python client to discover Deployments, Pods, Services, container requests and limits, node assignments, and events. The Metrics API provides workload usage. The isolated CPU and memory test workers expose measured process CPU and resident memory through scoped service proxies when no Kubernetes sample is available. The instrumented gateway exposes request and error counts and a cumulative latency histogram. FastAPI sends fixed, bounded range queries through a loopback-only Prometheus port forward. The exporter service account can only list pod usage in the dedicated namespace. The application stores observations and incident lifecycle events and sends a fresh snapshot over WebSockets. The frontend polls during WebSocket outages.

The incident detection agent evaluates readiness, container reasons, configured provider outages, resource thresholds, and gateway error rates. The diagnosis agent passes structured facts into fixed Prolog predicates and provides expert rule explanations. The planning agent evaluates alternate search strategies. The optimization and constraint agents operate on seeded reference and live-derived demand experiments with synthetic node capacities and prices. The visual intelligence agent preprocesses images, recognizes and redacts text, and correlates screenshot signals with infra observations. The execution and verification agents coordinate scoped recovery writes and readiness checks.

## API surfaces

| Endpoint | Purpose |
| --- | --- |
| `GET /api/snapshot`, `WS /api/events` | Current observations and streamed snapshots |
| `GET /api/metric-history` | Fixed Prometheus queries for utilization, traffic, error rate and P95 latency |
| `GET /api/impact`, `GET /api/search` | Dependency traversal and measured search |
| `GET /api/knowledge` | Fixed inference queries and explanations |
| `GET /api/optimization`, `GET /api/constraints` | Placement experiments and constraint traces |
| `GET/POST /api/recovery`, `POST /api/emergency-stop` | Replica recovery, audit, dry run, approval and stop control |
| `POST /api/recovery/capacity` | Non-mutating capacity comparison against real pod reservations, node allocatable and quota |
| `POST /api/recovery/template/preview`, `POST /api/recovery/template/apply` | Short-lived generation-pinned Deployment rollout plans and readiness verification |
| `POST /api/chaos`, `POST /api/cleanup` | Time-bounded outage and baseline restoration |
| `POST /api/vision` | Raw PNG, JPEG, or WebP screenshot analysis |
| `GET /api/reports`, `GET /api/reports.csv` | Observed JSON and CSV reports |

Full request and response documentation is available at the local FastAPI `/docs` endpoint.

## Infrastructure boundaries

The server uses the dedicated context and requires TLS on a loopback Kubernetes API. The namespace Role allows scoped reads. Scale writes are limited to payment, Redis and five experiment workers. Template patches are limited to payment and checkout, with strict identity and field checks. Writes require a healthy target identity check, expected replicas, resource version, an allowlisted transition, a resource envelope check on scale-up, and Kubernetes server-side dry run. Template plans check providers, use the version-controlled baseline, expire after two minutes, and can be applied once. The approval is bound to Deployment UID and generation. A failed rolling replacement may roll back its restart marker. Emergency stop can pause validation while rollout readiness is being observed. Use one backend worker with the SQLite database.

Experiments record cleanup intent before applying their scale change. Cleanup has bounded retries, and the emergency stop blocks initiating new mutations while preserving baseline restoration. After a manual stop or a failed check, inspect the audit log before retrying. Keep both dev services bound to localhost. Uploads are limited by size and format. OCR output is untrusted and has no connection to the write endpoints. Redaction covers recognized patterns and should be treated as best effort.


## Scheduling preflight

KubePilot counts CPU and memory requests of assigned, non-terminal Pods, including init containers and overhead, against the node’s allocatable budget. The separate observer also reads namespace ResourceQuota and LimitRange. Candidate nodes must be ready and schedulable, match node selectors and required node affinity, and tolerate the node’s scheduling taints. Rollout checks account for surge, minimum availability, and pod slots. Unsupported scheduler policies fail closed. The result is advisory until admission and scheduling; a fresh result is required immediately before an approved write.

The observer is a separate read-only credential. The actuator only has namespaced, explicitly named Deployment writes. Backend responses expose aggregate capacity, not Pod manifests from other namespaces.
