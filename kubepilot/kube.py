"""Normalize namespace-scoped Kubernetes observations and preconditioned writes."""

import json
from urllib.parse import urlsplit

from kubernetes import client, config
from kubernetes.client.exceptions import ApiException
from kubernetes.utils.quantity import parse_quantity

from . import config as settings
from .capacity import capacity_report
from .template_recovery import FIELD_GROUPS, ROLLOUT_MARKER, TARGETS, DeploymentState


def quantity(value, multiplier):
    return float(parse_quantity(value or "0") * multiplier)


class Kubernetes:
    def __init__(self, context: str):
        if context != settings.NAMESPACE:
            raise ValueError("Configure the dedicated kubepilot-lab context.")
        self.context = context
        kube = config.new_client_from_config(context=context, persist_config=False)
        server = urlsplit(kube.configuration.host)
        if (
            server.scheme != "https"
            or server.hostname not in {"127.0.0.1", "::1", "localhost"}
            or not kube.configuration.verify_ssl
        ):
            raise ValueError("The lab API must use TLS on a loopback address.")
        self.apps = client.AppsV1Api(kube)
        self.core = client.CoreV1Api(kube)
        self.custom = client.CustomObjectsApi(kube)
        self.observer = None
        contexts, _ = config.list_kube_config_contexts()
        if any(entry["name"] == "kubepilot-capacity" for entry in contexts):
            observer = config.new_client_from_config(
                context="kubepilot-capacity", persist_config=False
            )
            if (
                observer.configuration.host != kube.configuration.host
                or not observer.configuration.verify_ssl
            ):
                raise ValueError("The capacity identity must read the same TLS lab API.")
            self.observer = client.CoreV1Api(observer)

    def capacity_check(self, target, proposal=None, *, scale_up=False):
        if self.observer is None:
            raise ValueError("Configure the separate read-only capacity identity.")
        if scale_up and target in settings.TARGETS:
            deployment = self.apps.read_namespaced_deployment(
                target, settings.NAMESPACE, _request_timeout=4
            )
        else:
            deployment = self.deployment_for_template(target)
        namespace = settings.NAMESPACE
        try:
            dataset = [
                self.observer.list_node(_request_timeout=4),
                self.observer.list_pod_for_all_namespaces(
                    field_selector="status.phase!=Succeeded,status.phase!=Failed",
                    _request_timeout=4,
                ),
                self.observer.list_namespaced_resource_quota(namespace, _request_timeout=4),
                self.observer.list_namespaced_limit_range(namespace, _request_timeout=4),
            ]
        except ApiException as error:
            raise ValueError(
                "The read-only capacity identity could not observe the lab."
            ) from error
        serialize = self.apps.api_client.sanitize_for_serialization
        return capacity_report(
            *(serialize(group)["items"] for group in dataset),
            serialize(deployment),
            proposal,
            scale_up=scale_up,
        )

    def require_capacity(self, target, proposal=None, *, scale_up=False):
        report = self.capacity_check(target, proposal, scale_up=scale_up)
        if not report["allowed"]:
            raise ValueError("Capacity rejected: " + " ".join(report["reasons"]))
        return report

    def service_metrics(self, name, **call):
        try:
            response = self.core.connect_get_namespaced_service_proxy_with_path(
                name, settings.NAMESPACE, "metrics", _preload_content=False, **call
            )
        except ApiException:
            return None
        try:
            return json.loads(response.data)
        except ValueError:
            return None
        finally:
            response.release_conn()

    def snapshot(self):
        ns = settings.NAMESPACE
        call = {"_request_timeout": 4}
        deployments = self.apps.list_namespaced_deployment(
            ns, label_selector="kubepilot.io/lab=true", **call
        ).items
        pods = self.core.list_namespaced_pod(ns, **call).items
        services = self.core.list_namespaced_service(ns, **call).items
        events = self.core.list_namespaced_event(ns, limit=100, **call).items
        try:
            metrics = self.custom.list_namespaced_custom_object(
                "metrics.k8s.io", "v1beta1", ns, "pods", **call
            )
        except ApiException:
            metrics = {"items": []}
        try:
            nodes = self.observer.list_node(**call).items if self.observer is not None else []
        except ApiException:
            nodes = []
        traffic = self.service_metrics("gateway", **call)

        usage = {item["metadata"]["name"]: item["containers"] for item in metrics["items"]}
        workloads = []
        for deployment in deployments:
            name = deployment.metadata.name
            if (
                name in settings.BASELINES
                and settings.BASELINES[name] == 0
                and not deployment.spec.replicas
            ):
                continue
            annotations = deployment.metadata.annotations or {}
            selectors = deployment.spec.selector.match_labels or {}
            related = [
                p
                for p in pods
                if selectors
                and all(
                    (p.metadata.labels or {}).get(key) == value for key, value in selectors.items()
                )
            ]
            reasons = set()
            restarts = 0
            for pod in related:
                for condition in pod.status.conditions or []:
                    if condition.type == "PodScheduled" and condition.reason == "Unschedulable":
                        reasons.add("Unschedulable")
                for container in pod.status.container_statuses or []:
                    restarts += container.restart_count
                    for state in (container.state, container.last_state):
                        for condition in (state.waiting, state.terminated) if state else ():
                            if condition and condition.reason and condition.reason != "Completed":
                                reasons.add(condition.reason)
            containers = [
                {
                    "name": c.name,
                    "image": c.image,
                    "requests": (c.resources.requests or {}) if c.resources else {},
                    "limits": (c.resources.limits or {}) if c.resources else {},
                }
                for c in deployment.spec.template.spec.containers
            ]
            samples = [m for p in related for m in usage.get(p.metadata.name, [])]
            measured = bool(related) and all(p.metadata.name in usage for p in related)
            cpu = sum(quantity(c["usage"]["cpu"], 1000) for c in samples) if measured else None
            memory = (
                sum(quantity(c["usage"]["memory"], 1) / 1048576 for c in samples)
                if measured
                else None
            )
            metrics_source = "Kubernetes Metrics API" if measured else None
            if not measured and name in {"fault-cpu", "fault-memory"}:
                activity = self.service_metrics(name, _request_timeout=2)
                if activity:
                    cpu = activity.get("cpu_mcpu")
                    memory = activity.get("memory_mib")
                    metrics_source = "Worker process telemetry"
            replicas = deployment.spec.replicas or 0
            ready = deployment.status.ready_replicas or 0
            wanted = annotations.get("kubepilot.io/baseline", str(replicas))
            baseline = int(wanted) if wanted.isdecimal() else replicas
            cpu_limit = sum(quantity(c["limits"].get("cpu"), 1000) for c in containers) * replicas
            memory_limit = (
                sum(quantity(c["limits"].get("memory"), 1) / 1048576 for c in containers) * replicas
            )
            workloads.append(
                dict(
                    name=name,
                    ready=ready,
                    replicas=replicas,
                    baseline=baseline,
                    health="healthy"
                    if ready >= baseline and ready > 0
                    else "warning"
                    if ready
                    else "critical",
                    reasons=sorted(reasons),
                    restarts=restarts,
                    depends_on=sorted(
                        set(
                            filter(
                                None,
                                (
                                    entry.strip()
                                    for entry in annotations.get(
                                        "kubepilot.io/depends-on", ""
                                    ).split(",")
                                ),
                            )
                        )
                    ),
                    containers=containers,
                    pods=[
                        {"name": p.metadata.name, "phase": p.status.phase, "node": p.spec.node_name}
                        for p in related
                    ],
                    metrics_source=metrics_source,
                    cpu=cpu,
                    memory=memory,
                    cpu_percent=cpu / cpu_limit * 100 if cpu_limit and cpu is not None else None,
                    memory_percent=memory / memory_limit * 100
                    if memory_limit and memory is not None
                    else None,
                )
            )
        return dict(
            workloads=sorted(workloads, key=lambda w: w["name"]),
            services=[
                {
                    "name": s.metadata.name,
                    "type": s.spec.type,
                    "ports": [p.port for p in s.spec.ports or []],
                }
                for s in services
            ],
            nodes=sorted(
                {n.metadata.name for n in nodes}
                | {p.spec.node_name for p in pods if p.spec.node_name}
            ),
            traffic=traffic if isinstance(traffic, dict) else None,
            events=sorted(
                (
                    {
                        "reason": e.reason or "Event",
                        "type": e.type or "Normal",
                        "target": e.involved_object.name,
                        "count": e.count or 1,
                        "at": str(
                            e.last_timestamp or e.event_time or e.metadata.creation_timestamp
                        ),
                    }
                    for e in events
                ),
                key=lambda event: event["at"],
                reverse=True,
            ),
        )

    def scale(self, target: str, expected: int, desired: int, dry_run: bool):
        for attempt in range(3):
            try:
                return self._scale_once(target, expected, desired, dry_run)
            except ApiException as error:
                if error.status != 409 or attempt == 2:
                    raise

    def _scale_once(self, target: str, expected: int, desired: int, dry_run: bool):
        if (
            self.context != settings.NAMESPACE
            or target not in settings.BASELINES
            or (expected, desired) not in {(0, 1), (1, 0)}
        ):
            raise ValueError("Action outside the lab allowlist.")
        ns = settings.NAMESPACE
        deployment = self.apps.read_namespaced_deployment(target, ns, _request_timeout=4)
        labels = deployment.metadata.labels or {}
        annotations = deployment.metadata.annotations or {}
        if (
            deployment.metadata.namespace != ns
            or labels.get("kubepilot.io/lab") != "true"
            or annotations.get("kubepilot.io/baseline") != str(settings.BASELINES[target])
            or (
                settings.BASELINES[target] == 0
                and labels.get("kubepilot.io/fault-worker") != "true"
            )
        ):
            raise ValueError("Target is missing the required lab identity.")
        if deployment.spec.replicas != expected:
            raise ValueError("Replica count changed. Refresh the plan.")
        if desired:
            if target in settings.TARGETS:
                self.require_capacity(target, scale_up=True)
            containers = deployment.spec.template.spec.containers
            for resource, multiplier, ceiling in (
                ("cpu", 1000, 16000 if target == "fault-capacity" else 250),
                ("memory", 1, 96 * 1048576),
            ):
                requested = sum(
                    quantity((c.resources.requests or {}).get(resource), multiplier)
                    for c in containers
                    if c.resources
                )
                limit = sum(
                    quantity((c.resources.limits or {}).get(resource), multiplier)
                    for c in containers
                    if c.resources
                )
                if not 0 < requested <= limit <= ceiling:
                    raise ValueError(
                        f"Target {resource} requests or limits exceed the lab envelope."
                    )
        # Scale serializes zero as an omitted replicas field. The resource version
        # protects the checked replica count and target identity across any update.
        patch = {
            "metadata": {"resourceVersion": deployment.metadata.resource_version},
            "spec": {"replicas": desired},
        }
        self.apps.patch_namespaced_deployment_scale(
            target,
            ns,
            patch,
            dry_run="All" if dry_run else None,
            _content_type="application/merge-patch+json",
            _request_timeout=5,
        )

    def ready(self, target: str, replicas: int):
        deployment = self.apps.read_namespaced_deployment(
            target, settings.NAMESPACE, _request_timeout=4
        )
        return (
            deployment.spec.replicas == replicas
            and (deployment.status.ready_replicas or 0) == replicas
        )

    def deployment_for_template(self, target):
        if self.context != settings.NAMESPACE or target not in TARGETS:
            raise ValueError("Rollouts are restricted to approved lab Deployments.")
        deployment = self.apps.read_namespaced_deployment(
            target, settings.NAMESPACE, _request_timeout=4
        )
        metadata = deployment.metadata
        template = deployment.spec.template
        labels = metadata.labels or {}
        if (
            metadata.name != target
            or metadata.namespace != settings.NAMESPACE
            or labels.get("kubepilot.io/lab") != "true"
            or labels.get("app") != target
            or deployment.spec.replicas != 1
            or len(template.spec.containers) != 1
            or template.spec.containers[0].name != target
        ):
            raise ValueError("The rollout target does not match the isolated lab identity.")
        return deployment

    def read_template_state(self, deployment):
        metadata = deployment.metadata
        template = deployment.spec.template
        serialized = self.apps.api_client.sanitize_for_serialization(template.spec.containers[0])
        fields = {key: serialized.get(key) for key in FIELD_GROUPS["configuration"]}
        return DeploymentState(
            metadata.uid,
            metadata.generation,
            metadata.resource_version,
            fields,
            template.metadata.annotations or {},
        )

    def template_state(self, target):
        return self.read_template_state(self.deployment_for_template(target))

    def patch_template(self, target, expected, fields, marker, *, dry_run=False):
        for attempt in range(3):
            observed = self.template_state(target)
            if observed.uid != expected.uid or observed.generation != expected.generation:
                raise ValueError("Deployment changed. Preview again before applying.")
            patch = [
                {
                    "op": "test",
                    "path": "/metadata/resourceVersion",
                    "value": observed.resource_version,
                }
            ]
            for field, value in fields.items():
                if field not in FIELD_GROUPS["configuration"]:
                    raise ValueError("Field outside the lab configuration allowlist.")
                path = f"/spec/template/spec/containers/0/{field}"
                if value is not None:
                    patch.append({"op": "add", "path": path, "value": value})
                elif observed.fields[field] is not None:
                    patch.append({"op": "remove", "path": path})
            if marker is not None:
                path = f"/spec/template/metadata/annotations/{ROLLOUT_MARKER.replace('/', '~1')}"
                if not observed.annotations and marker:
                    patch.append(
                        {
                            "op": "add",
                            "path": "/spec/template/metadata/annotations",
                            "value": {ROLLOUT_MARKER: marker},
                        }
                    )
                elif marker:
                    patch.append({"op": "add", "path": path, "value": marker})
                elif ROLLOUT_MARKER in observed.annotations:
                    patch.append({"op": "remove", "path": path})
            try:
                result = self.apps.patch_namespaced_deployment(
                    target,
                    settings.NAMESPACE,
                    patch,
                    dry_run="All" if dry_run else None,
                    _content_type="application/json-patch+json",
                    _request_timeout=5,
                )
                return self.read_template_state(result)
            except ApiException as error:
                if error.status != 409 or attempt == 2:
                    raise RuntimeError("Kubernetes rejected the rollout patch.") from error

    def rollout_ready(self, target, applied):
        deployment = self.deployment_for_template(target)
        status = deployment.status
        return (
            deployment.metadata.uid == applied.uid
            and deployment.metadata.generation == applied.generation
            and (status.observed_generation or 0) >= applied.generation
            and status.updated_replicas == status.ready_replicas == status.available_replicas == 1
            and status.replicas == 1
        )
