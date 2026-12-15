"""Run a safe rollout failure against the approved live payment deployment."""

import argparse
import json
from pathlib import Path
from time import monotonic, sleep

from kubepilot.config import NAMESPACE
from kubepilot.kube import Kubernetes
from kubepilot.recovery import Recovery
from kubepilot.storage import Storage
from kubepilot.template_recovery import (
    FIELD_GROUPS,
    ROLLOUT_MARKER,
    TemplateRecovery,
    restore_fields,
)

TARGET = "payment"
GATE = {"conditionType": "kubepilot.io/verification-ready"}
GATE_PATH = "/spec/template/spec/readinessGates"
MARKER_PATH = "/spec/template/metadata/annotations/" + ROLLOUT_MARKER.replace("/", "~1")


def write_marker(value):
    return (
        {"op": "add", "path": MARKER_PATH, "value": value}
        if value
        else {"op": "remove", "path": MARKER_PATH}
    )


def gate_installed(deployment):
    return [
        {"conditionType": gate.condition_type}
        for gate in deployment.spec.template.spec.readiness_gates or []
    ] == [GATE]


def await_clean(kube, original):
    deadline = monotonic() + 35
    while monotonic() < deadline:
        deployment = kube.deployment_for_template(TARGET)
        state = kube.read_template_state(deployment)
        if (
            state.uid == original.uid
            and not gate_installed(deployment)
            and state.fields == original.fields
            and state.annotations == original.annotations
            and kube.rollout_ready(TARGET, state)
        ):
            return True
        sleep(1)
    return False


def evidence(kube):
    candidates = kube.core.list_namespaced_pod(
        NAMESPACE, label_selector="app=payment", _request_timeout=4
    ).items
    failed, retained = False, 0
    for item in candidates:
        conditions = {entry.type: entry.status for entry in item.status.conditions or []}
        gated = any(
            gate.condition_type == GATE["conditionType"] for gate in item.spec.readiness_gates or []
        )
        failed |= (
            gated
            and conditions.get("ContainersReady") == "True"
            and conditions.get("Ready") == "False"
        )
        if not gated and conditions.get("Ready") == "True" and not item.metadata.deletion_timestamp:
            retained += 1
    return failed, retained


