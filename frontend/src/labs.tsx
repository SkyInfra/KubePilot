import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  FlaskConical,
  Pause,
  Play,
  RotateCcw,
  SkipForward,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip as ChartTooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  api,
  label,
  stateName,
  value,
  type Knowledge,
  type Optimization,
  type Proof,
  type Search,
  type Snapshot,
} from "./api";
import { Badge, Button, Card, Empty, Metric, Skeleton, Table } from "./ui";

export function SearchLab() {
  const query = useQuery({
    queryKey: ["search"],
    queryFn: () => api<Search[]>("search"),
    enabled: false,
  });
  const [algorithm, setAlgorithm] = useState("A*");
  const [step, setStep] = useState(0);
  const [play, setPlay] = useState(false);
  const [speed, setSpeed] = useState(550);
  const result = query.data?.find((row) => row.algorithm === algorithm);
  const current = result?.trace[step];
  useEffect(() => {
    if (!play || !result || step >= result.trace.length - 1) return;
    const timer = setTimeout(() => setStep((index) => index + 1), speed);
    return () => clearTimeout(timer);
  }, [play, result, speed, step]);

  return (
    <>
      <Card
        title="Recovery state-space experiment"
        description="Replay a reproducible failure of checkout, payment, and Redis."
      >
        <div className="toolbar padded">
          <select
            aria-label="Search algorithm"
            value={algorithm}
            onChange={(event) => {
              setAlgorithm(event.target.value);
              setStep(0);
              setPlay(false);
            }}
          >
            {["BFS", "DFS", "IDS", "UCS", "A*"].map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
          <Button
            kind="primary"
            disabled={query.isFetching}
            onClick={() => {
              setStep(0);
              setPlay(false);
              void query.refetch();
            }}
          >
            <FlaskConical size={16} />
            Run experiment
          </Button>
          <Button
            disabled={!result || step >= result.trace.length - 1}
            onClick={() => setPlay((active) => !active)}
          >
            {play ? <Pause size={16} /> : <Play size={16} />}
            {play ? "Pause" : "Play"}
          </Button>
          <Button
            disabled={!result || step >= result.trace.length - 1}
            onClick={() => setStep((index) => index + 1)}
          >
            <SkipForward size={16} />
            Step
          </Button>
          <Button
            disabled={!result}
            onClick={() => {
              setStep(0);
              setPlay(false);
            }}
          >
            <RotateCcw size={16} />
            Reset
          </Button>
          <select
            aria-label="Playback speed"
            value={speed}
            onChange={(event) => setSpeed(Number(event.target.value))}
          >
            <option value={1100}>0.5×</option>
            <option value={550}>1×</option>
            <option value={275}>2×</option>
          </select>
          {result && (
            <label>
              Trace position
              <input
                type="range"
                min={0}
                max={result.trace.length - 1}
                value={step}
                onChange={(event) => {
                  setStep(Number(event.target.value));
                  setPlay(false);
                }}
              />
            </label>
          )}
        </div>
        {query.isFetching && <Skeleton />}
        {query.error && <Empty title={query.error.message} error />}
        {!result && !query.isFetching && (
          <Empty title="Run the search experiment to generate a trace." />
        )}
      </Card>
      {result && current && (
        <>
          <div className="metrics-grid">
            <Metric
              name="Current state"
              amount={stateName(current.state)}
              detail={`Step ${step + 1} of ${result.trace.length}${current.limit != null ? ` · Depth limit ${current.limit}` : ""}`}
            />
            <Metric
              name="Goal state"
              amount={stateName(result.goal)}
              detail={
                result.found ? "Goal reached by search" : "Goal unreachable"
              }
            />
            <Metric
              name={algorithm === "A*" ? "State score" : "Cumulative path cost"}
              amount={algorithm === "A*" ? `f = ${current.f}` : current.g}
              detail={
                algorithm === "A*"
                  ? `g = ${current.g} · h = ${current.h}`
                  : `Depth ${current.depth}`
              }
            />
            <Metric
              name="Explored states"
              amount={result.explored}
              detail={`${result.generated} generated · ${result.duration_ms} ms`}
            />
          </div>
          <Card
            title="Search states and paths"
            description="The selected trace step and the search result use the same modeled recovery graph."
          >
            <Table
              headings={[
                "Initial state",
                "Explored path at this step",
                "Selected recovery path",
                "Plan cost",
              ]}
              rows={[
                [
                  stateName(result.initial),
                  (current.path || [current.state]).map(stateName).join(" → "),
                  result.path.length
                    ? result.path.map(stateName).join(" → ")
                    : "No plan found",
                  value(result.cost),
                ],
              ]}
            />
          </Card>
          <div className="dashboard-grid">
            <Card title="Search tree" description="Explored states by depth">
              <div className="trace-grid">
                {result.trace.slice(0, step + 1).map((row, i) => (
                  <button
                    key={i}
                    className={`trace-node ${i === step ? "active" : ""}`}
                    aria-current={i === step ? "step" : undefined}
                    onClick={() => {
                      setStep(i);
                      setPlay(false);
                    }}
                  >
                    <small>
                      Depth {row.depth}
                      {row.limit !== null ? ` · Limit ${row.limit}` : ""}
                    </small>
                    <strong>{stateName(row.state)}</strong>
                    <small>
                      {row.parent
                        ? `From ${stateName(row.parent)}`
                        : "Initial state"}
                    </small>
                  </button>
                ))}
              </div>
            </Card>
            <Card
              title="Search frontier"
              description="Pending states at the selected step"
            >
              <div className="padded chips">
                {current.frontier_details?.length ? (
                  <Table
                    headings={
                      algorithm === "A*"
                        ? ["State", "g", "h", "f"]
                        : ["State", "Cost"]
                    }
                    rows={current.frontier_details.map((item) =>
                      algorithm === "A*"
                        ? [stateName(item.state), item.g, item.h, item.f]
                        : [stateName(item.state), item.g],
                    )}
                  />
                ) : current.frontier.length ? (
                  current.frontier.map((item, index) => (
                    <Badge key={index} tone="brand">
                      {stateName(item)}
                    </Badge>
                  ))
                ) : (
                  <p>No pending states.</p>
                )}
              </div>
              <div className="padded">
                <strong>Recovery plan</strong>
                <ol>
                  {result.actions.map((action) => (
                    <li key={action}>{action}</li>
                  ))}
                </ol>
              </div>
            </Card>
          </div>
          <Card
            title="Algorithm comparison"
            description="Equivalent state space and action costs"
          >
            <div className="chart">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={query.data}>
                  <CartesianGrid stroke="var(--border)" vertical={false} />
                  <XAxis
                    dataKey="algorithm"
                    tick={{ fill: "var(--secondary)", fontSize: 11 }}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fill: "var(--secondary)", fontSize: 11 }}
                  />
                  <ChartTooltip
                    contentStyle={{
                      background: "var(--surface)",
                      borderColor: "var(--border)",
                    }}
                  />
                  <Bar
                    name="Explored states"
                    dataKey="explored"
                    fill="var(--orange)"
                    isAnimationActive={false}
                  />
                  <Bar
                    name="Generated states"
                    dataKey="generated"
                    fill="var(--blue)"
                    isAnimationActive={false}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
            <Table
              headings={[
                "Algorithm",
                "Explored",
                "Generated",
                "Plan length",
                "Path cost",
                "Peak frontier",
                "Time (ms)",
              ]}
              rows={(query.data || []).map((row) => [
                row.algorithm,
                row.explored,
                row.generated,
                row.actions.length,
                value(row.cost),
                row.peak_frontier,
                row.duration_ms,
              ])}
            />
          </Card>
        </>
      )}
    </>
  );
}

