from os import getenv

NAMESPACE = "kubepilot-lab"
TARGETS = frozenset({"payment", "redis"})
CONTEXT = getenv("KUBEPILOT_CONTEXT", "")
MODE = getenv("KUBEPILOT_MUTATIONS", "disabled")
DATABASE = getenv("KUBEPILOT_DB", "sqlite:///kubepilot.sqlite3")
POLL_SECONDS = 5
CPU_WARNING = 80
MEMORY_WARNING = 85
