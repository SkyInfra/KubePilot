"""Conservative, read-only Kubernetes scheduling feasibility for lab recovery."""

from collections import Counter
from decimal import ROUND_CEILING, Decimal

from kubernetes.utils.quantity import parse_quantity

RESOURCES = ("cpu", "memory")


def quantity(data, name):
    return parse_quantity((data or {}).get(name, "0"))


def pod_resources(spec, kind):
    """Aggregate effective CPU/memory, including restartable init sidecars and overhead."""
    payload = {}
    app = spec.get("containers", [])
    init = spec.get("initContainers", [])
    for name in RESOURCES:

        def amount(container, name=name):
            return quantity(container.get("resources", {}).get(kind), name)

        pod_level = spec.get("resources", {}).get(kind, {})
        if name in pod_level:
            value = quantity(pod_level, name)
        else:
            sidecars = peak = Decimal(0)
            for container in init:
                value = amount(container)
                if container.get("restartPolicy") == "Always":
                    sidecars += value
                    value = Decimal(0)
                peak = max(peak, sidecars + value)
            value = max(peak, sum(map(amount, app), sidecars))
            if kind == "limits" and any(amount(container) == 0 for container in app + init):
                value = Decimal(0)
        payload[name] = (
            value + quantity(spec.get("overhead"), name) if value or kind == "requests" else value
        )
    return payload


def rollout_slots(deployment, scale_up=False):
    spec = deployment["spec"]
    desired = spec.get("replicas", 1)
    minimum = int(deployment["metadata"].get("annotations", {}).get("kubepilot.io/baseline", "1"))
    if scale_up:
        return max(minimum - desired, 0), []
    strategy = spec.get("strategy", {})
    surge = strategy.get("rollingUpdate", {}).get("maxSurge", "25%")
    if isinstance(surge, str) and surge.endswith("%"):
        surge = int((Decimal(surge[:-1]) * desired / 100).to_integral_value(rounding=ROUND_CEILING))
    surge = int(surge)
    if strategy.get("type", "RollingUpdate") != "RollingUpdate" or surge < 1:
        return 0, ["Rollout requires a surge slot to retain the minimum ready replicas."]
    unavailable = strategy.get("rollingUpdate", {}).get("maxUnavailable", "25%")
    if isinstance(unavailable, str) and unavailable.endswith("%"):
        unavailable = int(Decimal(unavailable[:-1]) * desired / 100)
    if desired - int(unavailable) < minimum:
        return 0, [f"Rollout strategy would permit fewer than {minimum} ready replicas."]
    if deployment.get("status", {}).get("availableReplicas", 0) < minimum and int(unavailable):
        return 0, ["A degraded deployment must use a no-unavailability replacement strategy."]
    return min(surge, desired), []


def selector_term(term, labels, fields):
    expressions = [(item, labels) for item in term.get("matchExpressions", [])]
    expressions += [(item, fields) for item in term.get("matchFields", [])]
    if not expressions:
        return False
    for item, values in expressions:
        key, op = item["key"], item["operator"]
        options = item.get("values", [])
        candidate = values.get(key)
        if op in {"Gt", "Lt"}:
            try:
                comparison = int(candidate) - int(options[0])
                valid = comparison > 0 if op == "Gt" else comparison < 0
            except (ValueError, TypeError, IndexError):
                valid = False
        else:
            valid = {
                "In": candidate in options,
                "NotIn": candidate not in options,
                "Exists": candidate is not None,
                "DoesNotExist": candidate is None,
            }.get(op, False)
        if not valid:
            return False
    return True


def placement_reasons(node, pod):
    spec = node.get("spec", {})
    status = node.get("status", {})
    metadata = node["metadata"]
    name, labels = metadata["name"], metadata.get("labels", {})
    reasons = []
    if spec.get("unschedulable") or not any(
        c["type"] == "Ready" and c["status"] == "True" for c in status.get("conditions", [])
    ):
        reasons.append("Node is not Ready or is cordoned.")
    if pod.get("nodeName") and not pod.get("nodeName") == name:
        reasons.append("Pod is pinned to another node.")
    if any(labels.get(key) != value for key, value in pod.get("nodeSelector", {}).items()):
        reasons.append("Node selector does not match.")
    affinity = pod.get("affinity", {})
    required = affinity.get("nodeAffinity", {}).get(
        "requiredDuringSchedulingIgnoredDuringExecution"
    )
    if required is not None and not any(
        selector_term(term, labels, {"metadata.name": name})
        for term in required.get("nodeSelectorTerms", [])
    ):
        reasons.append("Required node affinity does not match.")
    for taint in spec.get("taints", []):
        effect = taint.get("effect")
        tolerates = any(
            tol.get("effect", "") in {"", effect}
            and (
                (tol.get("operator") == "Exists" and tol.get("key", "") in {"", taint["key"]})
                or (
                    tol.get("operator", "Equal") == "Equal"
                    and tol.get("key") == taint["key"]
                    and tol.get("value", "") == taint.get("value", "")
                )
            )
            for tol in pod.get("tolerations", [])
        )
        if effect in {"NoSchedule", "NoExecute"} and not tolerates:
            reasons.append(f"Untolerated {effect} taint: {taint['key']}.")
    return reasons


