# KubePilot project specification

Reconstructed from the supplied master specification and both continuation prompts because the checkout had no earlier version of this file. The [completion audit](COMPLETION_AUDIT.md) records implementation evidence and limitations.

## Project and environment

KubePilot is a COMSATS University Islamabad AI engineering project by Muhammad Haseeb Akhtar. It monitors a local Kubernetes storefront, explains infrastructure failures, and evaluates or verifies bounded recovery. The official source repository is SkyInfra/KubePilot. Development uses a resource-conscious Apple Silicon Minikube profile named kubepilot-lab, the Docker driver, localhost services and the dedicated namespace. Preserve the Racing Orange and dark navy identity.

The implemented architecture uses FastAPI, Pydantic, SQLAlchemy and SQLite, the Kubernetes Python SDK and WebSockets, and React, TypeScript, Vite, Tailwind, React Flow and Recharts. SWI-Prolog supplies logical inference. Tesseract, OpenCV and Pillow supply OCR. Metrics Server and Prometheus provide resource and request telemetry. The permitted lightweight storefront fallback must exercise real HTTP service dependencies, cart storage and a simulated payment path.

## Functional requirements

| Module | Requirement |
| --- | --- |
| 1. Infrastructure discovery | Discover real Kubernetes Deployments, Pods, Services, assigned nodes, statuses, resource requests and limits. |
| 2. Monitoring | Live observations, gateway request and error rates, latency, history, and a clear distinction between unavailable values and zeros. |
| 3. Topology | Interactively inspect service relationships, health, resource usage, impact and recovery progress. Identify configured versus observed edges. |
| 4. Incident detection | Detect and track resource, workload, readiness, scheduler, dependency and traffic anomalies with evidence and lifecycle. |
| 5. Impact analysis | Traverse consumer dependencies with BFS and DFS and replay visit order and affected paths. |
| 6. Diagnosis | Use recursive Prolog and a forward/backward expert system to produce evidence-backed hypotheses and proof trees. |
| 7. Intelligent planning | Compare BFS, DFS, IDS, UCS and A* on equivalent recovery states; show cost, priority, visited states, frontier and measured runtime. |
| 8. Recovery | Require scoped identity, plan preconditions, dry run, approval, verification, retries, audit and emergency stop. Demonstrate replica recovery, template correction, rolling replacement and real rollback. |
| 9. Optimization | Compare Hill Climbing and Genetic Algorithm on simulated placement with constraints, before/after demand and estimated cost. Distinguish projections from any live changes. |
| 10. CSP | Explain variables, domains, decisions and rejected placements. Use actual node allocatable, pod requests, quota, replica and rollout requirements for the lab scheduling preflight. |
| 11. Chaos | Exercise bounded namespace-level failure scenarios and verify cleanup. Ask approval before live mutation experiments. |
| 12. Reports | Export measurements for algorithms, incidents, recovery, comparisons and optimization. Distinguish synthetic, real-output, historical and live observations. |
| 13. Visual diagnostics | Upload screenshots, show OCR boxes and confidence, separate original and normalized text, classify errors, redact recognized sensitive patterns, and evaluate against verified references. |

## Dashboard and instructional coverage

The ten screens are Command Center, Infrastructure Topology, Incident Analysis, AI Algorithm Laboratory, Autonomous Recovery, Resource Optimization, Knowledge Base, Chaos Engineering, Performance Reports and Visual Diagnostics. Each must be usable in a real browser, preserve the approved design, and handle loading, empty, disconnected and error states. Verify desktop and mobile interaction and capture real application screenshots.

The 13 instructional labs cover Python fundamentals, collections, BFS, DFS, IDS, UCS, A*, Hill Climbing, Genetic Algorithm, CSP, Prolog, complex knowledge base and expert systems. Use real algorithm outputs and executable tests. Labs 09 and 15 are assessment slots. The system includes nine cooperating agents for monitoring, detection, OCR, diagnosis, planning, optimization, CSP, execution and verification.

## Security, release and evidence

- Read cluster-wide capacity only through a separate read-only identity. Restrict writes to allowlisted Deployments and scale operations in the dedicated namespace. Fail visibly when a live precondition cannot be established.
- Use local-only endpoints and scoped credentials. Keep credentials, private evidence and personal information outside commits; capture only publishable lab screenshots for the README.
- Verify changes using Pytest, Vitest, Playwright, TypeScript, production build, lint, format, dependency advisories, secret scanning and live permission checks.
- Document startup, existing-cluster reuse, health, controlled experiments, restart and safe shutdown, a 10–15 minute academic demonstration and viva answers.
- Report measured outcomes, completed module/screen/lab counts, all remaining limitations and the pushed hashes. Push conventional, tested milestones to the official GitHub repository.
