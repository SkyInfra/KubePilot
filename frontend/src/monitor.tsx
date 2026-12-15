import { useEffect, useMemo, useState } from "react";
import {
  Background,
  Controls,
  MarkerType,
  Position,
  ReactFlow,
  type Edge,
  type Node,
} from "@xyflow/react";
import {
  Activity,
  Box,
  CircleCheck,
  Cpu,
  GitFork,
  TriangleAlert,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as ChartTooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useQuery } from "@tanstack/react-query";
import {
  api,
  clock,
  label,
  value,
  type MetricHistory,
  type Recovery,
  type Sample,
  type Snapshot,
  type Workload,
} from "./api";
import { Badge, Button, Card, Empty, LinkButton, Metric, Table } from "./ui";
import "@xyflow/react/dist/style.css";

const coordinates: Record<string, [number, number]> = {
  frontend: [10, 65],
  traffic: [10, 165],
  gateway: [220, 115],
  checkout: [440, 20],
  product: [440, 115],
  cart: [440, 210],
  payment: [675, 20],
  redis: [675, 210],
};

export function Topology({
  workloads,
  compact = false,
}: {
  workloads: Workload[];
  compact?: boolean;
}) {
  const [selected, setSelected] = useState("");
  const [algorithm, setAlgorithm] = useState<"BFS" | "DFS">("BFS");
  const [index, setIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const audit = useQuery({
    queryKey: ["recovery"],
    queryFn: () => api<Recovery>("recovery"),
    refetchInterval: 2500,
  });
  const latestStage = (target: string) =>
    audit.data?.audit.find((row) => row.target === target && !row.dry_run);
  const inProgress = (target: string) => {
    const row = latestStage(target);
    return (
      !!row &&
      Date.now() - Date.parse(row.recorded_at) < 60_000 &&
      ["applying", "applied", "rollback applied"].includes(row.status)
    );
  };
  const impact = useQuery({
    queryKey: ["impact", selected, algorithm],
    enabled: playing && !!selected,
    queryFn: () =>
      api<{ order: string[]; paths: Record<string, string[]> }>(
        `impact?target=${encodeURIComponent(selected)}&algorithm=${algorithm}`,
      ),
  });
  const order = impact.data?.order;
  useEffect(() => {
    if (!playing || !order || index >= order.length) return;
    const timer = setTimeout(() => setIndex((step) => step + 1), 450);
    return () => clearTimeout(timer);
  }, [index, order, playing]);
  const visited = useMemo(
    () => new Set(playing ? order?.slice(0, index) : []),
    [order, index, playing],
  );
  const nodes: Node[] = workloads.map((w, i) => {
    const extra = workloads
      .slice(0, i)
      .filter((row) => !coordinates[row.name]).length;
    const [x, y] = coordinates[w.name] ?? [
      (extra % 4) * 210 + 10,
      330 + Math.floor(extra / 4) * 110,
    ];
    return {
      id: w.name,
      sourcePosition: Position.Right,
      targetPosition: Position.Left,
      position: { x, y },
      className: `topology-node ${w.health} ${visited.has(w.name) || w.name === selected ? "is-selected" : ""}`,
      data: {
        label: (
          <>
            <Box size={16} />
            <span>
              {w.name}
              <small>
                {w.ready}/{w.baseline} ready
              </small>
              {inProgress(w.name) && (
                <small className="rollout-stage">
                  {latestStage(w.name)?.status === "rollback applied"
                    ? "Rolling back"
                    : "Verifying recovery"}
                </small>
              )}
            </span>
            <i />
          </>
        ),
      },
    };
  });
  const edges: Edge[] = workloads.flatMap((w) =>
    w.depends_on
      .filter((p) => workloads.some((node) => node.name === p))
      .map((p) => ({
        id: `${w.name}:${p}`,
        source: w.name,
        type: "smoothstep",
        target: p,
        animated: visited.has(w.name) && visited.has(p),
        markerEnd: { type: MarkerType.ArrowClosed, color: "var(--cyan)" },
        style: { stroke: "var(--blue)", strokeWidth: 1.5 },
      })),
  );
  const workload = workloads.find((item) => item.name === selected);
  if (!workloads.length)
    return (
      <Empty
        title="No topology available"
        text="Topology appears when workloads are discovered in the lab."
      />
    );
  return (
    <>
      <div className={`topology ${compact ? "compact" : ""}`}>
        <ReactFlow
          nodes={nodes}
          edges={edges}
          fitView
          fitViewOptions={{ padding: 0.13 }}
          colorMode="dark"
          elementsSelectable
          nodesDraggable={false}
          nodesConnectable={false}
          minZoom={0.25}
          onNodeClick={(_, node) => {
            setSelected(node.id);
            setPlaying(false);
            setIndex(0);
          }}
        >
          <Background color="var(--border)" gap={18} size={1} />
          {!compact && <Controls showInteractive={false} />}
        </ReactFlow>
      </div>
      {!compact && (
        <div className="topology-detail">
          <div>
            <Badge tone="info">Configured dependencies</Badge>
            <p>Arrows point from each consumer to its configured provider.</p>
            {workload && (
              <>
                <p>
                  <strong>{workload.name}</strong> · {workload.ready} ready ·{" "}
                  {workload.restarts} restarts
                </p>
                <p>
                  CPU {value(workload.cpu, " mCPU")} · Memory{" "}
                  {value(workload.memory, " MiB")}
                </p>
                <p>
                  Providers ·{" "}
                  {workload.depends_on.join(", ") || "None configured"}
                </p>
              </>
            )}
          </div>
          <div className="toolbar">
            <select
              aria-label="Traversal algorithm"
              value={algorithm}
              onChange={(event) => {
                setAlgorithm(event.target.value as "BFS" | "DFS");
                setPlaying(false);
                setIndex(0);
              }}
            >
              <option>BFS</option>
              <option>DFS</option>
            </select>
            <Button
              kind="primary"
              disabled={!selected}
              onClick={() => {
                setPlaying(true);
                setIndex(1);
              }}
            >
              Run traversal
            </Button>
          </div>
          {playing && order && (
            <p className="full">
              Visit order · {order.slice(0, index).join(" → ")}
            </p>
          )}
          {playing && impact.error && (
            <p role="alert" className="full">
              {impact.error.message}
            </p>
          )}
        </div>
      )}
    </>
  );
}

const instruments = {
  cpu: { name: "CPU", unit: "mCPU", color: "var(--blue)" },
  memory: { name: "Memory", unit: "MiB", color: "var(--cyan)" },
  requests: { name: "Request rate", unit: "req/s", color: "var(--blue)" },
  error_rate: { name: "Error rate", unit: "%", color: "var(--critical)" },
  p95_latency: {
    name: "P95 gateway latency",
    unit: "ms",
    color: "var(--orange)",
  },
};

function ResourceChart({ data }: { data: Sample[] }) {
  const [minutes, setMinutes] = useState(15);
  const [metric, setMetric] = useState<keyof typeof instruments>("cpu");
  const history = useQuery({
    queryKey: ["metric-history", minutes],
    queryFn: () => api<MetricHistory>(`metric-history?minutes=${minutes}`),
    refetchInterval: 30_000,
  });
  const native = metric === "cpu" || metric === "memory";
  const fromPrometheus = history.data?.points.some(
    (row) => row[metric] != null,
  );
  const series = fromPrometheus
    ? (history.data?.points ?? []).map((row) => ({
        ...row,
        time: Date.parse(row.recorded_at),
        measurement: row[metric],
      }))
    : native
      ? data.slice(-Math.ceil((minutes * 60) / 5)).map((row) => ({
          ...row,
          time: Date.parse(row.recorded_at),
          measurement: row[metric],
        }))
      : [];
  const instrument = instruments[metric];
  const latest = [...series].reverse().find((row) => row.measurement != null);
  return (
    <Card
      title="Resource utilization"
      description={
        fromPrometheus
          ? "Prometheus history · dedicated Kubernetes lab"
          : native
            ? "Recent Kubernetes Metrics API observations"
            : "Instrumented storefront gateway · Prometheus history"
      }
      action={
        <div className="toolbar">
          <select
            aria-label="Metric"
            value={metric}
            onChange={(event) =>
              setMetric(event.target.value as keyof typeof instruments)
            }
          >
            {Object.entries(instruments).map(([key, item]) => (
              <option key={key} value={key}>
                {item.name}
              </option>
            ))}
          </select>
          <select
            aria-label="Utilization time range"
            value={minutes}
            onChange={(event) => setMinutes(Number(event.target.value))}
          >
            <option value={15}>15 min</option>
            <option value={30}>30 min</option>
            <option value={60}>1 hour</option>
            <option value={180}>3 hours</option>
          </select>
        </div>
      }
    >
      <div className="chart-legend" aria-live="polite">
        <span>
          {instrument.name} · {instrument.unit}
        </span>
        {latest?.measurement != null && (
          <strong>
            {latest.measurement.toLocaleString()} {instrument.unit}
          </strong>
        )}
      </div>
      {latest ? (
        <div className="chart">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={series} margin={{ left: 0, right: 16, top: 12 }}>
              <CartesianGrid
                stroke="var(--border)"
                vertical={false}
                strokeDasharray="3 5"
              />
              <XAxis
                dataKey="time"
                type="number"
                domain={["dataMin", "dataMax"]}
                minTickGap={32}
                tickFormatter={(point) => clock(new Date(point).toISOString())}
                tick={{ fill: "var(--secondary)", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <YAxis
                tick={{ fill: "var(--secondary)", fontSize: 11 }}
                axisLine={false}
                tickLine={false}
              />
              <ChartTooltip
                labelFormatter={(point) =>
                  clock(new Date(Number(point)).toISOString())
                }
                contentStyle={{
                  background: "var(--surface)",
                  borderColor: "var(--border)",
                }}
              />
              <Area
                name={instrument.name}
                unit={` ${instrument.unit}`}
                type="linear"
                dataKey="measurement"
                stroke={instrument.color}
                fill={instrument.color}
                fillOpacity={0.12}
                isAnimationActive={false}
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <Empty
          title={
            history.isLoading ? "Loading metric history" : "Metric unavailable"
          }
          text="The selected time range has no measurements for this metric."
        />
      )}
    </Card>
  );
}

export function Command({ data }: { data: Snapshot }) {
  const s = data.summary;
  const live = data.connection === "live";
  const offline = live ? "" : "Unavailable";
  const recovery = useQuery({
    queryKey: ["recovery"],
    queryFn: () => api<Recovery>("recovery"),
    refetchInterval: 5000,
  });
  return (
    <>
      <div className="metrics-grid">
        <Metric
          name="Cluster health"
          icon={<Activity size={18} />}
          tone={live ? "healthy" : "info"}
          amount={
            live ? (data.incidents.length ? "Degraded" : "Healthy") : "Offline"
          }
          detail={
            <>
              <Badge
                tone={
                  live
                    ? data.incidents.length
                      ? "warning"
                      : "healthy"
                    : "info"
                }
              >
                {live ? "Connected" : "Disconnected"}
              </Badge>
              <span>
                {data.nodes.length} observed node
                {data.nodes.length === 1 ? "" : "s"}
              </span>
            </>
          }
        />
        <Metric
          name="Active incidents"
          icon={<TriangleAlert size={18} />}
          tone="critical"
          amount={live ? data.incidents.length : "—"}
          detail={
            offline ||
            `${data.incidents.filter((item) => item.severity === "critical").length} critical`
          }
        />
        <Metric
          name="Healthy workloads"
          icon={<Box size={18} />}
          tone="info"
          amount={live ? `${s.healthy} / ${s.total}` : "—"}
          detail={offline || `${s.total - s.healthy} unhealthy workloads`}
        />
        <Metric
          name="Service availability"
          icon={<CircleCheck size={18} />}
          tone="cyan"
          amount={live ? value(s.availability, "%") : "—"}
          detail={
            offline || `${s.ready} of ${s.baseline} baseline replicas ready`
          }
        />
      </div>
      <div className="dashboard-grid">
        <ResourceChart data={data.history} />
        <Card
          title="Active incidents"
          description="Open findings from live monitoring"
          action={<LinkButton to="incidents">View incidents</LinkButton>}
        >
          {data.incidents.length ? (
            <div className="activity-list">
              {data.incidents.slice(0, 4).map((item) => (
                <a href="#incidents" key={item.id}>
                  <TriangleAlert size={17} className={item.severity} />
                  <span>
                    <strong>{item.target}</strong>
                    <small>
                      {label(
                        item.evidence.find((fact) => fact !== "lab_target") ??
                          "observed incident",
                      )}
                    </small>
                  </span>
                  <Badge tone={item.severity}>{item.severity}</Badge>
                </a>
              ))}
            </div>
          ) : (
            <Empty
              title={live ? "No active incidents" : "Monitoring disconnected"}
              text={
                live
                  ? "The latest observation contains no active findings."
                  : "Connect the dedicated lab to monitor infrastructure health."
              }
            />
          )}
        </Card>
        <Card
          title="Infrastructure topology"
          description="Configured service dependencies and health"
          action={<LinkButton to="topology">Open topology</LinkButton>}
        >
          <Topology workloads={data.workloads} compact />
        </Card>
        <Card
          title="Infrastructure events"
          description="Latest observations from Kubernetes"
        >
          {data.events.length ? (
            <div className="activity-list">
              {data.events.slice(0, 5).map((event, index) => (
                <div key={index}>
                  <GitFork size={16} />
                  <span>
                    <strong>{event.reason}</strong>
                    <small>{event.target}</small>
                  </span>
                  <time>{clock(event.at)}</time>
                </div>
              ))}
            </div>
          ) : (
            <Empty title="No recent Kubernetes events" />
          )}
        </Card>
        <Card
          title="Recovery activity"
          description="Recent recovery operations"
          action={<LinkButton to="recovery">View recovery</LinkButton>}
        >
          {recovery.data?.audit.length ? (
            <Table
              headings={["Time", "Workload", "Operation", "Status"]}
              rows={recovery.data.audit.slice(0, 4).map((row) => [
                clock(row.recorded_at),
                row.target,
                row.source,
                <Badge
                  key={row.id}
                  tone={
                    row.status === "verified"
                      ? "healthy"
                      : ["failed", "rejected"].includes(row.status)
                        ? "critical"
                        : "info"
                  }
                >
                  {row.status}
                </Badge>,
              ])}
            />
          ) : (
            <Empty title="No recovery activity recorded" />
          )}
        </Card>
        <Card
          title="Service telemetry"
          description="Latest instrumented gateway request window"
        >
          <div className="telemetry">
            <Cpu size={20} />
            <div>
              <strong>{value(data.traffic_delta?.latency, " ms")}</strong>
              <small>Average latency</small>
            </div>
            <div>
              <strong>{value(data.traffic_delta?.error_rate, "%")}</strong>
              <small>Error rate</small>
            </div>
          </div>
        </Card>
      </div>
    </>
  );
}
