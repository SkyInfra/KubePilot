# KubePilot demonstration guide

## Start the dedicated lab

Use the dependencies in the [installation guide](installation.md). Run each long-lived command in a separate terminal from the repository root.

```sh
open -a Docker
minikube start -p kubepilot-lab --driver=docker --cpus=4 --memory=4096 --disk-size=25g
minikube -p kubepilot-lab addons enable metrics-server
minikube -p kubepilot-lab image build -t kubepilot-store:lab demo
minikube -p kubepilot-lab image build -t kubepilot-store:telemetry demo
kubectl --context kubepilot-lab apply -f infra/lab.json -f infra/rbac.yaml -f infra/prometheus.yaml
# After granting the read-only observer role its separate approval:
kubectl --context kubepilot-lab apply -f infra/capacity-rbac.yaml
```

```sh
kubectl --context kubepilot-lab -n kubepilot-lab port-forward svc/kubepilot-prometheus 9090:9090 --address 127.0.0.1
```

```sh
mkdir -p artifacts
lab_credentials_dir=$(mktemp -d)
.venv/bin/python infra/lab_config.py "$lab_credentials_dir/kubeconfig" --capacity
KUBECONFIG="$lab_credentials_dir/kubeconfig" \
KUBEPILOT_CONTEXT=kubepilot-lab KUBEPILOT_MUTATIONS=manual \
KUBEPILOT_DB=sqlite:///artifacts/live.sqlite3 \
.venv/bin/uvicorn kubepilot.api:app --host 127.0.0.1 --port 8000
```

```sh
npm --prefix frontend run dev
```

```sh
kubectl --context kubepilot-lab -n kubepilot-lab port-forward svc/frontend 8080:8080 --address 127.0.0.1
```

