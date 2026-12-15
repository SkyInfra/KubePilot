<img src="../frontend/public/kubepilot.svg" alt="KubePilot" width="32" height="32">

# Experiments and academic traceability

## Demonstration

1. Open the storefront and add a cart item, then check out to verify that gateway, checkout, cart, product, payment, and Redis work together.
2. Open Command Center and inspect measured resource utilization. Select Redis or payment in Infrastructure Topology and replay BFS and DFS.
3. In Chaos Engineering, validate a payment outage, approve a bounded experiment, and observe incident evidence. Check the configured provider path and run Prolog reasoning in Knowledge Base.
4. In Autonomous Recovery, select payment and validate the proposed restore with a dry run. Approve the operation and observe verified readiness and the audit entry.
5. Run the five algorithms on the same scenario in AI Algorithm Laboratory. Use Step and Play to inspect state expansion, frontier, and scores.
6. Run Hill Climbing, Genetic Algorithm, and CSP in Resource Optimization. Report synthetic hourly costs and placement constraints.
7. Upload a diagnostic screenshot and inspect the OCR word boxes, confidence, detected signals, and live correlation. Export observations from Performance Reports.

## Reproducible evaluation

```sh
.venv/bin/python -m infra.verify_lab --output artifacts/payment-recovery.json
.venv/bin/python -m infra.verify_faults --output artifacts/chaos-experiments.json
.venv/bin/python -m infra.benchmark_search artifacts/search-benchmark.json
.venv/bin/python -m kubepilot.evaluation artifacts/ocr-evaluation
```

The recovery and OCR evaluation commands accept `--record-db sqlite:///artifacts/live.sqlite3` to publish measured outputs into Performance Reports when the server uses the same database. The search benchmark samples peak Python allocations per algorithm in an isolated process. Its durations include tracing overhead.

The Chaos screen includes payment, Redis, and combined outages plus dedicated workers for invalid configuration, CPU overload, memory pressure, a bounded storefront traffic spike, and insufficient scheduling capacity. The workers are normally scaled to zero. CPU and memory pressure stop after 60 seconds, and the traffic worker issues at most 60 serial catalog requests to the local gateway. The scheduling test requests 16 CPUs. The observed Docker-backed node exposes eight allocatable CPUs, so the pod remains pending.

The payment comparison uses two bounded runs of the same scale-to-zero outage. The native arm observes the Kubernetes controller for an eight-second window before scheduled KubePilot cleanup restores the declared baseline. The KubePilot arm uses explicit approval and readiness verification. Timings include polling and scheduling latency. The native run cannot measure spontaneous time to recovery when the desired count is zero.

The OCR evaluation computes character and word error rates with edit distance and signal precision and recall against labeled synthetic terminal fixtures. Fixtures and output are written beside the report. The revised corpus adds Docker, CI, monitoring, cloud, and healthy control cases.

## AI lab coverage

| Lab | Source | Test or reproduced run | Dashboard |
| --- | --- | --- | --- |
| 01 Python fundamentals | Python backend and `tests/test_api.py` | API, WebSocket, recovery, and OCR tests | Command Center and Visual Diagnostics |
| 02 Python collections | `kubepilot/search.py` | Cyclic graph and dependency traversal | Infrastructure Topology |
| 03 BFS | `kubepilot/search.py` deque | Reachable, unreachable, and shortest depth | Topology and Algorithm Laboratory |
| 04 DFS | `kubepilot/search.py` stack | Reachable, unreachable, and cyclic graph | Topology and Algorithm Laboratory |
| 05 IDS | `kubepilot/search.py` depth bounds | Reachable, unreachable, and shortest depth | Algorithm Laboratory |
| 06 UCS | `kubepilot/search.py` heap | Weighted path optimality | Algorithm Laboratory |
| 07 A* | `kubepilot/search.py` f-score | Weighted path optimality | Algorithm Laboratory |
| 08 Hill Climbing | `kubepilot/optimization.py` | Strict improvement and convergence | Resource Optimization |
| 10 Genetic Algorithm | `kubepilot/optimization.py` | Seed reproducibility and elitism | Resource Optimization |
| 11 CSP | `kubepilot/optimization.py` | Feasibility, pruning, capacity rejection | Resource Optimization |
| 12 Prolog | `kubepilot/prolog.py` | Real interpreter and fixed inference query | Knowledge Base |
| 13 Complex knowledge base | `kubepilot/reasoning.pl` | Recursive inference, cycle check, and backtracking | Knowledge Base |
| 14 Expert systems | `kubepilot/expert.py` | Forward chaining and backward proof | Incident Analysis and Knowledge Base |

## Models and interpretation

A search state is the sorted tuple of failed workloads. A transition restores one service once its failed providers are restored. The normal action costs two units, and the alternative reconciliation of the last workload costs five. A* estimates two times the number of remaining failures. Since each action restores at most one workload and costs at least two, this estimate is admissible. Search results report generated and expanded states, path cost, plan length, duration, and peak frontier entries.

Placement chromosomes assign each replica to a synthetic worker. Fitness rewards lower active-node cost and strongly penalizes infeasibility. Per-node hourly prices are $0.06, $0.09, and $0.12. Hill Climbing considers single-gene neighbors and accepts strict improvement. The Genetic Algorithm uses seeded initialization, tournament parent selection, one-point crossover, per-gene mutation, and a two-member elite. The CSP solver uses minimum remaining values, forward checking, backtracking, CPU and memory limits, placement rules, and replica anti-affinity.

## OCR recognition evaluation

```sh
.venv/bin/python -m kubepilot.evaluation artifacts/ocr-evaluation-v2 --record-db sqlite:///artifacts/live.sqlite3
```

The evaluation renders 33 labeled synthetic screenshots from 11 text cases across clear, light, and compact low-contrast styles. It includes clean terminal controls, Kubernetes status tables, Docker failures, CI failures, and monitoring alerts. The evaluator compares raw redacted OCR with each transcript and evaluates extracted categories separately. The recorded run had 0.41% character error, 2.70% word error, 100% exact category matching, and 267.5 ms median processing time. The single-threshold baseline had 21.23% character error, 52.25% word error, 45.45% exact category matching, and 81.7 ms median processing time on the same generated inputs. Clear fixtures had 0.27% character error. These measurements describe this synthetic dataset.