def run(store):
    kube = Kubernetes(NAMESPACE)
    original_deployment = kube.deployment_for_template(TARGET)
    original = kube.read_template_state(original_deployment)
    rolling = original_deployment.spec.strategy.rolling_update
    if (
        original_deployment.spec.strategy.type != "RollingUpdate"
        or str(rolling.max_unavailable) not in {"0", "0%", "25%"}
        or original_deployment.spec.template.spec.readiness_gates
        or not kube.rollout_ready(TARGET, original)
        or restore_fields(TARGET, "configuration", original.fields)
    ):
        raise RuntimeError(
            "The experiment requires the original healthy one-replica payment template."
        )
    recovery = Recovery(store, kube)
    previous_stop = recovery.stopped
    recovery.mode = "manual"
    if recovery.pending(include_failed=True):
        raise RuntimeError("Restore pending experiments before starting a rollout failure.")
    rollout = TemplateRecovery(recovery)
    plan_id = ""
    observations = {"failed_gate_observed": False, "minimum_retained_ready": 1}
    patch_deployment = kube.apps.patch_namespaced_deployment
    real_verify = rollout.verify

    def with_readiness_gate(name, namespace, patch, **kwargs):
        if name != TARGET or namespace != NAMESPACE:
            raise RuntimeError("Test adapter target outside the approved rollout fixture.")
        marker = next(
            (
                item.get("value")
                if item["path"] == MARKER_PATH
                else item.get("value", {}).get(ROLLOUT_MARKER)
                for item in patch
                if item["path"] in {MARKER_PATH, "/spec/template/metadata/annotations"}
            ),
            None,
        )
        if marker == plan_id:
            patch = [*patch, {"op": "add", "path": GATE_PATH, "value": [GATE]}]
        elif gate_installed(kube.deployment_for_template(TARGET)):
            patch = [
                *patch,
                {"op": "test", "path": GATE_PATH, "value": [GATE]},
                {"op": "remove", "path": GATE_PATH},
            ]
        return patch_deployment(name, namespace, patch, **kwargs)

    def verify_fixture(step, applied, **kwargs):
        if applied.annotations.get(ROLLOUT_MARKER) != plan_id:
            return real_verify(step, applied, **kwargs)
        deadline = monotonic() + 18
        while monotonic() < deadline:
            if recovery.stopped:
                return False
            failed, healthy = evidence(kube)
            observations["failed_gate_observed"] |= failed
            observations["minimum_retained_ready"] = min(
                observations["minimum_retained_ready"], healthy
            )
            if kube.rollout_ready(TARGET, applied):
                return True
            if failed:
                return False
            sleep(0.5)
        return False

    try:
        preview = rollout.preview("reschedule", [TARGET])
        plan_id = preview["plan_id"]
        recovery.emergency_stop(True)
        try:
            rollout.execute(plan_id, True)
        except ValueError:
            observations["emergency_stop_rejected"] = (
                kube.template_state(TARGET).generation == original.generation
            )
        else:
            raise RuntimeError("Emergency stop failed to reject the validated mutation.")
        if not observations["emergency_stop_rejected"]:
            raise RuntimeError("Payment changed during the emergency-stop test.")
        recovery.emergency_stop(False)
        kube.apps.patch_namespaced_deployment = with_readiness_gate
        rollout.verify = verify_fixture
        started = monotonic()
        outcome = rollout.execute(plan_id, True)
        elapsed = round(monotonic() - started, 3)
        audit = [
            row["status"]
            for row in reversed(store.recent("audit", 100))
            if row.get("plan_id") == plan_id
        ]
        expected = [
            "validated",
            "applying",
            "applied",
            "rollout unverified",
            "rollback applied",
            "rollback verified",
        ]
        if outcome["verified"] or outcome["steps"][0].get("rollback") != "rollback verified":
            raise RuntimeError("Failure did not enter and verify rollback.")
        if (
            audit != expected
            or not observations["failed_gate_observed"]
            or not observations["minimum_retained_ready"]
        ):
            raise RuntimeError(
                "The real failure, continuous availability, or audit sequence was not verified."
            )
    finally:
        try:
            current = kube.deployment_for_template(TARGET)
            state = kube.read_template_state(current)
            if (
                plan_id
                and state.uid == original.uid
                and gate_installed(current)
                and state.annotations.get(ROLLOUT_MARKER) == plan_id
            ):
                patch = [
                    {
                        "op": "test",
                        "path": "/metadata/resourceVersion",
                        "value": state.resource_version,
                    },
                    {"op": "test", "path": GATE_PATH, "value": [GATE]},
                    {"op": "remove", "path": GATE_PATH},
                    write_marker(original.annotations.get(ROLLOUT_MARKER)),
                ]
                patch_deployment(
                    TARGET,
                    NAMESPACE,
                    patch,
                    _content_type="application/json-patch+json",
                    _request_timeout=5,
                )
            clean = await_clean(kube, original)
        finally:
            recovery.emergency_stop(previous_stop)
        if not clean:
            raise RuntimeError("Payment cleanup could not be verified.")
    return {
        "preflight": preview,
        "outcome": outcome,
        "observations": observations,
        "audit": audit,
        "seconds_to_rollback_verification": elapsed,
        "cleanup_verified": clean,
        "emergency_stop_restored": previous_stop,
        "configuration_fields": list(FIELD_GROUPS["configuration"]),
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--approved-live", action="store_true")
    cli.add_argument("--database", default="sqlite:///artifacts/live.sqlite3")
    cli.add_argument("--output", type=Path, required=True)
    args = cli.parse_args()
    if not args.approved_live:
        cli.error("Operator approval is required for the live payment rollback experiment.")
    args.output.write_text(json.dumps(run(Storage(args.database)), indent=2) + "\n")
    print(args.output)