Open [KubePilot](http://127.0.0.1:5173), [storefront](http://127.0.0.1:8080), and [OpenAPI](http://127.0.0.1:8000/docs).

## Preflight infrastructure

```sh
minikube -p kubepilot-lab status
kubectl --context kubepilot-lab -n kubepilot-lab get deployments,pods
kubectl --context kubepilot-lab -n kubepilot-lab top pods
curl --fail http://127.0.0.1:9090/-/ready
curl --fail http://127.0.0.1:9090/api/v1/targets
curl --fail http://127.0.0.1:8000/api/recovery
```

The eight storefront deployments have one ready replica each. The five fault workers normally have zero. The exporter and Prometheus are separate infrastructure components. Scrape jobs should be up. Wait at least two scrape intervals for traffic rates. The first stored recovery state may show an active emergency stop. Resume only for the demo mutations and re-enable the stop after cleanup.

## Demonstration sequence

| Step | Action | Expected observation |
| --- | --- | --- |
| 1 | Load products, add a cart item, check out in the storefront | Catalog, cart, and a simulated payment succeed through live service calls |
| 2 | Open Command Center and select CPU, memory, requests, errors, and P95 latency | Prometheus history shows sampled values and labeled units. Measured zero error rate is distinct from a gap |
| 3 | Select Redis in Infrastructure Topology and run BFS and DFS | Each traversal reveals consumers in its own order |
| 4 | Start a bounded payment outage in Chaos Engineering | Replica count falls, Incident Analysis shows evidence, and the affected checkout path is visible |
| 5 | Select payment in Autonomous Recovery, preview, then approve the restore | Readiness returns and the audit records validation and verification |
| 6 | Run the guided rollout verification below while the dashboard is open | Invalid image evidence triggers Prolog. A* preview establishes order. Configuration, resource and rolling replacement plans await Kubernetes readiness |
| 7 | Compare search algorithms in the AI Algorithm Laboratory | Playback shows frontier, expanded states, g, h, f, measured runtime and cost |
| 8 | Run reference and live lab demand placements in Resource Optimization | Compare costs, before/after CPU and memory, constraints, and generation history for simulated nodes |
| 9 | Upload a labeled OCR fixture | Zoom boxes. Compare raw OCR and normalized evidence. Inspect Kubernetes reason, workload, and readiness |
| 10 | Open Performance Reports and export the run | Reports show observation and experiment data. The detached JSON artifacts retain complete controlled comparisons |

### Controlled scenarios and evidence

The Chaos screen provides payment, Redis, combined outages, invalid configuration, CPU pressure, memory pressure, traffic spike, and insufficient scheduling capacity. Dry-run the selection, specify a short duration, and approve. CPU and memory observations may use measured process telemetry when Metrics Server is warming up. Gateway traffic stays inside the namespace.

The following command intentionally changes the two checked-in lab deployments, asks the API to recover them, and restores the pre-run emergency-stop setting.

```sh
.venv/bin/python -m infra.verify_rollouts --output artifacts/deployment-recovery.json
.venv/bin/python -m infra.benchmark_search artifacts/search-benchmark.json
.venv/bin/python -m kubepilot.evaluation artifacts/ocr-evaluation-v2 --record-db sqlite:///artifacts/live.sqlite3
```

The observed invalid-image trial detected drift in 1.004 s, maintained one available replica during the eight-second native controller window, and verified the approved baseline image in 1.034 s after approval. The ordered configuration plan verified payment before checkout in 2.085 s. These are individual local measurements including application polling. A native controller reconciles replacement replicas to the current declared Deployment template. The checked-in image baseline provides the desired version for this comparison.

## Viva questions and technical answers

| Instructor question | Technical answer |
| --- | --- |
| How do BFS, DFS and IDS differ? | BFS uses a deque in FIFO order and finds the shallowest path with unit steps. DFS uses LIFO order and can use less frontier memory, with path length depending on neighbor order. IDS repeats depth-limited DFS, which gives shallow solutions while revisiting earlier levels. |
| When does UCS outperform BFS? | UCS prioritizes cumulative edge cost. It finds a least-cost path for nonnegative weights even when the cheapest plan takes more steps. |
| Why is A* admissible here? | The recovery model charges at least two units per remaining failed service, and each action restores at most one. Twice the remaining count never exceeds the cheapest modeled completion. |
| Why use two optimization methods? | Hill Climbing explains individual neighbor moves and stops when none improves the score. Genetic Algorithm searches multiple chromosomes using tournament selection, crossover, mutation, and elitism. Seeded runs are repeatable. |
| How does CSP prune? | MRV chooses the variable with the smallest domain. Forward checking removes capacity and anti-affinity violations after each assignment. Backtracking explores remaining valid alternatives. |
| What is the objective function? | Feasible fitness subtracts hourly simulated node cost and a small peak-utilization penalty. Infeasible assignments incur a large penalty. Live inputs combine declared requests with measured per-replica usage and 25% headroom. |
| How does Prolog differ from the expert engine? | Prolog resolves fixed recursive dependency and diagnosis rules using unification and backtracking. Python forward chaining derives conclusions from observed facts. Backward chaining builds an evidence tree for a specific goal. |
| What prevents recovery from targeting production? | The client requires the dedicated context and loopback TLS API. Namespace-scoped RBAC, labeled workload identity, a target and field allowlist, server-side dry runs, short-lived approvals, generation checks and the emergency stop constrain writes. |
| What qualifies a rollout as recovered? | Kubernetes must observe the applied generation and report a single updated, ready and available replica. The demo store can then confirm application behavior. A tested rollback restores the previous approved template for rolling replacement; invalid prior settings are excluded. |
| What does OCR confidence measure? | Tesseract estimates recognition confidence per word. CER and WER use edit distance against labeled reference text. The benchmark measures accuracy on the supplied synthetic corpus. |
| How do Prometheus and the WebSocket fit together? | Prometheus scrapes resource and gateway measurements and serves historical queries. The WebSocket streams the latest infrastructure snapshot and incidents. |
| Can replacement force a different node? | The recovery action creates a replacement pod through a rolling update. The scheduler selects placement. The single-node lab demonstrates replacement and readiness on the available node. |

## Troubleshooting and emergency recovery

- Use **Emergency stop** to block new approved actions. Existing bounded experiments retain their cleanup path. Use **Restore experiments** for immediate cleanup, then inspect the audit and workload readiness.
- If the browser reports disconnected, verify the lab context, regenerate the short-lived kubeconfig in a fresh private directory, restart the API, and check the WebSocket indicator.
- If a rollout preview reports stale configuration or unready providers, verify the provider deployments and generate a fresh preview. The plan expires after two minutes.
- If the cluster is healthy and metrics are unavailable, check the Prometheus forwarding terminal, ready endpoint, and scrape status. Kubernetes Metrics API observations still cover recent CPU and memory.
- If an authorized lab workload remains altered after a stopped run, inspect it with the dedicated lab context. Restore the checked-in lab baseline as the lab operator and wait for readiness.

```sh
kubectl --context kubepilot-lab -n kubepilot-lab get deployment payment checkout
kubectl --context kubepilot-lab apply -f infra/lab.json
kubectl --context kubepilot-lab -n kubepilot-lab rollout status deployment/payment --timeout=60s
kubectl --context kubepilot-lab -n kubepilot-lab rollout status deployment/checkout --timeout=60s
```

## Managed launch for a prepared profile

From the repository root:

```sh
scripts/lab verify
scripts/lab run
```

Keep that terminal open. In a second terminal run `scripts/lab health` or `scripts/lab prepare`. The runner reuses the existing profile, starts it if stopped, issues short-lived local credentials, and owns both port forwards and both application processes. After a Mac reboot, open Docker Desktop, wait for the daemon, and use the same commands. The profile, image cache, monitoring volume and local SQLite database persist. If the profile was deleted, use the one-time installation steps rather than provisioning a second cluster.

Use `scripts/lab stop` or Ctrl-C in the runner terminal. The script checks for pending experiments and stops only its own local processes. To stop Kubernetes too, restore any active experiments, verify health, stop the local application, then use `minikube stop -p kubepilot-lab`. If a port belongs to another process, inspect `scripts/lab status` before deciding what to shut down. Logs are under `artifacts/demo-runtime/`.

For an existing lab, install the approved read-only capability once with `kubectl --context kubepilot-lab apply -f infra/capacity-rbac.yaml`. The managed runner uses `infra.lab_config --capacity`. Standalone startup may generate the same two contexts by adding that flag.

## 12-minute delivery plan

| Time | Show live | Observe |
| --- | --- | --- |
| 0:00–0:50 | Explain the storefront, KubePilot, and the dedicated namespace | Two applications, one running lab |
| 0:50–2:00 | Storefront checkout and Command Center CPU/error charts | Eight ready storefront workloads and sampled Prometheus history |
| 2:00–3:20 | With approval, preview and start a payment outage with enough time to reach recovery | Readiness changes and incident evidence appears |
| 3:20–4:20 | Switch BFS/DFS on the payment node | Consumers appear in visitation order |
| 4:20–5:20 | Expand Prolog hypothesis and expert proof | Show the rule premises and confidence boundaries |
| 5:20–6:40 | Run the search comparison and scrub A* and IDS | Initial/current/goal state, frontier, g/h/f, depth limit, and plan cost |
| 6:40–7:30 | Run scheduling preflight at 16,000 mCPU for payment | Real headroom blocks the proposal. Compare the 30 mCPU preview without submitting a rollout |
| 7:30–8:45 | Preview and approve the payment replica restore, then verify readiness and stop | A scoped audit entry and eight ready replicas return |
| 8:45–10:00 | Compare Hill Climbing neighbors and Genetic Algorithm reproduction and convergence | Live-derived input, simulated output and estimated costs |
| 10:00–11:00 | Upload a reviewed local OCR screenshot | Contrast raw OCR, normalized signals and source boxes |
| 11:00–12:00 | Open stored results and the completion audit | Explain the measured rollback, synthetic and real-output OCR, and explicit limits |

### Backup if live infrastructure is unavailable

Continue with the reference planning and optimization modes and use labeled saved screenshots or JSON experiment reports. State when a view is disconnected and identify whether each result is a synthetic experiment or a previously measured lab run. Show the stored rollback audit and OCR artifacts instead of initiating a live fault. The [viva preparation](VIVA_PREPARATION.md) provides concise explanations and typical questions.

### Optional approved rollback replay

The runner deliberately holds a new payment Pod unready with a readiness gate while verifying that the old replica stays available. Run only with operator approval and no pending experiments. It uses the scoped local kubeconfig and restores the emergency stop.

```sh
lab_credentials_dir=$(cat artifacts/demo-runtime/credentials-dir)
KUBECONFIG="$lab_credentials_dir/kubeconfig" \
  .venv/bin/python -m infra.verify_rollback --approved-live --output artifacts/live-rollback.json
```