function Inference({ proof }: { proof: Proof }) {
  const outcome = (
    <>
      <Badge tone={proof.proven ? "purple" : "info"}>
        {proof.proven ? "Supported" : "Unproven"}
      </Badge>
      <strong>{label(proof.goal)}</strong> <small>{proof.source}</small>
    </>
  );
  return (
    <li>
      {proof.children.length ? (
        <details open>
          <summary>{outcome}</summary>
          <ul>
            {proof.children.map((child) => (
              <Inference key={child.goal} proof={child} />
            ))}
          </ul>
        </details>
      ) : (
        outcome
      )}
    </li>
  );
}

export function Incidents({ data }: { data: Snapshot }) {
  const [target, setTarget] = useState("");
  const incident =
    data.incidents.find((row) => row.target === target) ?? data.incidents[0];
  const knowledge = useQuery({
    queryKey: ["knowledge", incident?.target],
    enabled: !!incident,
    queryFn: () => api<Knowledge>("knowledge"),
  });
  return (
    <>
      <Card
        title="Incident queue"
        description="Current observations from the monitoring agent"
      >
        {data.incidents.length ? (
          <Table
            headings={["Workload", "Severity", "Evidence", "Opened"]}
            rows={data.incidents.map((row) => [
              <Button key={row.id} onClick={() => setTarget(row.target)}>
                {row.target}
              </Button>,
              <Badge key={row.id} tone={row.severity}>
                {row.severity}
              </Badge>,
              row.evidence.map(label).join(", "),
              new Date(row.opened).toLocaleTimeString(),
            ])}
          />
        ) : (
          <Empty
            title="No active incidents"
            text="New observations appear as the cluster reports them."
          />
        )}
      </Card>
      {incident && (
        <div className="dashboard-grid">
          <Card
            title={`Diagnosis · ${incident.target}`}
            description="Rule-based hypotheses and evidence"
          >
            <div className="padded stacked">
              {incident.hypotheses.map((rule) => (
                <div key={rule.rule}>
                  <Badge tone="purple">{rule.rule}</Badge>{" "}
                  <strong>{label(rule.conclusion)}</strong>
                  <p>{rule.requires.map(label).join(" · ")}</p>
                  <p>{rule.recommendation}</p>
                </div>
              ))}
              {!incident.hypotheses.length && (
                <p>No hypothesis follows from the available evidence.</p>
              )}
              <strong>Affected dependencies</strong>
              <p>{incident.impact.join(" → ")}</p>
              <strong>Prolog hypotheses</strong>
              <p>
                {knowledge.data?.result.hypotheses
                  .filter((row) => row.service === incident.target)
                  .map((row) => label(row.hypothesis))
                  .join(", ") || "No Prolog hypothesis available."}
              </p>
            </div>
          </Card>
          <Card
            title="Recovery inference"
            description="Backward proof from the expert system"
          >
            <ul className="proof">
              <Inference proof={incident.proof} />
            </ul>
          </Card>
        </div>
      )}
    </>
  );
}

