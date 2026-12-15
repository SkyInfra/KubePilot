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
| Infrastructure discovery, monitoring, topology, incident analysis | Running against the dedicated Kubernetes namespace with Metrics Server and gateway counters |
| Classical search, impact traversal, expert reasoning, Prolog, CSP, optimization | Executable algorithms and recorded traces |
| Recovery and chaos lab | Labeled payment and Redis recovery and eight bounded lab scenarios, with dry runs, approval, cleanup, audit, and readiness verification |
| Visual diagnostics | Real Tesseract OCR with image preprocessing, word boxes, confidence, best-effort redaction, and rule-based classification |
| Dashboard and reports | Ten screens, recent SQLite observations, measured experiment data, CSV and JSON exports |
| Pending | Additional recovery action types and broader live capacity constraints, Prometheus, broader OCR evaluation, and the remaining items in the development record |

See [development status](DEVELOPMENT_STATUS.md) for milestone evidence and remaining requirements, [architecture](docs/architecture.md) for the operating model, and [experiments and lab coverage](docs/experiments.md) for the demonstration.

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
