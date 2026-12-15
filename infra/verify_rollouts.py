"""Exercise dedicated lab rollout plans with bounded, reversible fixtures."""

import argparse
import json
import time
from pathlib import Path

from kubepilot.template_recovery import BASELINE

from .lab_config import CONTEXT, kubectl
from .verify_lab import call, wait_for

NAMESPACE = CONTEXT


def deployment(name):
    return json.loads(kubectl("-n", NAMESPACE, "get", "deployment", name, "-o", "json"))


def patch(name, field, value):
    if name not in BASELINE or field not in {"image", "env", "resources"}:
        raise ValueError("Fixture outside the dedicated rollout allowlist.")
    observed = deployment(name)
    if observed["metadata"]["labels"].get("kubepilot.io/lab") != "true":
        raise ValueError("Expected a labeled lab target.")
    edits = [
        {
            "op": "test",
            "path": "/metadata/resourceVersion",
            "value": observed["metadata"]["resourceVersion"],
        },
        {"op": "add", "path": f"/spec/template/spec/containers/0/{field}", "value": value},
    ]
    kubectl("-n", NAMESPACE, "patch", "deployment", name, "--type=json", "-p", json.dumps(edits))


def restore_baselines(changes):
    for name, field in changes:
        for attempt in range(4):
            try:
                if (
                    deployment(name)["spec"]["template"]["spec"]["containers"][0].get(field)
                    != BASELINE[name][field]
                ):
                    patch(name, field, BASELINE[name][field])
                break
            except Exception:
                if attempt == 3:
                    raise
                time.sleep(0.5)
    for name in {target for target, _ in changes}:
        kubectl("-n", NAMESPACE, "rollout", "status", f"deployment/{name}", "--timeout=45s")


def preview_and_apply(action, targets):
    preview = call("recovery/template/preview", {"action": action, "targets": targets})
    started = time.monotonic()
    result = call(
        "recovery/template/apply", {"plan_id": preview["plan_id"], "approved": True}, timeout=75
    )
    if not result["verified"]:
        raise RuntimeError(f"Rollout verification failed: {result}")
    return {
        "preview": preview,
        "steps": result["steps"],
        "seconds_to_verified": round(time.monotonic() - started, 3),
    }


def run():
    initial = call("recovery")
    if initial["pending"]:
        raise RuntimeError("Cleanup pending experiments before rollout validation.")
    results = {}
    changed = []
    try:
        if initial["stopped"]:
            call("emergency-stop", {"stopped": False})
        changes = [("payment", "image", "kubepilot-store:unavailable-lab-fixture")]
        changed.extend(changes)
        started = time.monotonic()
        patch(*changes[0])
        wait_for(
            lambda snap: any(
                row["target"] == "payment" and "ImagePullBackOff" in row["evidence"]
                for row in snap["incidents"]
            ),
            timeout=20,
        )
        detection = round(time.monotonic() - started, 3)
        diagnosis = call("knowledge")
        hypotheses = [
            item for item in diagnosis["result"]["hypotheses"] if item["service"] == "payment"
        ]
        if not hypotheses:
            raise RuntimeError("Prolog produced no payment image hypothesis.")
        time.sleep(8)
        native = deployment("payment")
        observed_image = native["spec"]["template"]["spec"]["containers"][0]["image"]
        if observed_image != changes[0][2]:
            raise RuntimeError(
                "The native observation window did not retain equivalent image drift."
            )
        results["image"] = {
            "seconds_to_detection": detection,
            "diagnosis": hypotheses,
            "native_controller_window_seconds": 8,
            "native_corrected_image": False,
            "native_available_replicas": native["status"].get("availableReplicas", 0),
            **preview_and_apply("image", ["payment"]),
        }

        changes = [
            (
                "payment",
                "resources",
                {
                    "requests": {"cpu": "40m", "memory": "32Mi"},
                    "limits": {"cpu": "300m", "memory": "96Mi"},
                },
            )
        ]
        changed.extend(changes)
        patch(*changes[0])
        results["resources"] = preview_and_apply("resources", ["payment"])
        changes = [
            ("payment", "env", [{"name": "ROLE", "value": "product"}]),
            ("checkout", "env", [{"name": "ROLE", "value": "product"}]),
        ]
        changed.extend(changes)
        for change in changes:
            patch(*change)
        results["configuration"] = preview_and_apply("configuration", ["checkout", "payment"])
        assert [row["target"] for row in results["configuration"]["steps"]] == [
            "payment",
            "checkout",
        ]

        generation = deployment("payment")["metadata"]["generation"]
        results["reschedule"] = preview_and_apply("reschedule", ["payment"])
        assert deployment("payment")["metadata"]["generation"] > generation
        return results
    finally:
        try:
            restore_baselines(list(dict.fromkeys((name, field) for name, field, _ in changed)))
        finally:
            if initial["stopped"]:
                call("emergency-stop", {"stopped": True})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.write_text(json.dumps(run(), indent=2) + "\n")
    print(args.output)