def capacity_report(nodes, pods, quotas, ranges, deployment, proposal=None, *, scale_up=False):
    spec = deployment["spec"]
    pod = spec["template"]["spec"]
    if proposal is not None:
        from copy import deepcopy

        pod = deepcopy(pod)
        pod["containers"][0]["resources"] = proposal
    slots, reasons = rollout_slots(deployment, scale_up)
    requests, limits = pod_resources(pod, "requests"), pod_resources(pod, "limits")
    affinity = pod.get("affinity", {})
    if (
        any(
            affinity.get(key, {}).get("requiredDuringSchedulingIgnoredDuringExecution")
            for key in ("podAffinity", "podAntiAffinity")
        )
        or any(
            rule.get("whenUnsatisfiable") == "DoNotSchedule"
            for rule in pod.get("topologySpreadConstraints", [])
        )
        or any(pod.get(key) for key in ("runtimeClassName", "resourceClaims", "schedulingGates"))
        or pod.get("schedulerName", "default-scheduler") != "default-scheduler"
        or any(volume.get("persistentVolumeClaim") for volume in pod.get("volumes", []))
        or any(
            port.get("hostPort")
            for container in pod["containers"]
            for port in container.get("ports", [])
        )
    ):
        reasons.append("The pod has scheduling constraints outside this lab capacity model.")
    for cr in pod.get("containers", []) + pod.get("initContainers", []):
        for kind in ("requests", "limits"):
            if set(cr.get("resources", {}).get(kind, {})) - set(RESOURCES):
                reasons.append("The pod requests resources outside the CPU and memory model.")
        for limits_object in ranges:
            for row in limits_object.get("spec", {}).get("limits", []):
                if row["type"] not in {"Container", "Pod"}:
                    continue
                for name in RESOURCES:
                    low = (
                        quantity(cr.get("resources", {}).get("requests"), name)
                        if row["type"] == "Container"
                        else requests[name]
                    )
                    high = (
                        quantity(cr.get("resources", {}).get("limits"), name)
                        if row["type"] == "Container"
                        else limits[name]
                    )
                    min_value = quantity(row.get("min"), name)
                    max_value = quantity(row.get("max"), name)
                    ratio = quantity(row.get("maxLimitRequestRatio"), name)
                    if (
                        low < min_value
                        or (max_value and (not high or high > max_value))
                        or (ratio and (not low or not high or high / low > ratio))
                    ):
                        reasons.append(f"LimitRange rejects proposed {name} requests or limits.")
    demand = {"pods": 1, "count/pods": 1, "count/replicasets.apps": int(not scale_up)}
    for name in RESOURCES:
        if requests[name] <= 0 or limits[name] < requests[name]:
            reasons.append(
                f"Proposed {name} requires a positive request and a limit at least as large."
            )
        demand[name] = demand[f"requests.{name}"] = requests[name]
        demand[f"limits.{name}"] = limits[name]
    quota_rows = []
    for quota in quotas:
        name = quota["metadata"]["name"]
        spec = quota.get("spec", {})
        status = quota.get("status", {})
        if spec.get("scopes") or spec.get("scopeSelector"):
            reasons.append(f"Scoped quota {name} requires a scheduler-side capacity decision.")
            continue
        for key in set(status.get("hard", {})) & set(demand):
            hard = quantity(status["hard"], key)
            used = quantity(status.get("used"), key)
            extra = demand[key] * (1 if key == "count/replicasets.apps" else slots)
            quota_rows.append(
                {
                    "quota": name,
                    "resource": key,
                    "remaining": float(hard - used),
                    "additional": float(extra),
                }
            )
            if key not in status.get("used", {}) or used + extra > hard:
                reasons.append(f"Quota {name} cannot admit the additional {key}.")
        if set(spec.get("hard", {})) & set(demand) - set(status.get("hard", {})):
            reasons.append(f"Quota {name} is awaiting usage reconciliation.")

    reserved = {}
    for item in pods:
        node_name = item.get("spec", {}).get("nodeName")
        if not node_name or item.get("status", {}).get("phase") in {"Succeeded", "Failed"}:
            continue
        totals = reserved.setdefault(node_name, Counter())
        totals.update(pod_resources(item["spec"], "requests"))
        totals["pods"] += 1

    rows, eligible_slots = [], 0
    for node in nodes:
        name = node["metadata"]["name"]
        node_reasons = placement_reasons(node, pod)
        allocatable = node.get("status", {}).get("allocatable", {})
        free = {
            key: max(0, quantity(allocatable, key) - reserved.get(name, {}).get(key, 0))
            for key in (*RESOURCES, "pods")
        }
        fits = min(
            (int(free[n] // requests[n]) if requests[n] > 0 else 0 for n in RESOURCES), default=0
        )
        fits = min(fits, int(free["pods"]))
        if not fits:
            node_reasons.append("Insufficient allocatable capacity after existing pod requests.")
        if not node_reasons:
            eligible_slots += fits
        rows.append(
            {
                "name": name,
                "cpu_allocatable_m": float(quantity(allocatable, "cpu") * 1000),
                "memory_allocatable_mib": float(quantity(allocatable, "memory") / 1048576),
                "cpu_available_m": float(free["cpu"] * 1000),
                "memory_available_mib": float(free["memory"] / 1048576),
                "pods_available": int(free["pods"]),
                "fits": fits if not node_reasons else 0,
                "reasons": node_reasons,
            }
        )
    if slots > eligible_slots:
        reasons.append(
            f"Insufficient scheduling capacity: {slots} additional pod(s) required, {eligible_slots} fit."
        )
    return {
        "allowed": not reasons,
        "reasons": list(dict.fromkeys(reasons)),
        "nodes": rows,
        "required_pods": slots,
        "eligible_slots": eligible_slots,
        "quotas": quota_rows,
        "request_cpu_m": float(requests["cpu"] * 1000),
        "request_memory_mib": float(requests["memory"] / 1048576),
    }
