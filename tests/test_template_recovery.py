from dataclasses import replace

import pytest

from kubepilot import config
from kubepilot.storage import Storage
from kubepilot.template_recovery import (
    BASELINE,
    ROLLOUT_MARKER,
    DeploymentState,
    TemplateRecovery,
    validate_resources,
)


class FakeKubernetes:
    def __init__(self):
        self.state = {
            name: DeploymentState(name, 1, "1", BASELINE[name].copy(), {}) for name in BASELINE
        }
        self.applied = []

    def ready(self, target, replicas):
        return replicas == 1

    def require_capacity(self, target, proposal):
        return {"allowed": True}

    def template_state(self, name):
        return self.state[name]

    def patch_template(self, target, expected, fields, marker, *, dry_run=False):
        original = self.state[target]
        assert original.generation == expected.generation
        annotations = original.annotations.copy()
        if marker:
            annotations[ROLLOUT_MARKER] = marker
        elif marker == "":
            annotations.pop(ROLLOUT_MARKER)
        current = replace(
            original,
            generation=original.generation + 1,
            annotations=annotations,
            fields=original.fields | fields,
        )
        if not dry_run:
            self.state[target] = current
            self.applied.append(target)
        return current

    def rollout_ready(self, target, deployment):
        return self.state[target] == deployment


@pytest.fixture
def recovery(tmp_path, monkeypatch):
    from kubepilot.recovery import Recovery

    monkeypatch.setattr(config, "MODE", "manual")
    return Recovery(Storage(f"sqlite:///{tmp_path / 'rollouts.sqlite'}"), FakeKubernetes())


def test_configuration_plan_is_dependency_ordered_and_requires_approval(recovery):
    templates = TemplateRecovery(recovery)
    for target, state in recovery.kube.state.items():
        recovery.kube.state[target] = replace(state, fields=state.fields | {"env": []})
    preview = templates.preview("configuration", ["checkout", "payment"])
    assert [step["target"] for step in preview["steps"]] == ["payment", "checkout"]
    assert not recovery.kube.applied
    with pytest.raises(ValueError, match="explicitly approve"):
        templates.execute(preview["plan_id"], False)
    outcome = templates.execute(preview["plan_id"], True)
    assert outcome["verified"]
    assert recovery.kube.applied == ["payment", "checkout"]
    with pytest.raises(ValueError, match="fresh rollout"):
        templates.execute(preview["plan_id"], True)


def test_stale_and_unauthorized_rollouts_are_rejected(recovery):
    templates = TemplateRecovery(recovery)
    preview = templates.preview("reschedule", ["payment"])
    original = recovery.kube.state["payment"]
    recovery.kube.state["payment"] = replace(original, generation=2)
    with pytest.raises(ValueError, match="changed after preview"):
        templates.execute(preview["plan_id"], True)
    with pytest.raises(ValueError, match="approved lab action"):
        templates.preview("reschedule", ["gateway"])
    assert not recovery.kube.applied


def test_unverified_reschedule_rolls_back_and_verifies(recovery, monkeypatch):
    templates = TemplateRecovery(recovery)
    preview = templates.preview("reschedule", ["payment"])
    monkeypatch.setattr(templates, "verify", lambda step, applied: not applied.annotations)
    outcome = templates.execute(preview["plan_id"], True)
    assert not outcome["verified"]
    assert outcome["steps"][0]["rollback"] == "rollback verified"
    assert recovery.kube.state["payment"].annotations == {}
    assert recovery.kube.applied == ["payment", "payment"]


def test_recovery_resource_envelope_checks_both_dimensions():
    with pytest.raises(ValueError, match="memory"):
        validate_resources(
            {
                "resources": {
                    "requests": {"cpu": "30m", "memory": "110Mi"},
                    "limits": {"cpu": "250m", "memory": "128Mi"},
                }
            }
        )


def test_rollout_retries_conflicts_at_most_three_times(monkeypatch):
    from kubernetes.client.exceptions import ApiException

    from kubepilot.kube import Kubernetes

    live = object.__new__(Kubernetes)
    observed = DeploymentState("lab-payment", 4, "7", {}, {})
    monkeypatch.setattr(live, "template_state", lambda target: observed)
    calls = []

    class Conflict:
        def patch_namespaced_deployment(self, *args, **kwargs):
            calls.append(args)
            raise ApiException(status=409)

    live.apps = Conflict()
    with pytest.raises(RuntimeError, match="rejected"):
        live.patch_template("payment", observed, {}, "restart")
    assert len(calls) == 3
