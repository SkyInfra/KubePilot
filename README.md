<img src="frontend/public/kubepilot.svg" alt="KubePilot logo" width="48" height="48">

# KubePilot

AI-driven Kubernetes monitoring, recovery, and resource optimization. An artificial intelligence semester project by Muhammad Haseeb Akhtar at COMSATS University Islamabad.

KubePilot explains failures in a live local storefront, replays dependency and recovery searches, evaluates scheduling constraints, and verifies approved recovery actions. Its optimizer models placement on simulated workers using reference or live workload demand. Its visual diagnostics turn screenshots into inspectable OCR evidence.

[![Command Center with live Prometheus observations](docs/images/command-center.png)](docs/images/command-center.png)

[AI Algorithm Laboratory screenshot](docs/images/algorithm-lab.png)

## Launch the prepared lab

See the [installation guide](docs/installation.md) for Python 3.12, Node.js 22+, the dependency locks, Docker Desktop, kubectl, Minikube, SWI-Prolog, Tesseract, and the dedicated lab manifests. Apply the separately approved read-only capacity identity once if it is absent.

```sh
scripts/lab verify
scripts/lab run
```

Run `scripts/lab health` from a second terminal. Open the [dashboard](http://127.0.0.1:5173), [storefront](http://127.0.0.1:8080), and [OpenAPI](http://127.0.0.1:8000/docs). Use Ctrl-C in the runner terminal or `scripts/lab stop` to stop the local applications after restoring any pending experiments. The runner reuses the existing lab profile, preserves SQLite and Prometheus history, and issues short-lived local credentials.

## Architecture

```mermaid
flowchart LR
  UI[React dashboard] <-->|HTTP and WebSockets| API[FastAPI]
  API --> DB[(SQLite evidence and audit)]
  API --> PROM[Prometheus history]
  API --> AI[Search, CSP, optimizer and inference]
  API --> OCR[Tesseract and OpenCV]
  AI --> RO[Read-only capacity identity]
  AI --> WR[Namespace-scoped recovery identity]
  RO --> K8S[Dedicated Minikube lab]
  WR --> K8S
  PROM --> STORE[Storefront and metrics exporter]
  STORE --> K8S
```

## Verified features and experiments

| Area | Recorded result |
| --- | --- |
| Infrastructure and UI | Eight storefront workloads ready in the dedicated lab, live Prometheus history, and all ten screens exercised in Chrome on desktop and mobile |
| AI | All 13 instructional topics verified. Search traces identify current and selected paths, CSP explains rejected proposals, and optimization shows actual generation and neighbor traces |
| Capacity | The lab node reported 8,000 mCPU and 7,934 MiB allocatable. With existing reservations, a 16,000 mCPU replacement was rejected, and a 30 mCPU replacement fit |
| Rollback | A temporary readiness gate held the new payment Pod unready. One healthy replica remained available, and rollback and cleanup were verified in 4.726 seconds |
| Recovery | The prior invalid-image trial verified restored payment readiness 1.034 seconds after approval. Native rollout retained an available replica during the eight-second observation window |
| Optimization | Live workload demand fed a simulated placement. The reference estimate was $0.27/hour, Hill Climbing ended at $0.27/hour, and the Genetic Algorithm ended at $0.15/hour |
| Synthetic OCR | 33 labeled fixtures, 0.41% character error, 2.70% word error, 100% extraction precision and recall, and 290.5 ms median processing time |
| Real-output OCR | Six manually verified Chromium screenshots of actual local output, 3.06% character error, 12.64% word error, 100% precision and recall across three labeled positives, and 322.2 ms median processing time |
| Automated and security checks | 35 Python tests, 3 frontend unit tests, 7 Playwright scenarios, Ruff, ESLint, Prettier, TypeScript and the production build. npm and the refreshed Trivy Python lock scan reported zero advisories at verification time |

## Demonstration and limitations

- [10–15 minute demonstration and backup workflow](docs/DEMONSTRATION_GUIDE.md)
- [Academic viva preparation](docs/VIVA_PREPARATION.md)
- [13-topic AI laboratory traceability](docs/AI_LAB_TRACEABILITY.md)
- [Verified and partial requirements](docs/COMPLETION_AUDIT.md)
- [Architecture and security boundaries](docs/architecture.md)
- [Reproducible experiment commands and methodology](docs/experiments.md)

Eight functional modules meet the dedicated-lab completion criteria. Five have remaining coverage gaps documented in the audit. Template recovery requires approval, live scheduling estimates cover the supported lab constraints, and the single-node profile verifies rolling replacement on the available node. OCR corpus precision and recall describe the sampled positives; the Prometheus capture had no firing alert.

## Security and acknowledgements

Use the dedicated lab context, keep all service ports on localhost, and maintain separate read-only capacity and namespace-scoped recovery credentials. Operator approval is required for live fault experiments. Keep kubeconfigs, private screenshots, local evidence and database files out of commits.

KubePilot uses Kubernetes and Minikube, Prometheus, SWI-Prolog, OpenCV, Tesseract, React Flow and Recharts. The project acknowledges the open-source maintainers of these tools and the AI laboratory instruction at COMSATS University Islamabad.
