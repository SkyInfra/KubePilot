"""Short-lived, dependency-ordered rollout plans from checked-in lab templates."""

from dataclasses import dataclass
from threading import Lock
from time import monotonic, sleep
from uuid import uuid4

from kubernetes.client.exceptions import ApiException
from kubernetes.utils.quantity import parse_quantity

from infra.generate import DEPENDENCIES, manifests

from .search import recovery_search

TARGETS = frozenset({"payment", "checkout"})
FIELD_GROUPS = {
    "image": ("image", "imagePullPolicy"),
    "resources": ("resources",),
    "configuration": (
        "image",
        "imagePullPolicy",
        "resources",
        "env",
        "envFrom",
        "command",
        "args",
        "workingDir",
        "readinessProbe",
    ),
    "reschedule": (),
}
BASELINE = {
    item["metadata"]["name"]: item["spec"]["template"]["spec"]["containers"][0]
    for item in manifests()["items"]
    if item["kind"] == "Deployment" and item["metadata"]["name"] in TARGETS
}
ROLLOUT_MARKER = "kubepilot.io/reschedule"


@dataclass(frozen=True)
class DeploymentState:
    uid: str
    generation: int
    resource_version: str
    fields: dict
    annotations: dict


def contains(observed, expected):
    if isinstance(expected, dict):
        return isinstance(observed, dict) and all(
            contains(observed.get(key), value) for key, value in expected.items()
        )
    return observed == expected


def restore_fields(target, action, observed):
    fields = FIELD_GROUPS["configuration"]
    baseline = BASELINE[target]
    changed = {
        key: baseline.get(key)
        for key in FIELD_GROUPS[action]
        if not contains(observed.get(key), baseline.get(key))
    }
    if action != "configuration" and any(
        not contains(observed.get(key), baseline.get(key))
        for key in fields
        if key not in FIELD_GROUPS[action]
    ):
        raise ValueError("Additional configuration drift requires a configuration plan.")
    return changed


@dataclass
class Step:
    target: str
    observed: DeploymentState
    fields: dict
    restart: bool


@dataclass
class Plan:
    identifier: str
    action: str
    deadline: float
    steps: list[Step]
    search: dict


def validate_resources(fields):
    resources = fields.get("resources") or {}
    for name, ceiling in (("cpu", "250m"), ("memory", "96Mi")):
        requested = parse_quantity(resources.get("requests", {}).get(name, "0"))
        limit = parse_quantity(resources.get("limits", {}).get(name, "0"))
        if not 0 < requested <= limit <= parse_quantity(ceiling):
            raise ValueError(f"Proposed {name} resources exceed the lab rollout envelope.")


