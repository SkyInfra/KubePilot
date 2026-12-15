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

## Demonstration readiness and remaining work

The invalid-image experiment detected payment drift in 1.004 s. Native Kubernetes kept one available replica during the eight-second observation window with the invalid declared image. The approved image restore verified in 1.034 s. The ordered configuration rollout verified payment and checkout in 2.085 s after approval. The emergency stop was re-enabled after the scoped tests.

The expanded OCR benchmark uses 33 labeled synthetic fixtures. See [experiment methodology](docs/experiments.md), [demonstration guide](docs/DEMONSTRATION_GUIDE.md), and [requirement audit](docs/COMPLETION_AUDIT.md). Remaining work includes cluster-wide recovery feasibility, a live rollback failure trial, observed network edges and traffic baselining, representative real-world OCR samples, and the other partial items in the audit.