export function KnowledgeBase() {
  const query = useQuery({
    queryKey: ["knowledge"],
    queryFn: () => api<Knowledge>("knowledge"),
  });
  const [filter, setFilter] = useState("dependencies");
  return (
    <>
      <Card
        title="Controlled Prolog query"
        description="Run a fixed query using observed infrastructure facts and configured dependencies."
      >
        <div className="toolbar padded">
          <select
            aria-label="Knowledge query"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          >
            <option value="dependencies">Transitive dependencies</option>
            <option value="hypotheses">Root cause hypotheses</option>
          </select>
          <Button
            kind="primary"
            disabled={query.isFetching}
            onClick={() => void query.refetch()}
          >
            Run query
          </Button>
        </div>
        {query.isFetching && <Skeleton />}
        {query.error && <Empty title={query.error.message} error />}
        {query.data &&
          (query.data.result.available ? (
            filter === "dependencies" ? (
              <Table
                headings={["Consumer", "Direct or transitive provider"]}
                rows={query.data.result.dependencies.map((row) => [
                  row.consumer,
                  row.provider,
                ])}
              />
            ) : query.data.result.hypotheses.length ? (
              <Table
                headings={["Workload", "Hypothesis"]}
                rows={query.data.result.hypotheses.map((row) => [
                  row.service,
                  label(row.hypothesis),
                ])}
              />
            ) : (
              <Empty title="No supported hypotheses" />
            )
          ) : (
            <Empty title="SWI-Prolog is unavailable" error />
          ))}
      </Card>
      <div className="dashboard-grid">
        <Card
          title="Working memory"
          description="Facts extracted from the latest incident snapshot"
        >
          {query.data && Object.keys(query.data.facts).length ? (
            <Table
              headings={["Workload", "Facts"]}
              rows={Object.entries(query.data.facts).map(([service, facts]) => [
                service,
                facts.map(label).join(", "),
              ])}
            />
          ) : (
            <Empty title="No incident facts available" />
          )}
        </Card>
        <Card
          title="Expert system inference"
          description="Forward conclusions and backward proof"
        >
          {query.data?.incidents.length ? (
            query.data.incidents.map((incident) => (
              <div key={incident.id} className="padded">
                <strong>{incident.target}</strong>
                <p>
                  {incident.hypotheses
                    .map((rule) => `${rule.rule} · ${label(rule.conclusion)}`)
                    .join(", ")}
                </p>
                <ul className="proof">
                  <Inference proof={incident.proof} />
                </ul>
              </div>
            ))
          ) : (
            <Empty title="No incident inference to display" />
          )}
        </Card>
      </div>
    </>
  );
}

