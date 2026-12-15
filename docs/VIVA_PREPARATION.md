# Viva preparation

## The 30-second explanation

KubePilot watches an isolated Kubernetes storefront. It explains what failed, shows which services may be affected, searches for recovery plans, and checks whether a proposed rollout can fit. An operator can approve scoped actions. The system verifies the result and records its decisions. A separate optimizer compares simulated placements, and OCR turns a screenshot into inspectable evidence.

## Algorithms and concepts

| Concept | What it does and why KubePilot uses it | Code and limitation |
| --- | --- | --- |
| Python fundamentals and collections | Dictionaries map services to dependencies and facts. Sets support membership checks, tuples encode search states, a deque drives ordered exploration and a heap ranks costs. | kubepilot/agents.py and kubepilot/search.py. Storing presentation traces costs additional memory. |
| BFS | Visits the closest states first. Useful for nearest impact layers and minimizing the number of actions when each step is equivalent. | search.py proves behavior on cycle and reachable tests. Graph traversal time and state storage are O(V+E) and O(V), excluding stored paths and traces. |
| DFS | Explores a branch before its siblings. Useful for following one dependency chain. | search.py. Graph traversal is O(V+E) with visited tracking, excluding stored path and trace overhead. The discovered plan can depend on neighbor order. |
| IDS | Runs depth-limited DFS repeatedly. It finds shallow solutions with less frontier memory than breadth-first search on large trees. | search.py. For branching factor b and goal depth d, time is O(b^d) in the ordinary tree model. Frontier storage is O(bd) with siblings kept on the stack; the demo also retains the replay trace. |
| UCS | Picks the lowest cumulative action cost g. Use it when actions have different nonnegative costs. | search.py uses a heap with stale-entry detection. On a finite graph, heap relaxation is typically O((V+E) log E); retained duplicates and traces add memory. |
| A* | Ranks by f = g + h. KubePilot estimates h as twice the number of failed services remaining. At most one service is restored per action, and each action costs at least two units, so this bound is admissible. | search.py and template_recovery.py. Reopens a state when a cheaper path appears; worst-case search grows exponentially in the search depth. |
| Hill Climbing | Scores one-replica moves and accepts the best strict improvement. Its trace makes each local decision easy to explain. | optimization.py. With I steps and C neighbors per step, scoring requires roughly I × C evaluations plus ranking. It may stop at a local optimum. |
| Genetic Algorithm | Encodes one worker per replica. Tournament selection chooses parents, crossover combines their assignments, mutation changes genes, and elitism carries the best two forward. Fitness penalizes violations and rewards lower synthetic hourly cost with a small peak-utilization penalty. | optimization.py. With G generations and P candidates, it performs O(GP) population fitness evaluations plus ranking and tournament work. It uses a seeded random generator and stops at a generation limit. |
| CSP | Assigns replicas to worker domains and checks resources, allowed workers, and anti-affinity. Minimum Remaining Values picks the smallest domain. Forward checking prunes choices that cannot fit. | optimization.py for simulated placement. Worst-case assignment search is exponential in the number of variables. capacity.py separately tests live rollout feasibility from read-only node, pod and quota data. |
| Prolog | Unification binds variables against facts and rules. Recursion derives transitive dependencies and backtracking enumerates alternatives. | reasoning.pl and prolog.py. Cycles are guarded. Enumerating simple paths can still be exponential in dense graphs. |
| Complex knowledge base | The service graph, recursive rules and evidence connect an observed symptom to upstream providers. Each result is tied to bounded predicates and known service identities. | reasoning.pl and expert.py. Explanations depend on the declared edges and available observations. |
| Expert system | Forward chaining derives new facts from satisfied premises. Backward chaining begins with a hypothesis and asks whether the supporting rules and facts can prove it. | expert.py. Expand the inference tree to inspect support and missing premises. Rule inference covers patterns supplied to the knowledge base. |
| OCR | OpenCV normalizes and contrast-enhances an image. Tesseract reads candidate variants; KubePilot chooses by confidence and useful coverage, extracts known signals and displays boxes and separate raw/normalized text. | vision.py. Recognition confidence differs from measured edit distance. Redaction and unfamiliar display layouts require care. |

## Instructor questions

**How is this different from Kubernetes native self-healing?**

Kubernetes reconciles current desired state, schedules Pods, and restarts failed containers. KubePilot compares that desired state with an approved application baseline, adds dependency reasoning and capacity preflight, and proposes a bounded change. Kubernetes still performs the rollout.

**Why did the native controller leave the invalid payment image in the previous experiment?**

The invalid image was the Deployment’s declared desired template. RollingUpdate retained a healthy old replica. KubePilot had separate knowledge of the approved image and could propose restoring it.

**What happened in the live rollback experiment?**

A scoped verification runner withheld a readiness gate on the replacement payment Pod. The previous replica stayed ready. The recovery engine detected the failed rollout, reverted the controlled change, verified the original template, and restored the emergency-stop state.

**Can preflight guarantee placement?**

The answer is a conservative snapshot. It checks allocatable resources, existing requests, quota, rollout overlap and supported placement rules. Concurrent scheduling decisions may change availability afterward. Kubernetes remains authoritative.

**Why is the 16 CPU plan rejected before an update?**

The scheduler needs one additional eligible slot for a safe rolling replacement. The live allocatable headroom after existing requests is below the proposed request. The UI displays that failed constraint and no mutation is attempted.

**Does the optimizer change Kubernetes or actual cloud bills?**

It uses simulated worker capacities and hourly prices. Live mode supplies existing workload demand to that simulation. The optimizer emits suggested assignments and estimated costs.

**What does a precision or recall of 100% mean in the OCR report?**

It means all labeled positive signals in that small test set were found and no extra labeled categories were reported. It gives no guarantee for unfamiliar screenshots. Character and word error rates compare transcripts separately.

**How are permissions divided?**

The capacity credential can list nodes and pods and read lab quotas and limit ranges. It has no writes. The actuator has no cluster-wide pod access and can patch only named lab targets. Both use a localhost TLS endpoint; the demo can run with the emergency stop active.
