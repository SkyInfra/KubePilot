"""Generate the declarative dedicated lab manifests as Kubernetes JSON."""

import json

NAMESPACE = "kubepilot-lab"
DEPENDENCIES = {
    "frontend": ["gateway"],
    "gateway": ["cart", "checkout", "product"],
    "product": [],
    "cart": ["redis"],
    "checkout": ["cart", "product", "payment"],
    "payment": [],
    "redis": [],
    "traffic": ["gateway"],
}

FAULT_WORKLOADS = {
    "invalid-configuration": "fault-config",
    "cpu-overload": "fault-cpu",
    "memory-pressure": "fault-memory",
    "traffic-spike": "fault-traffic",
    "insufficient-capacity": "fault-capacity",
}


def fault_deployment(name):
    labels = {"app": name, "kubepilot.io/lab": "true", "kubepilot.io/fault-worker": "true"}
    cpu = "16" if name == "fault-capacity" else "250m"
    container = {
        "name": name,
        "image": "kubepilot-store:lab",
        "imagePullPolicy": "Never",
        "env": [{"name": "ROLE", "value": name}],
        "resources": {
            "requests": {"cpu": "16" if name == "fault-capacity" else "30m", "memory": "28Mi"},
            "limits": {"cpu": cpu, "memory": "96Mi"},
        },
        "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
    }
    if name == "fault-config":
        container["env"].append(
            {
                "name": "REQUIRED_LAB_CONFIG",
                "valueFrom": {
                    "configMapKeyRef": {
                        "name": "absent-kubepilot-fault-config",
                        "key": "setting",
                    }
                },
            }
        )
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {
            "name": name,
            "namespace": NAMESPACE,
            "labels": labels,
            "annotations": {
                "kubepilot.io/baseline": "0",
                "kubepilot.io/depends-on": "gateway" if name == "fault-traffic" else "",
            },
        },
        "spec": {
            "replicas": 0,
            "selector": {"matchLabels": labels},
            "strategy": {"type": "Recreate"},
            "template": {
                "metadata": {"labels": labels},
                "spec": {
                    "automountServiceAccountToken": False,
                    "containers": [container],
                    "securityContext": {
                        "runAsNonRoot": True,
                        "seccompProfile": {"type": "RuntimeDefault"},
                    },
                },
            },
        },
    }


def manifests():
    resources = [{"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": NAMESPACE}}]
    for name, dependencies in DEPENDENCIES.items():
        labels = {"app": name, "kubepilot.io/lab": "true"}
        metadata = {"name": name, "namespace": NAMESPACE, "labels": labels}
        port = 6379 if name == "redis" else 8080
        probe = (
            {"tcpSocket": {"port": port}}
            if name == "redis"
            else {"httpGet": {"path": "/healthz", "port": port}}
        )
        container = {
            "name": name,
            "image": "redis:7.4-alpine"
            if name == "redis"
            else "kubepilot-store:telemetry"
            if name == "gateway"
            else "kubepilot-store:lab",
            "imagePullPolicy": "IfNotPresent" if name == "redis" else "Never",
            "ports": [{"containerPort": port}],
            "readinessProbe": {**probe, "periodSeconds": 3},
            "resources": {
                "requests": {"cpu": "30m", "memory": "28Mi"},
                "limits": {"cpu": "250m", "memory": "96Mi"},
            },
            "securityContext": {
                "allowPrivilegeEscalation": False,
                "capabilities": {"drop": ["ALL"]},
            },
        }
        if name == "redis":
            container["args"] = ["redis-server", "--save", "", "--appendonly", "no"]
            container["securityContext"]["runAsUser"] = 999
        else:
            container["env"] = [{"name": "ROLE", "value": name}]
        resources.append(
            {
                "apiVersion": "apps/v1",
                "kind": "Deployment",
                "metadata": {
                    **metadata,
                    "annotations": {
                        "kubepilot.io/depends-on": ",".join(dependencies),
                        "kubepilot.io/baseline": "1",
                    },
                },
                "spec": {
                    "replicas": 1,
                    "selector": {"matchLabels": labels},
                    "template": {
                        "metadata": {"labels": labels},
                        "spec": {
                            "automountServiceAccountToken": False,
                            "containers": [container],
                            "securityContext": {
                                "runAsNonRoot": True,
                                "seccompProfile": {"type": "RuntimeDefault"},
                            },
                        },
                    },
                },
            }
        )
        if name != "traffic":
            resources.append(
                {
                    "apiVersion": "v1",
                    "kind": "Service",
                    "metadata": metadata,
                    "spec": {"selector": labels, "ports": [{"port": port}]},
                }
            )
    resources.extend(fault_deployment(name) for name in FAULT_WORKLOADS.values())
    resources.extend(
        {
            "apiVersion": "v1",
            "kind": "Service",
            "metadata": {"name": name, "namespace": NAMESPACE},
            "spec": {
                "selector": {"app": name, "kubepilot.io/fault-worker": "true"},
                "ports": [{"port": 8080}],
            },
        }
        for name in ("fault-cpu", "fault-memory")
    )
    return {"apiVersion": "v1", "kind": "List", "items": resources}


if __name__ == "__main__":
    print(json.dumps(manifests(), indent=2))