export function OptimizationLab() {
  const [seed, setSeed] = useState(27);
  const [profile, setProfile] = useState("reference");
  const [runConfig, setRunConfig] = useState<{
    seed: number;
    profile: string;
  }>();
  const [generation, setGeneration] = useState(0);
  const [algorithm, setAlgorithm] = useState<"hill" | "genetic">("genetic");
  const query = useQuery({
    queryKey: ["optimization", runConfig],
    enabled: runConfig !== undefined,
    queryFn: () =>
      api<Optimization>(
        `optimization?seed=${runConfig?.seed}&profile=${runConfig?.profile}`,
      ),
  });
  const [constraintScenario, setConstraintScenario] = useState("standard");
  const constraints = useQuery({
    queryKey: ["constraints", profile, constraintScenario],
    enabled: false,
    queryFn: () =>
      api<{
        assignment: number[] | null;
        constraints: string[];
        variables: {
          index: number;
          workload: string;
          cpu: number;
          memory: number;
          domain: string[];
          assigned: string | null;
        }[];
        trace: {
          workload: string;
          variable: number;
          node: string;
          decision: string;
          rejected: string[];
          assignment: Record<string, string>;
        }[];
      }>(`constraints?profile=${profile}&scenario=${constraintScenario}`),
  });
  const result = query.data;
  const run = result?.[algorithm];
  const selected =
    run?.history[Math.min(generation, Math.max(run.history.length - 1, 0))];
  return (
    <>
      <Card
        title="Placement experiment"
        description="Simulated multi-node placement with estimated hourly costs. This experiment creates no Kubernetes changes."
      >
        <div className="toolbar padded">
          <select
            aria-label="Optimization algorithm"
            value={algorithm}
            onChange={(event) =>
              setAlgorithm(event.target.value as "hill" | "genetic")
            }
          >
            <option value="genetic">Genetic Algorithm</option>
            <option value="hill">Hill Climbing</option>
          </select>
          <select
            aria-label="Placement input"
            value={profile}
            onChange={(event) => setProfile(event.target.value)}
          >
            <option value="reference">Reference workload</option>
            <option value="live">Live lab demand</option>
          </select>
          <label>
            Random seed{" "}
            <input
              type="number"
              value={seed}
              onChange={(event) => setSeed(Number(event.target.value))}
            />
          </label>
          <Button
            kind="primary"
            disabled={query.isFetching}
            onClick={() => {
              setGeneration(0);
              if (runConfig?.seed === seed && runConfig.profile === profile)
                void query.refetch();
              else setRunConfig({ seed, profile });
            }}
          >
            Run optimization
          </Button>
          <select
            aria-label="CSP capacity scenario"
            value={constraintScenario}
            onChange={(event) => setConstraintScenario(event.target.value)}
          >
            <option value="standard">Standard workers</option>
            <option value="single">One-worker rejection</option>
          </select>
          <Button
            disabled={constraints.isFetching}
            onClick={() => void constraints.refetch()}
          >
            Solve constraints
          </Button>
        </div>
        {query.isFetching && <Skeleton />}
        {(query.error || constraints.error) && (
          <Empty
            title={
              (query.error || constraints.error)?.message ||
              "Experiment unavailable"
            }
            error
          />
        )}
        {constraints.data && (
          <div className="padded">
            <Badge tone={constraints.data.assignment ? "healthy" : "critical"}>
              {constraints.data.assignment
                ? "Feasible assignment"
                : "No feasible assignment"}
            </Badge>
            <p>{constraints.data.constraints?.join(" · ")}</p>
            {constraints.data.variables && (
              <Table
                headings={[
                  "Variable",
                  "CPU (mCPU)",
                  "Memory (MiB)",
                  "Domain",
                  "Assignment",
                ]}
                rows={constraints.data.variables.map((row) => [
                  `${row.workload} #${row.index + 1}`,
                  row.cpu,
                  row.memory,
                  row.domain.join(", ") || "Empty",
                  row.assigned || "—",
                ])}
              />
            )}
            <details>
              <summary>Assignment and rejection trace</summary>
              <Table
                headings={[
                  "Variable",
                  "Worker",
                  "Decision",
                  "Pruned variables",
                  "Partial assignment",
                ]}
                rows={constraints.data.trace.map((row) => [
                  `${row.workload} #${row.variable + 1}`,
                  row.node,
                  row.decision,
                  row.rejected?.map((index) => Number(index) + 1).join(", ") ||
                    "—",
                  Object.entries(row.assignment || {})
                    .map(([index, node]) => `#${Number(index) + 1}: ${node}`)
                    .join(", "),
                ])}
              />
            </details>
          </div>
        )}
      </Card>
      {result && run && (
        <>
          <div className="metrics-grid">
            <Metric
              name="Initial hourly estimate"
              amount={`$${result.initial_cost.toFixed(2)}`}
              detail="Synthetic node pricing"
            />
            <Metric
              name="Optimized estimate"
              amount={`$${run.cost.toFixed(2)}`}
              detail="Per simulated hour"
              tone="brand"
            />
            <Metric
              name="Estimated difference"
              amount={`$${(result.initial_cost - run.cost).toFixed(2)}`}
              detail="Per simulated hour"
            />
            <Metric
              name="Constraint violations"
              amount={run.violations.length}
              detail={run.violations.join(", ") || "Feasible placement"}
              tone="healthy"
            />
          </div>
          <div className="dashboard-grid">
            <Card
              title="Fitness convergence"
              description={
                algorithm === "genetic"
                  ? "Best and mean feasible fitness at each generation"
                  : "Fitness after each accepted move"
              }
              action={
                selected && (
                  <label>
                    {algorithm === "genetic" ? "Generation" : "Step"}{" "}
                    {selected.step}
                    <input
                      aria-label="Select optimization step"
                      type="range"
                      min={0}
                      max={run.history.length - 1}
                      value={selected.step}
                      onChange={(event) =>
                        setGeneration(Number(event.target.value))
                      }
                    />
                  </label>
                )
              }
            >
              <div className="chart">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={run.history}>
                    <CartesianGrid stroke="var(--border)" vertical={false} />
                    <XAxis dataKey="step" />
                    <YAxis domain={["auto", "auto"]} />
                    <ChartTooltip
                      contentStyle={{ background: "var(--surface)" }}
                    />
                    <Line
                      name="Best fitness"
                      dataKey="fitness"
                      stroke="var(--orange)"
                      strokeWidth={2}
                      isAnimationActive={false}
                    />
                    {algorithm === "genetic" && (
                      <Line
                        name="Mean feasible fitness"
                        dataKey="feasible_average"
                        stroke="var(--cyan)"
                        dot={false}
                        isAnimationActive={false}
                      />
                    )}
                    {selected && (
                      <ReferenceLine
                        x={selected.step}
                        stroke="var(--secondary)"
                        strokeDasharray="4 4"
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>
              {selected && (
                <div className="padded">
                  <Badge tone="brand">
                    Chromosome · {selected.placement.join(" ")}
                  </Badge>
                  {selected.feasible_share != null && (
                    <p>
                      {Math.round(selected.feasible_share * 100)}% feasible
                      candidates
                    </p>
                  )}
                </div>
              )}
            </Card>
            <Card
              title="Placement comparison"
              description={result.input_source}
            >
              <Table
                headings={[
                  "Replica",
                  "CPU (mCPU)",
                  "Memory (MiB)",
                  "Initial",
                  "Optimized",
                ]}
                rows={result.workloads.map((row, i) => [
                  row.name,
                  row.cpu,
                  row.memory,
                  result.nodes[result.initial[i]].name,
                  result.nodes[run.placement[i]].name,
                ])}
              />
            </Card>
          </div>
          <Card
            title="Worker capacity"
            description="Simulated resource usage before and after placement"
          >
            <Table
              headings={[
                "Worker",
                "CPU before",
                "CPU after",
                "Memory before",
                "Memory after",
              ]}
              rows={run.usage.map((row, i) => [
                row.node,
                `${result.initial_usage[i].cpu} / ${row.cpu_capacity} mCPU`,
                `${row.cpu} / ${row.cpu_capacity} mCPU`,
                `${result.initial_usage[i].memory} / ${row.memory_capacity} MiB`,
                `${row.memory} / ${row.memory_capacity} MiB`,
              ])}
            />
          </Card>
          {selected && algorithm === "genetic" && (
            <Card
              title="Generation mechanics"
              description="Actual first offspring in the selected generation transition; two elites survive unchanged."
            >
              {selected.reproduction ? (
                <Table
                  headings={["Phase", "Observed chromosome or fitness"]}
                  rows={[
                    [
                      "Tournament candidates",
                      selected.reproduction.tournament_scores
                        .map((group) => group.join(" / "))
                        .join(" · "),
                    ],
                    [
                      "Selected parents",
                      selected.reproduction.parents
                        .map((chromosome) => chromosome.join(" "))
                        .join(" · "),
                    ],
                    [
                      `Crossover after gene ${selected.reproduction.split}`,
                      selected.reproduction.crossover.join(" "),
                    ],
                    [
                      "Changed genes",
                      selected.reproduction.mutations
                        .map(
                          (row) =>
                            `#${row.gene + 1}: ${row.before} → ${row.after}`,
                        )
                        .join(", ") || "No allele changed for this offspring",
                    ],
                    [
                      "Offspring and fitness",
                      `${selected.reproduction.offspring.join(" ")} · ${selected.reproduction.offspring_fitness}`,
                    ],
                    [
                      "Elite survivors",
                      selected.reproduction.elites
                        .map((chromosome) => chromosome.join(" "))
                        .join(" · "),
                    ],
                  ]}
                />
              ) : (
                <Empty title="Generation budget reached" />
              )}
            </Card>
          )}
          {selected && algorithm === "hill" && (
            <Card
              title="Hill climbing neighborhood"
              description={`Current ${selected.placement.join(" ")} · fitness ${selected.fitness}`}
            >
              <Table
                headings={["Neighbor chromosome", "Fitness", "Decision"]}
                rows={(selected.neighbors || []).map(([fitness, placement]) => [
                  placement.join(" "),
                  fitness,
                  selected.accepted?.join(",") === placement.join(",")
                    ? "Accepted improvement"
                    : "Rejected",
                ])}
              />
              {!selected.accepted && (
                <p className="padded">
                  No better one-move neighbor. The search terminates here.
                </p>
              )}
            </Card>
          )}
          <Card
            title={
              algorithm === "genetic"
                ? "Population history"
                : "Neighbor exploration"
            }
          >
            <Table
              headings={[
                "Step",
                "Best fitness",
                algorithm === "genetic"
                  ? "Population scores"
                  : "Neighbor scores",
              ]}
              rows={run.history.map((row) => [
                row.step,
                row.fitness,
                (row.population ?? row.neighbors?.map((n) => n[0]) ?? []).join(
                  ", ",
                ),
              ])}
            />
          </Card>
        </>
      )}
    </>
  );
}
