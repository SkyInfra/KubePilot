# Development status

The official GitHub repository and local checkout started empty. The live lab and experiment milestones use the supplied master prompt and Racing Orange requirements. The storefront fallback keeps the lab small and exercises real network dependencies.

| Phase | Current state |
| --- | --- |
| 1. Environment and repository | Inspected local ARM64 host, dependencies, ports, and Kubernetes contexts. Installed approved runtimes and project dependencies. |
| 2. Kubernetes lab | Dedicated Minikube Docker profile, namespace, Metrics Server, eight ready deployments, scoped service account and Role. |
| 3. Backend and monitoring | FastAPI, SQLite, WebSockets, Prometheus pod history and instrumented gateway rates, errors and latency. |
| 4. Classical AI | BFS, DFS, IDS, UCS, A*, dependency traversal and recorded comparable execution traces. |
| 5. Reasoning | Fixed SWI-Prolog queries, recursive dependency inference, Python forward and backward chaining. |
| 6. Recovery | Replica recovery, eight bounded chaos scenarios, and verified payment/checkout image, resource, configuration and rolling replacement plans. |
| 7. Optimization | Hill Climbing, seeded Genetic Algorithm and CSP on reference or live-derived demands, with simulated placement and before/after utilization. |
| 8. Visual diagnostics | Ranked OpenCV/Tesseract preprocessing, raw/normalized views, zoom and bounds, structured findings and measured OCR quality. |
| 9. Frontend | All ten screen routes and operational workflows, shared Tailwind theme and dark Racing Orange identity. |
| 10. Integration | Live Kubernetes metrics, real storefront, controlled payment outage and approved restoration, browser interactions and OCR. |
| 11. Testing and evaluation | Python tests, browser and frontend checks, repeatable experiment scripts, generated local screenshots, CI configuration and academic guide. |

## Measured lab runs

The ARM64 development lab reported eight ready workloads and Metrics Server values for every pod. In one bounded payment comparison, the approved KubePilot plan restored the observed ready replicas from 7 to 8 in 9.892 seconds from injection. A separate restricted automatic run verified restored payment readiness in 9.712 seconds from injection. The native comparison remained degraded during the eight-second controller observation window, then returned to 8 after scheduled experiment cleanup at 30.263 seconds from injection. The timing includes polling and scheduling latency. This is one local comparison between two recovery policies.

All eight bounded fault scenarios produced the expected live evidence and completed cleanup. The five optional fault-worker deployments returned to zero replicas. Memory and CPU workers also expose process telemetry through the namespace service proxy when Metrics Server has no sample.

The three labeled synthetic terminal OCR fixtures produced zero character and word errors and recognized all three expected labels in the recorded run. Broader screenshot layouts and noisy images still require a representative evaluation corpus.

## Final engineering validation

The approved live payment rollback retained one available Pod while a replacement Pod remained unready behind a temporary readiness gate. The audit recorded validation, application, failure, rollback application and verified readiness. Rollback verification took 4.726 seconds, the original template was restored, and the previous emergency-stop state was re-established.

The read-only observer measured 8,000 mCPU and 7,934 MiB allocatable. With current reservations, a 16,000 mCPU surge proposal was rejected and a 30 mCPU proposal fit. Capacity allowance remains an observation, with admission and scheduling authoritative. The managed local lifecycle passed startup, health, stop and restart on the existing profile.

Six screenshots with manually verified references of real local output measured 3.06% character error and 12.64% word error. The 33-image synthetic corpus measured 0.41% character error and 2.70% word error. Results are separate; the real-output Prometheus capture had no firing alerts.

See the [completion audit](docs/COMPLETION_AUDIT.md), [demonstration guide](docs/DEMONSTRATION_GUIDE.md) and [viva preparation](docs/VIVA_PREPARATION.md). The final audit lists five implemented modules with partial coverage, including live network-edge tracing, broader automatic recovery and scheduler policies, statistical repeat trials, and wider real-world visual evidence.