class TemplateRecovery:
    def __init__(self, recovery):
        self.recovery = recovery
        self.plans: dict[str, Plan] = {}
        self.execution_lock = Lock()

    @property
    def kube(self):
        return self.recovery.kube

    def audit(self, plan, target, status):
        return self.recovery.storage.add(
            "audit",
            {
                "target": target,
                "source": "template recovery",
                "action": plan.action,
                "plan_id": plan.identifier,
                "status": status,
                "dry_run": status == "validated",
            },
        )

    def verify_providers(self, target, ordered_targets):
        for provider in DEPENDENCIES[target]:
            if provider not in ordered_targets and not self.kube.ready(provider, 1):
                raise ValueError(f"Required dependency {provider} is not ready.")

    def preview(self, action, targets):
        with self.recovery.lock:
            if action not in FIELD_GROUPS or not targets or set(targets) - TARGETS:
                raise ValueError("Choose an approved lab action and workload.")
            if len(set(targets)) != len(targets):
                raise ValueError("Choose each workload once.")
            for target in targets:
                self.recovery.authorize(target, False, True, allowed=TARGETS)
            result = recovery_search(DEPENDENCIES, targets, "A*")
            if not result["found"]:
                raise ValueError("Dependencies prevent ordering the requested changes.")
            order = [
                next(iter(set(left) - set(right)))
                for left, right in zip(result["path"][:-1], result["path"][1:], strict=True)
            ]
            identifier = uuid4().hex
            plan = Plan(identifier, action, monotonic() + 120, [], result)
            for target in order:
                self.verify_providers(target, order)
                observed = self.kube.template_state(target)
                fields = restore_fields(target, action, observed.fields)
                validate_resources(observed.fields | fields)
                restart = action == "reschedule"
                if fields or restart:
                    self.kube.require_capacity(target, fields.get("resources"))
                    self.kube.patch_template(
                        target, observed, fields, identifier if restart else None, dry_run=True
                    )
                    plan.steps.append(Step(target, observed, fields, restart))
            if not plan.steps:
                raise ValueError("The selected fields already match the known-good configuration.")
            self.plans = {
                key: value for key, value in self.plans.items() if value.deadline > monotonic()
            }
            if len(self.plans) >= 40:
                raise ValueError(
                    "Too many pending previews. Wait for an earlier preview to expire."
                )
            self.plans[identifier] = plan
            for step in plan.steps:
                self.audit(plan, step.target, "validated")
            return {
                "plan_id": identifier,
                "action": action,
                "valid_for_seconds": 120,
                "steps": [
                    {"target": step.target, "fields": list(step.fields), "restart": step.restart}
                    for step in plan.steps
                ],
                "algorithm": "A*",
                "explored": result["explored"],
                "cost": result["cost"],
            }

    def verify(self, step, applied, *, stop=True, timeout=30):
        deadline = monotonic() + timeout
        while monotonic() < deadline:
            if stop and self.recovery.stopped:
                return False
            if self.kube.rollout_ready(step.target, applied):
                return True
            sleep(1)
        return False

    def rollback_reschedule(self, plan, step, applied):
        # An unhealthy or caller-edited previous image or configuration must never be reapplied.
        if not step.restart:
            return "known-good template retained"
        with self.recovery.lock:
            if self.recovery.stopped:
                return "rollback paused"
            before = step.observed.annotations.get(ROLLOUT_MARKER, "")
            try:
                self.kube.patch_template(step.target, applied, {}, before, dry_run=True)
                rolled_back = self.kube.patch_template(step.target, applied, {}, before)
            except (ApiException, RuntimeError, ValueError, OSError):
                return "rollback rejected"
        self.audit(plan, step.target, "rollback applied")
        return "rollback verified" if self.verify(step, rolled_back) else "rollback unverified"

    def execute(self, identifier, approved):
        if not self.execution_lock.acquire(blocking=False):
            raise ValueError("Another template plan is active.")
        try:
            return self.run(identifier, approved)
        finally:
            self.execution_lock.release()

    def run(self, identifier, approved):
        with self.recovery.lock:
            plan = self.plans.get(identifier)
            if not plan or monotonic() >= plan.deadline:
                raise ValueError("Preview a fresh rollout plan.")
            for step in plan.steps:
                self.recovery.authorize(step.target, approved, False, allowed=TARGETS)
                current = self.kube.template_state(step.target)
                if (current.uid, current.generation) != (
                    step.observed.uid,
                    step.observed.generation,
                ):
                    raise ValueError(f"{step.target} changed after preview.")
            del self.plans[identifier]
        outcomes = []
        for step in plan.steps:
            applied = None
            try:
                with self.recovery.lock:
                    self.recovery.authorize(step.target, approved, False, allowed=TARGETS)
                    self.verify_providers(step.target, ())
                    self.kube.require_capacity(step.target, step.fields.get("resources"))
                    self.audit(plan, step.target, "applying")
                    marker = plan.identifier if step.restart else None
                    self.kube.patch_template(
                        step.target, step.observed, step.fields, marker, dry_run=True
                    )
                    applied = self.kube.patch_template(
                        step.target, step.observed, step.fields, marker
                    )
                    self.audit(plan, step.target, "applied")
                verified = self.verify(step, applied)
            except (ApiException, RuntimeError, ValueError, OSError) as error:
                verified = False
                if isinstance(error, ValueError):
                    self.audit(plan, step.target, str(error))
            status = "verified" if verified else "rollout unverified" if applied else "rejected"
            self.audit(plan, step.target, status)
            outcomes.append({"target": step.target, "status": status})
            if not verified:
                if applied:
                    rollback = self.rollback_reschedule(plan, step, applied)
                    self.audit(plan, step.target, rollback)
                    outcomes[-1]["rollback"] = rollback
                break
        return {
            "plan_id": identifier,
            "verified": len(outcomes) == len(plan.steps)
            and all(item["status"] == "verified" for item in outcomes),
            "steps": outcomes,
        }
