<img src="frontend/public/kubepilot.svg" alt="KubePilot" width="48" height="48">

# KubePilot

AI-driven autonomous cloud infrastructure recovery and resource optimization. An artificial intelligence semester project by Muhammad Haseeb Akhtar at COMSATS University Islamabad.

KubePilot monitors a local Kubernetes storefront, tracks incident evidence, explains recovery options, and verifies narrowly scoped recovery actions. Its ten-screen dashboard also runs reproducible search, resource placement, and screenshot diagnostics experiments.

## Run locally

The app uses Python 3.12, Node.js 22 or newer, Docker Desktop, kubectl, Minikube, SWI-Prolog, and Tesseract. Start with the [installation and lab deployment guide](docs/installation.md) for ARM64, dependency setup, the scoped Kubernetes configuration, and the independently accessible storefront.

Once dependencies are installed, start the dashboard with `npm --prefix frontend run dev` and the API with `.venv/bin/uvicorn kubepilot.api:app --host 127.0.0.1 --port 8000`. Open [the dashboard](http://127.0.0.1:5173) or [API documentation](http://127.0.0.1:8000/docs). The API starts in disconnected mode until a lab context is configured.

## Implementation status

| Capability | Status |
| --- | --- |
| Infrastructure discovery, monitoring, topology, incident analysis | Dedicated Kubernetes namespace with Metrics Server, Prometheus history, and instrumented gateway rates and latency |
| Classical search, impact traversal, expert reasoning, Prolog, CSP, optimization | Executable algorithms and recorded traces |
| Recovery and chaos lab | Replica recovery, approved payment and checkout rollouts, and eight bounded lab scenarios with audit and verification |
| Visual diagnostics | Ranked Tesseract preprocessing, zoomable word boxes, original and normalized text, structured findings, and best-effort redaction |
| Dashboard and reports | Ten screens, recent SQLite observations, measured experiment data, CSV and JSON exports |
| Pending | Broader live capacity and availability constraints, real-world OCR coverage, repeated recovery trials, and the limitations in the completion audit |

See the [demonstration guide](docs/DEMONSTRATION_GUIDE.md), [AI lab traceability](docs/AI_LAB_TRACEABILITY.md), [completion audit](docs/COMPLETION_AUDIT.md), and [development status](DEVELOPMENT_STATUS.md). The [architecture](docs/architecture.md) and [experiment notes](docs/experiments.md) describe the operating model and measurements.

## Verification

```sh
.venv/bin/ruff check .
.venv/bin/ruff format --check .
.venv/bin/pytest -q
.venv/bin/python -m compileall -q kubepilot demo infra
npm --prefix frontend run lint
npm --prefix frontend run format:check
npm --prefix frontend test
npm --prefix frontend run build
npm --prefix frontend run test:e2e
```

Playwright uses installed Chrome and the live local lab. Run browser captures with `node frontend/e2e/capture.mjs` while the app is running. The resulting PNGs are written under `artifacts/screenshots/`.
