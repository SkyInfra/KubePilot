from kubepilot.capacity import capacity_report, pod_resources


def node(name="worker", cpu="1", memory="1Gi", labels=None, taints=None):
    return {
        "metadata": {"name": name, "labels": labels or {}},
        "status": {
            "allocatable": {"cpu": cpu, "memory": memory, "pods": "10"},
            "conditions": [{"type": "Ready", "status": "True"}],
        },
        "spec": {"taints": taints or []},
    }


def container(cpu="100m", memory="96Mi"):
    resources = {"cpu": cpu, "memory": memory}
    return {"name": "payment", "resources": {"requests": resources, "limits": resources}}


def target(**pod_fields):
    return {
        "metadata": {"annotations": {"kubepilot.io/baseline": "1"}},
        "status": {"availableReplicas": 1},
        "spec": {"replicas": 1, "template": {"spec": {"containers": [container()], **pod_fields}}},
    }


def test_live_capacity_csp_rejects_allocations_across_namespaces():
    existing = {
        "metadata": {"namespace": "kube-system"},
        "spec": {"nodeName": "worker", "containers": [container("950m", "400Mi")]},
        "status": {"phase": "Running"},
    }
    result = capacity_report([node()], [existing], [], [], target())
    assert not result["allowed"]
    assert result["nodes"][0]["cpu_available_m"] == 50
    assert "Insufficient scheduling capacity" in result["reasons"][0]
    existing["status"]["phase"] = "Succeeded"
    assert capacity_report([node()], [existing], [], [], target())["allowed"]


def test_quota_limit_range_and_minimum_replicas_block_surge():
    quota = {
        "metadata": {"name": "compute"},
        "spec": {"hard": {"requests.cpu": "1000m"}},
        "status": {"hard": {"requests.cpu": "1000m"}, "used": {"requests.cpu": "950m"}},
    }
    ranges = [{"spec": {"limits": [{"type": "Container", "max": {"memory": "64Mi"}}]}}]
    blocked = capacity_report([node()], [], [quota], ranges, target())
    assert any("Quota compute" in reason for reason in blocked["reasons"])
    assert any("LimitRange" in reason for reason in blocked["reasons"])
    deployment = target()
    deployment["spec"]["strategy"] = {
        "type": "RollingUpdate",
        "rollingUpdate": {
            "maxSurge": 1,
            "maxUnavailable": 1,
        },
    }
    blocked = capacity_report([node()], [], [], [], deployment)
    assert not blocked["allowed"]
    assert "fewer than 1 ready" in blocked["reasons"][0]


def test_required_placement_excludes_incompatible_and_tainted_nodes():
    affinity = {
        "nodeAffinity": {
            "requiredDuringSchedulingIgnoredDuringExecution": {
                "nodeSelectorTerms": [
                    {"matchExpressions": [{"key": "disk", "operator": "In", "values": ["ssd"]}]}
                ]
            }
        }
    }
    deployment = target(affinity=affinity)
    nodes = [
        node("other"),
        node(
            "ssd",
            labels={"disk": "ssd"},
            taints=[
                {"key": "dedicated", "value": "stateful", "effect": "NoSchedule"},
            ],
        ),
    ]
    blocked = capacity_report(nodes, [], [], [], deployment)
    assert not blocked["allowed"]
    assert "affinity" in blocked["nodes"][0]["reasons"][0]
    deployment["spec"]["template"]["spec"]["tolerations"] = [
        {"key": "dedicated", "operator": "Equal", "value": "stateful", "effect": "NoSchedule"}
    ]
    assert capacity_report(nodes, [], [], [], deployment)["allowed"]


def test_pod_requests_have_init_peaks_sidecars_and_overhead():
    sidecar = container("100m", "32Mi") | {"restartPolicy": "Always"}
    setup = container("400m", "200Mi")
    resources = pod_resources(
        {
            "containers": [container("200m")],
            "initContainers": [sidecar, setup],
            "overhead": {"cpu": "10m", "memory": "8Mi"},
        },
        "requests",
    )
    assert resources["cpu"] * 1000 == 510
    assert resources["memory"] / 1048576 == 240
