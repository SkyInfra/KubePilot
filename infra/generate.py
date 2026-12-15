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
            "image": "redis:7.4-alpine" if name == "redis" else "kubepilot-store:lab",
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
    return {"apiVersion": "v1", "kind": "List", "items": resources}


if __name__ == "__main__":
    print(json.dumps(manifests(), indent=2))
