"""Bounded operator-approved reconciliation for two labeled local lab deployments."""

from datetime import UTC, datetime
from threading import Lock
from time import monotonic, sleep, time

from infra.generate import FAULT_WORKLOADS

from . import config

EXPERIMENTS = {
    "payment-outage": ("payment",),
    "redis-outage": ("redis",),
    "multiple-outages": ("payment", "redis"),
    **{experiment: (worker,) for experiment, worker in FAULT_WORKLOADS.items()},
}


class Recovery:
    def __init__(self, storage, kubernetes):
        self.storage = storage
        self.kube = kubernetes
        self.lock = Lock()
        self.mode = (
            config.MODE if config.MODE in {"disabled", "manual", "automatic"} else "disabled"
        )
        self.stopped = False
        control = storage.recent("control", 1)
        if control:
            self.stopped = control[0]["stopped"]

    def emergency_stop(self, stopped):
        with self.lock:
            self.storage.add("control", dict(stopped=stopped))
            self.stopped = stopped
        return self.state()

    def state(self):
        return dict(
            mode=self.mode,
            stopped=self.stopped,
            audit=self.storage.recent("audit", 40),
            pending=self.pending(include_failed=True),
        )

    def pending(self, include_failed=False):
        latest = {}
        for record in self.storage.recent("chaos", 100):
            latest.setdefault(record["target"], record)
        states = {"pending", "cleanup required"} if include_failed else {"pending"}
        return [record for record in latest.values() if record["state"] in states]

    def authorize(self, target, approved, dry_run, automatic=False, *, allowed=None):
        if self.kube is None or target not in (
            allowed if allowed is not None else config.BASELINES
        ):
            raise ValueError("A connected lab and authorized workload are required.")
        if not dry_run and (
            self.stopped
            or self.mode == "disabled"
            or (automatic and self.mode != "automatic")
            or (not automatic and not approved)
        ):
            raise ValueError("Enable recovery and explicitly approve the lab operation.")

    def patch(self, target, expected, desired, source, dry_run):
        self.storage.add(
            "audit",
            dict(
                target=target,
                expected=expected,
                desired=desired,
                source=source,
                status="validating",
                dry_run=dry_run,
            ),
        )
        try:
            self.kube.scale(target, expected, desired, True)
            if not dry_run:
                self.kube.scale(target, expected, desired, False)
        except Exception:
            self.storage.add(
                "audit", dict(target=target, source=source, status="rejected", dry_run=dry_run)
            )
            raise
        status = "validated" if dry_run else "applied"
        self.storage.add(
            "audit", dict(target=target, source=source, status=status, dry_run=dry_run)
        )
        return status

    def verify(self, target, desired, source):
        end = monotonic() + 25
        while True:
            if self.kube.ready(target, desired):
                self.storage.add(
                    "audit", dict(target=target, source=source, status="verified", dry_run=False)
                )
                return True
            if monotonic() >= end:
                self.storage.add(
                    "audit",
                    dict(
                        target=target, source=source, status="verification timed out", dry_run=False
                    ),
                )
                return False
            sleep(1)

    def restore(self, target, approved, dry_run, automatic=False):
        with self.lock:
            if target not in config.TARGETS:
                raise ValueError("A recovery plan requires an authorized storefront workload.")
            self.authorize(target, approved, dry_run, automatic)
            if not dry_run:
                recent = [
                    row
                    for row in self.storage.recent("audit", 45)
                    if row["target"] == target
                    and row["source"] in ("recovery", "automatic")
                    and row["status"] == "validating"
                    and not row["dry_run"]
                ]
                if (
                    recent
                    and (
                        datetime.now(UTC) - datetime.fromisoformat(recent[0]["recorded_at"])
                    ).total_seconds()
                    < 30
                ):
                    raise ValueError("The workload recovery cooldown is active.")
            source = "automatic" if automatic else "recovery"
            status = self.patch(target, 0, 1, source, dry_run)
        verified = None if dry_run else self.verify(target, 1, source)
        if verified:
            with self.lock:
                self.storage.add("chaos", dict(target=target, state="restored"))
        return dict(target=target, status=status, verified=verified, before=0, desired=1)

    def inject(self, experiment, approved, dry_run, duration):
        targets = EXPERIMENTS[experiment]
        with self.lock:
            for target in targets:
                self.authorize(target, approved, dry_run)
                if any(row["target"] == target for row in self.pending(include_failed=True)):
                    raise ValueError("Wait for the current experiment to restore.")
                baseline = config.BASELINES[target]
                self.patch(target, baseline, 1 - baseline, "chaos-preview", True)
            if not dry_run:
                for target in targets:
                    # Persist the cleanup deadline before any mutation.
                    self.storage.add(
                        "chaos",
                        dict(target=target, state="pending", due=time() + duration, attempts=0),
                    )
                    baseline = config.BASELINES[target]
                    self.patch(target, baseline, 1 - baseline, "chaos", False)
        return dict(
            targets=targets, duration=duration, status="validated" if dry_run else "applied"
        )

    def cleanup(self, immediate=False):
        if self.kube is None:
            return self.state()
        with self.lock:
            for row in self.pending(include_failed=immediate):
                if not immediate and row["due"] > time():
                    continue
                target = row["target"]
                baseline = config.BASELINES[target]
                restored = False
                try:
                    if not self.kube.ready(target, baseline):
                        try:
                            self.patch(target, 1 - baseline, baseline, "cleanup", False)
                        except ValueError:
                            # A previous attempt may already have restored the desired replicas.
                            pass
                    restored = self.verify(target, baseline, "cleanup")
                except Exception:
                    self.storage.add(
                        "audit",
                        dict(target=target, source="cleanup", status="failed", dry_run=False),
                    )
                attempts = row["attempts"] + 1
                state = (
                    "restored" if restored else "pending" if attempts < 3 else "cleanup required"
                )
                self.storage.add(
                    "chaos", dict(target=target, state=state, due=time() + 15, attempts=attempts)
                )
        return self.state()
