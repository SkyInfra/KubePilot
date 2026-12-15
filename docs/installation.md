# Local installation and lab deployment

KubePilot was developed on ARM64 macOS. The dedicated Minikube profile uses four CPUs, 4 GiB of memory and a requested 25 GiB disk budget. The Docker Desktop VM on the development machine reported eight CPUs and about 7.75 GiB of memory. The lightweight storefront was selected after reviewing the upstream [Online Boutique repository](https://github.com/GoogleCloudPlatform/microservices-demo) and [Minikube Docker driver](https://minikube.sigs.k8s.io/docs/reference/drivers/docker/).

## Install and provision

```sh
brew install python@3.12 minikube swi-prolog tesseract
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
npm --prefix frontend ci

open -a Docker
minikube start -p kubepilot-lab --driver=docker --cpus=4 --memory=4096 --disk-size=25g
minikube -p kubepilot-lab addons enable metrics-server
minikube -p kubepilot-lab image build -t kubepilot-store:lab demo
kubectl --context kubepilot-lab apply -f infra/lab.json -f infra/rbac.yaml
kubectl --context kubepilot-lab -n kubepilot-lab wait --for=condition=Available deployment --all --timeout=180s
```

Five dedicated fault workers start at zero replicas. Set `KUBEPILOT_CPU_WARNING` and `KUBEPILOT_MEMORY_WARNING` before starting the backend to adjust threshold percentages. The checked-in Kubernetes manifest can be regenerated with `.venv/bin/python infra/generate.py > infra/lab.json`. All deployments use the same small storefront image except Redis. The storefront makes real HTTP requests. Cart operations write through to Redis and payment is a local simulation.

## Listen on localhost

Use a dedicated kubeconfig populated with a short-lived namespace service account token. The configuration helper creates a new file with mode 0600 and refuses to overwrite an existing file. Keep it in a private temporary directory.

```sh
lab_credentials_dir=$(mktemp -d)
.venv/bin/python infra/lab_config.py "$lab_credentials_dir/kubeconfig" --capacity
KUBECONFIG="$lab_credentials_dir/kubeconfig" \
KUBEPILOT_CONTEXT=kubepilot-lab KUBEPILOT_MUTATIONS=manual \
.venv/bin/uvicorn kubepilot.api:app --host 127.0.0.1 --port 8000
```

Run the frontend and the independent storefront in separate terminals.

```sh
npm --prefix frontend run dev
kubectl --context kubepilot-lab -n kubepilot-lab port-forward svc/frontend 8080:8080 --address 127.0.0.1
```

Use port 5173 for KubePilot, 8000 for FastAPI, and 8080 for the storefront. Example environment variables are in [.env.example](../.env.example). The `manual` setting permits approved actions, and `automatic` permits recovery only when a known active lab experiment and live expert evidence agree. The default is `disabled`.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Lab offline | Verify Docker Desktop, `minikube -p kubepilot-lab status`, the namespace context, and the short-lived token |
| CPU and memory unavailable | Verify `kubectl --context kubepilot-lab -n kubepilot-lab top pods` after Metrics Server has warmed up |
| No gateway telemetry | Verify that gateway is Ready and the namespace Role has access to its service proxy |
| OCR engine unavailable | Run `tesseract --version` and verify that English data is installed |
| Prolog unavailable | Run `swipl --version` in the backend environment |
| Workload fails to start | Inspect `kubectl --context kubepilot-lab -n kubepilot-lab get pods` and the specific pod's events |
| Kubernetes rejects a plan | Refresh observations, inspect the audit log, and validate a fresh dry run |

## Prometheus history

```sh
minikube -p kubepilot-lab image build -t kubepilot-store:telemetry demo
kubectl --context kubepilot-lab apply -f infra/lab.json -f infra/prometheus.yaml
kubectl --context kubepilot-lab -n kubepilot-lab rollout status deployment/kubepilot-prometheus
kubectl --context kubepilot-lab -n kubepilot-lab port-forward svc/kubepilot-prometheus 9090:9090 --address 127.0.0.1
```

Prometheus stores history in a lab PVC with a seven-day and 200 MB retention target. The separate exporter reads only namespaced Kubernetes Pod Metrics. The gateway exposes counters and a latency histogram. Command Center queries fixed expressions through the local port forward. Portal history retains gaps for absent observations. CPU and memory can fall back to recent Kubernetes Metrics API observations during a Prometheus outage.

For the approved capacity observer, apply the separately scoped RBAC manifest once with `kubectl --context kubepilot-lab apply -f infra/capacity-rbac.yaml` before generating a kubeconfig with `--capacity`. Use `scripts/lab run` to manage the existing profile and its local application processes.
