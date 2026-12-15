from os import getenv

from infra.generate import FAULT_WORKLOADS
from infra.generate import NAMESPACE as LAB_NAMESPACE

NAMESPACE = LAB_NAMESPACE
TARGETS = frozenset({"payment", "redis"})
BASELINES = {name: 1 for name in TARGETS} | {name: 0 for name in FAULT_WORKLOADS.values()}


def threshold(name, default):
    try:
        return max(1, min(100, int(getenv(name, str(default)))))
    except ValueError:
        return default


CONTEXT = getenv("KUBEPILOT_CONTEXT", "")
MODE = getenv("KUBEPILOT_MUTATIONS", "disabled")
DATABASE = getenv("KUBEPILOT_DB", "sqlite:///kubepilot.sqlite3")
POLL_SECONDS = 5
CPU_WARNING = threshold("KUBEPILOT_CPU_WARNING", 80)
MEMORY_WARNING = threshold("KUBEPILOT_MEMORY_WARNING", 85)
