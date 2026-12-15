"""Submit structured facts to a fixed SWI-Prolog program without interpolating code."""

import json
import subprocess
from pathlib import Path

PROGRAM = Path(__file__).with_name("reasoning.pl")


def infer(graph, facts):
    payload = dict(
        links=[(left, right) for left, providers in graph.items() for right in providers],
        facts=[(name, fact) for name, entries in facts.items() for fact in entries],
    )
    try:
        result = subprocess.run(
            ["swipl", "-q", "-s", str(PROGRAM), "-g", "main", "-t", "halt"],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            timeout=4,
            check=True,
        )
        return {"available": True, **json.loads(result.stdout)}
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"available": False, "hypotheses": [], "dependencies": []}
