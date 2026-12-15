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
              detail={`Step ${step + 1} of ${result.trace.length}`}
            />
            <Metric
              name="Goal state"
              amount={stateName(result.goal)}
              detail={
                result.found ? "Goal reached by search" : "Goal unreachable"
              }
            />
            <Metric
              name="State score"
              amount={`f = ${current.f}`}
              detail={`g = ${current.g} · h = ${current.h}`}
            />
            <Metric
              name="Explored states"
              amount={result.explored}
              detail={`${result.generated} generated`}
            />
          </div>
          <div className="dashboard-grid">
            <Card title="Search tree" description="Explored states by depth">
              <div className="trace-grid">
                {result.trace.slice(0, step + 1).map((row, i) => (
                  <button
                    key={i}
                    className={`trace-node ${i === step ? "active" : ""}`}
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
                {current.frontier.length ? (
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
  return (
    <li>
      <Badge tone={proof.proven ? "purple" : "info"}>
        {proof.proven ? "Supported" : "Unproven"}
      </Badge>
      <strong>{label(proof.goal)}</strong> <small>{proof.source}</small>
      {proof.children.length > 0 && (
        <ul>
          {proof.children.map((child) => (
            <Inference key={child.goal} proof={child} />
          ))}
        </ul>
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
  const [runSeed, setRunSeed] = useState<number>();
  const [algorithm, setAlgorithm] = useState<"hill" | "genetic">("genetic");
  const query = useQuery({
    queryKey: ["optimization", runSeed],
    enabled: runSeed !== undefined,
    queryFn: () => api<Optimization>(`optimization?seed=${runSeed}`),
  });
  const constraints = useQuery({
    queryKey: ["constraints"],
    enabled: false,
    queryFn: () =>
      api<{
        assignment: number[] | null;
        trace: { workload: string; node: string }[];
      }>("constraints"),
  });
  const result = query.data;
  const run = result?.[algorithm];
  return (
    <>
      <Card
        title="Placement experiment"
        description="Simulated multi-node placement with estimated hourly costs."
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
            onClick={() =>
              seed === runSeed ? void query.refetch() : setRunSeed(seed)
            }
          >
            Run optimization
          </Button>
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
            <p>
              {constraints.data.trace
                .map((step) => `${step.workload} → ${step.node}`)
                .join(" · ")}
            </p>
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
                  ? "Best fitness at each generation"
                  : "Fitness after each accepted move"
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
                      dataKey="fitness"
                      stroke="var(--orange)"
                      strokeWidth={2}
                      isAnimationActive={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>
            <Card
              title="Placement comparison"
              description={`Chromosome · ${run.placement.join(" ")}`}
            >
              <Table
                headings={["Replica", "Initial", "Optimized"]}
                rows={result.workloads.map((row, i) => [
                  row.name,
                  result.nodes[result.initial[i]].name,
                  result.nodes[run.placement[i]].name,
                ])}
              />
            </Card>
          </div>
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
