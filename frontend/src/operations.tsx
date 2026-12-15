import { useEffect, useState } from "react";
import { CapacityCheck } from "./capacity-check";
import { TemplateRecovery } from "./template-recovery";
import { Download, ShieldCheck, UploadCloud } from "lucide-react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  api,
  clock,
  label,
  send,
  value,
  type Audit,
  type Recovery,
  type Search,
  type Snapshot,
  type Vision,
} from "./api";
import {
  Badge,
  Button,
  Card,
  Dialog,
  Empty,
  Metric,
  Skeleton,
  Table,
} from "./ui";

export function ControlsPage({
  chaos,
  data,
}: {
  chaos: boolean;
  data: Snapshot;
}) {
  const cache = useQueryClient();
  const [target, setTarget] = useState("payment");
  const [experiment, setExperiment] = useState("payment-outage");
  const [duration, setDuration] = useState(70);
  const [confirm, setConfirm] = useState(false);
  const [previewed, setPreviewed] = useState("");
  const key = chaos ? `${experiment}:${duration}` : target;
  const state = useQuery({
    queryKey: ["recovery"],
    queryFn: () => api<Recovery>("recovery"),
    refetchInterval: 4000,
  });
  const action = useMutation({
    mutationFn: (dryRun: boolean) =>
      chaos
        ? send<{ status: string; verified?: boolean }>("chaos", {
            experiment,
            duration,
            dry_run: dryRun,
            approved: !dryRun,
          })
        : send<{ status: string; verified?: boolean }>("recovery", {
            target,
            dry_run: dryRun,
            approved: !dryRun,
          }),
    onSuccess: (_, dryRun) => {
      setPreviewed(dryRun ? key : "");
      void cache.invalidateQueries({ queryKey: ["recovery"] });
    },
  });
  const toggle = useMutation({
    mutationFn: (stopped: boolean) =>
      send<Recovery>("emergency-stop", { stopped }),
    onSuccess: (current) => cache.setQueryData(["recovery"], current),
  });
  const restore = useMutation({
    mutationFn: () => send<Recovery>("cleanup", { stopped: true }),
    onSuccess: (current) => cache.setQueryData(["recovery"], current),
  });
  const selected = data.workloads.find((row) => row.name === target);
  const incident = data.incidents.find((row) => row.target === target);
  const alternative = useQuery({
    queryKey: ["recovery-plan", incident?.target, incident?.evidence.join(",")],
    enabled: !chaos && !!incident,
    queryFn: () =>
      api<Search[]>(`search?failures=${encodeURIComponent(target)}`),
  });
  return (
    <>
      <Card
        title={
          chaos
            ? "Controlled outage experiment"
            : "Restore declared replica baseline"
        }
        description={
          chaos
            ? "Run a bounded storefront outage, configuration, scheduling, or resource experiment."
            : "Preview and approve a scale-to-baseline action for a labeled lab workload."
        }
        action={
          <Badge tone={state.data?.stopped ? "critical" : "info"}>
            {state.data?.stopped
              ? "Emergency stop active"
              : state.data?.mode || "Checking mode"}
          </Badge>
        }
      >
        <div className="toolbar padded">
          {chaos ? (
            <>
              <select
                aria-label="Outage experiment"
                value={experiment}
                onChange={(e) => setExperiment(e.target.value)}
              >
                <option value="payment-outage">Payment outage</option>
                <option value="redis-outage">Redis outage</option>
                <option value="multiple-outages">
                  Payment and Redis outages
                </option>
                <option value="invalid-configuration">
                  Invalid workload configuration
                </option>
                <option value="cpu-overload">CPU overload</option>
                <option value="memory-pressure">Memory pressure</option>
                <option value="traffic-spike">Storefront traffic spike</option>
                <option value="insufficient-capacity">
                  Insufficient scheduling capacity
                </option>
              </select>
              <label>
                Duration (s){" "}
                <input
                  type="number"
                  min={10}
                  max={90}
                  value={duration}
                  onChange={(e) => setDuration(Number(e.target.value))}
                />
              </label>
            </>
          ) : (
            <select
              aria-label="Recovery target"
              value={target}
              onChange={(e) => setTarget(e.target.value)}
            >
              <option value="payment">payment</option>
              <option value="redis">redis</option>
            </select>
          )}
          <Button
            disabled={action.isPending || data.connection !== "live"}
            onClick={() => action.mutate(true)}
          >
            <ShieldCheck size={16} />
            Validate dry run
          </Button>
          <Button
            kind="primary"
            disabled={
              action.isPending ||
              previewed !== key ||
              state.data?.stopped ||
              state.data?.mode === "disabled"
            }
            onClick={() => setConfirm(true)}
          >
            {chaos ? "Approve experiment" : "Approve recovery"}
          </Button>
          {chaos && (
            <Button
              disabled={!state.data?.pending.length || restore.isPending}
              onClick={() => restore.mutate()}
            >
              Restore experiments
            </Button>
          )}
          <Button
            kind={state.data?.stopped ? "" : "danger"}
            disabled={toggle.isPending || !state.data}
            onClick={() => toggle.mutate(!state.data?.stopped)}
          >
            {state.data?.stopped ? "Resume operations" : "Emergency stop"}
          </Button>
        </div>
        {confirm && (
          <Dialog
            title={chaos ? "Start controlled outage?" : "Apply lab recovery?"}
            onClose={() => setConfirm(false)}
          >
            <p>
              {chaos
                ? `The target will be restored after ${duration} seconds.`
                : `Restore ${target} to one desired replica and verify readiness.`}
            </p>
            <Button
              kind="primary"
              onClick={() => {
                setConfirm(false);
                action.mutate(false);
              }}
            >
              Confirm
            </Button>
          </Dialog>
        )}
        {(action.error || toggle.error || restore.error || state.error) && (
          <Empty
            error
            title={
              (action.error || toggle.error || restore.error || state.error)
                ?.message || "Operation unavailable"
            }
          />
        )}
        {action.isPending && (
          <div className="padded">
            <Badge tone="brand">Operation in progress</Badge>
          </div>
        )}
        {action.data && (
          <div className="padded" role="status">
            <Badge
              tone={action.data.verified === false ? "warning" : "healthy"}
            >
              {action.data.verified === true
                ? "Readiness verified"
                : action.data.verified === false
                  ? "Readiness verification timed out"
                  : action.data.status}
            </Badge>
          </div>
        )}
        {chaos &&
          state.data?.pending.map((row) => (
            <div className="padded" key={row.target}>
              <Badge
                tone={row.state === "cleanup required" ? "critical" : "brand"}
              >
                {row.target} ·{" "}
                {row.state === "cleanup required"
                  ? "cleanup required"
                  : `cleanup scheduled at ${new Date(row.due * 1000).toLocaleTimeString()}`}
              </Badge>
            </div>
          ))}
      </Card>
      {chaos && (
        <Card
          title="Experiment observations"
          description="Live replica readiness and resource evidence"
        >
          {state.data?.pending.length ? (
            <Table
              headings={[
                "Workload",
                "Ready",
                "CPU",
                "Memory",
                "Source",
                "Evidence",
              ]}
              rows={data.workloads
                .filter(
                  (row) =>
                    state.data?.pending.some(
                      (item) => item.target === row.name,
                    ) ||
                    (row.name === "gateway" &&
                      state.data?.pending.some(
                        (item) => item.target === "fault-traffic",
                      )),
                )
                .map((row) => [
                  row.name,
                  row.ready,
                  value(row.cpu, " mCPU"),
                  value(row.memory, " MiB"),
                  row.metrics_source || "—",
                  data.incidents
                    .find((item) => item.target === row.name)
                    ?.evidence.map(label)
                    .join(", ") || "—",
                ])}
            />
          ) : (
            <Empty title="No experiment in progress" />
          )}
        </Card>
      )}
      {!chaos && (
        <TemplateRecovery
          state={state.data}
          connected={data.connection === "live"}
        />
      )}
      {!chaos && <CapacityCheck connected={data.connection === "live"} />}
      {!chaos && (
        <div className="dashboard-grid">
          <Card
            title="Selected workload"
            description="Observed state and declared recovery target"
          >
            {selected ? (
              <Table
                headings={["Desired", "Ready", "Baseline", "Health"]}
                rows={[
                  [
                    selected.replicas,
                    selected.ready,
                    selected.baseline,
                    <Badge key="health" tone={selected.health}>
                      {selected.health}
                    </Badge>,
                  ],
                ]}
              />
            ) : (
              <Empty title="No live workload observation" />
            )}
          </Card>
          <Card
            title="Alternative search strategies"
            description="Modeled recovery plans from the incident snapshot"
          >
            {alternative.data ? (
              <Table
                headings={["Strategy", "Plan", "Cost"]}
                rows={alternative.data.map((row) => [
                  row.algorithm,
                  row.actions.join(", "),
                  value(row.cost),
                ])}
              />
            ) : (
              <Empty title="Select a workload with an active incident" />
            )}
          </Card>
        </div>
      )}
      <Card
        title="Action audit log"
        description="Dry runs, activity, and verification outcomes"
      >
        {state.data?.audit.length ? (
          <AuditTable rows={state.data.audit} />
        ) : (
          <Empty title="No actions recorded" />
        )}
      </Card>
    </>
  );
}

function AuditTable({ rows }: { rows: Audit[] }) {
  return (
    <Table
      headings={["Time", "Target", "Source", "Mode", "Status"]}
      rows={rows.map((row) => [
        clock(row.recorded_at),
        row.target,
        row.source,
        row.dry_run ? "Dry run" : "Live",
        <Badge
          key={row.id}
          tone={
            row.status === "verified"
              ? "healthy"
              : row.status === "rejected"
                ? "critical"
                : "info"
          }
        >
          {row.status}
        </Badge>,
      ])}
    />
  );
}

export function Diagnostics() {
  const [file, setFile] = useState<File>();
  const [original, setOriginal] = useState("");
  const [dragging, setDragging] = useState(false);
  const [showBoxes, setShowBoxes] = useState(true);
  const [zoom, setZoom] = useState(100);
  const [rawText, setRawText] = useState(false);
  useEffect(() => {
    if (!file) return;
    const url = URL.createObjectURL(file);
    setOriginal(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);
  const ocr = useMutation({
    mutationFn: (input: File) =>
      api<Vision>("vision", {
        method: "POST",
        headers: { "Content-Type": input.type },
        body: input,
      }),
  });
  const choose = (input?: File) => {
    if (input) {
      setFile(input);
      setZoom(100);
      setRawText(false);
      ocr.reset();
    }
  };
  const result = ocr.data;
  return (
    <>
      <Card
        title="Analyze infrastructure screenshot"
        description="Upload a terminal, Kubernetes, Docker, CI, or monitoring screenshot."
      >
        <label
          className={`upload ${dragging ? "dragging" : ""}`}
          onDragOver={(event) => {
            event.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            choose(event.dataTransfer.files[0]);
          }}
        >
          <UploadCloud size={26} />
          <strong>{file?.name || "Drop a screenshot or choose a file"}</strong>
          <small>PNG, JPEG, or WebP · up to 5 MB</small>
          <input
            type="file"
            accept="image/png,image/jpeg,image/webp"
            aria-label="Choose screenshot"
            onChange={(event) => choose(event.target.files?.[0])}
          />
        </label>
        <div className="toolbar padded">
          <Button
            kind="primary"
            disabled={!file || ocr.isPending}
            onClick={() => file && ocr.mutate(file)}
          >
            Analyze screenshot
          </Button>
          {result && (
            <label>
              <input
                type="checkbox"
                checked={showBoxes}
                onChange={(event) => setShowBoxes(event.target.checked)}
              />{" "}
              Show OCR bounds
            </label>
          )}
        </div>
        {ocr.error && <Empty title={ocr.error.message} error />}
        {ocr.isPending && <Skeleton />}
      </Card>
      {original && (
        <div className="dashboard-grid">
          <Card title="Original screenshot">
            <div className="preview">
              <img src={original} alt="Original uploaded screenshot" />
            </div>
          </Card>
          <Card
            title="Processed screenshot"
            description={
              result
                ? `${result.preprocessing} · ${result.boxes.length} words · ${result.redactions} lines redacted`
                : undefined
            }
            action={
              result && (
                <select
                  aria-label="Screenshot zoom"
                  value={zoom}
                  onChange={(event) => setZoom(Number(event.target.value))}
                >
                  <option value={100}>Fit</option>
                  <option value={150}>150%</option>
                  <option value={200}>200%</option>
                  <option value={300}>300%</option>
                </select>
              )
            }
          >
            {result ? (
              <div className="preview">
                <div
                  className="ocr-image"
                  style={
                    zoom === 100
                      ? undefined
                      : { width: `${zoom}%`, maxWidth: "none" }
                  }
                >
                  <img
                    src={`data:image/png;base64,${result.processed}`}
                    alt="Processed screenshot with sensitive lines redacted"
                  />
                  {showBoxes &&
                    result.boxes.map((box, i) => (
                      <span
                        key={i}
                        title={`${box.text} · ${box.confidence}%`}
                        style={{
                          left: `${(box.left / result.width) * 100}%`,
                          top: `${(box.top / result.height) * 100}%`,
                          width: `${(box.width / result.width) * 100}%`,
                          height: `${(box.height / result.height) * 100}%`,
                        }}
                      />
                    ))}
                </div>
              </div>
            ) : (
              <Empty title="Analyze the screenshot to see the processed image" />
            )}
          </Card>
        </div>
      )}
      {result && (
        <div className="dashboard-grid">
          <Card
            title="Extracted text"
            description={`Average confidence · ${value(result.confidence, "%")} · ${result.elapsed_ms} ms`}
            action={
              <select
                aria-label="Extracted text version"
                value={rawText ? "raw" : "normalized"}
                onChange={(event) => setRawText(event.target.value === "raw")}
              >
                <option value="normalized">Normalized</option>
                <option value="raw">Original OCR</option>
              </select>
            }
          >
            <pre>
              {(rawText ? result.raw_text : result.text) ||
                "No text recognized."}
            </pre>
          </Card>
          <Card
            title="Diagnostic evidence"
            description="Correlates screenshot signals with live workload observations"
          >
            <div className="padded stacked">
              <div className="chips">
                {result.detected.map((item) => (
                  <Badge key={item} tone="purple">
                    {item}
                  </Badge>
                ))}
              </div>
              <p>
                {result.live_matches.length
                  ? `Matching observations · ${result.live_matches.join(", ")}`
                  : "No matching live workload observation."}
              </p>
              {!!result.findings?.length && (
                <Table
                  headings={[
                    "Kubernetes reason",
                    "Workload",
                    "Ready",
                    "Evidence",
                  ]}
                  rows={result.findings.map((item) => [
                    item.reason,
                    item.workload ?? "—",
                    item.readiness ?? "—",
                    item.evidence,
                  ])}
                />
              )}
              {result.expert.map((row) => (
                <div key={row.rule}>
                  <strong>{label(row.conclusion)}</strong>
                  <p>{row.recommendation}</p>
                </div>
              ))}
              {result.prolog.hypotheses.map((row) => (
                <p key={row.hypothesis}>Prolog · {label(row.hypothesis)}</p>
              ))}
            </div>
          </Card>
        </div>
      )}
    </>
  );
}

type Comparison = {
  seconds_to_detect: number;
  seconds_until_observed_ready: number;
  restoration: string;
};
type Report = {
  baseline: { native_baseline: Comparison; kubepilot: Comparison }[];
  evaluation: {
    count: number;
    character_error_rate: number;
    word_error_rate: number;
    extraction_precision: number | null;
    extraction_recall: number;
  }[];
  metric: { availability: number | null }[];
  audit: Audit[];
  incident: {
    state: string;
    opened: string;
    resolved?: string;
    seconds_to_detect?: number;
    target: string;
  }[];
  search: { results: Search[] }[];
  optimization: {
    seed: number;
    initial_cost: number;
    hill_cost: number;
    genetic_cost: number;
  }[];
  ocr: { confidence: number | null; detected: string[]; redactions: number }[];
};

export function Reports() {
  const query = useQuery({
    queryKey: ["reports"],
    queryFn: () => api<Report>("reports"),
    refetchInterval: 10000,
  });
  if (query.isLoading) return <Skeleton />;
  if (!query.data)
    return (
      <Empty title={query.error?.message || "Reports unavailable"} error />
    );
  const data = query.data;
  const resolved = data.incident.filter((row) => row.resolved);
  const detected = data.incident.filter(
    (row) => row.state === "active" && row.seconds_to_detect != null,
  );
  const detection = detected.length
    ? Math.round(
        (100 *
          detected.reduce(
            (total, row) => total + (row.seconds_to_detect ?? 0),
            0,
          )) /
          detected.length,
      ) / 100
    : null;
  const baseline = data.baseline?.[0];
  const ocrQuality = data.evaluation?.[0];
  const percent = (ratio: number | null) =>
    ratio == null ? "—" : `${(ratio * 100).toFixed(1)}%`;
  const average = resolved.length
    ? Math.round(
        resolved.reduce(
          (sum, item) =>
            sum + (Date.parse(item.resolved ?? "") - Date.parse(item.opened)),
          0,
        ) /
          resolved.length /
          1000,
      )
    : null;
  const readings = data.metric.flatMap((row) =>
    row.availability == null ? [] : [row.availability],
  );
  const availability = readings.length
    ? Math.round((readings.reduce((a, b) => a + b, 0) / readings.length) * 10) /
      10
    : null;
  const verified = data.audit.filter(
    (row) => row.status === "verified" && row.source === "recovery",
  ).length;
  const attempts = data.audit.filter(
    (row) => row.status === "applied" && row.source === "recovery",
  ).length;
  return (
    <>
      <div className="metrics-grid">
        <Metric
          name="Mean observed recovery"
          amount={value(average, " s")}
          detail={`${resolved.length} resolved incidents`}
        />
        <Metric
          name="Observed availability"
          amount={value(availability, "%")}
          detail={`${readings.length} recent samples`}
        />
        <Metric
          name="Operator recovery success"
          amount={
            attempts ? `${Math.round((verified / attempts) * 100)}%` : "—"
          }
          detail={`${verified} verified of ${attempts} applied`}
        />
        <Metric
          name="Mean time to detect"
          amount={value(detection, " s")}
          detail={`${detected.length} paired outage observations`}
        />
      </div>
      <Card
        title="Search benchmarks"
        description="Measurements from the most recent executed search experiment"
        action={
          <div className="toolbar">
            <a className="button" href="/api/reports.csv">
              <Download size={14} />
              CSV
            </a>
            <a
              className="button"
              href="/api/reports"
              download="kubepilot-report.json"
            >
              <Download size={14} />
              JSON
            </a>
          </div>
        }
      >
        {data.search[0] ? (
          <Table
            headings={[
              "Algorithm",
              "Explored",
              "Generated",
              "Cost",
              "Duration (ms)",
            ]}
            rows={data.search[0].results.map((row) => [
              row.algorithm,
              row.explored,
              row.generated,
              value(row.cost),
              row.duration_ms,
            ])}
          />
        ) : (
          <Empty title="No search benchmarks recorded" />
        )}
      </Card>
      <div className="dashboard-grid">
        <Card title="Optimization results" description="Estimated hourly costs">
          {data.optimization.length ? (
            <Table
              headings={["Seed", "Initial", "Hill", "Genetic"]}
              rows={data.optimization
                .slice(0, 6)
                .map((row) => [
                  row.seed,
                  row.initial_cost,
                  row.hill_cost,
                  row.genetic_cost,
                ])}
            />
          ) : (
            <Empty title="No recorded optimization experiments" />
          )}
        </Card>
        <Card
          title="OCR observations"
          description="Recognition confidence from completed uploads"
        >
          {data.ocr.length ? (
            <Table
              headings={["Confidence", "Signals", "Redacted lines"]}
              rows={data.ocr
                .slice(0, 6)
                .map((row) => [
                  value(row.confidence, "%"),
                  row.detected.join(", "),
                  row.redactions,
                ])}
            />
          ) : (
            <Empty title="No OCR runs recorded" />
          )}
        </Card>
      </div>
      <div className="dashboard-grid">
        <Card
          title="Kubernetes baseline comparison"
          description="Measured payment outage and restoration"
        >
          {baseline ? (
            <Table
              headings={["Run", "Detection", "Ready", "Restoration"]}
              rows={[
                {
                  name: "Native observation",
                  result: baseline.native_baseline,
                },
                { name: "KubePilot", result: baseline.kubepilot },
              ].map(({ name, result }) => [
                name,
                value(result.seconds_to_detect, " s"),
                value(result.seconds_until_observed_ready, " s"),
                result.restoration,
              ])}
            />
          ) : (
            <Empty title="No paired recovery benchmark recorded" />
          )}
        </Card>
        <Card
          title="OCR extraction quality"
          description="Measured against labeled synthetic terminal screenshots"
        >
          {ocrQuality ? (
            <Table
              headings={[
                "Fixtures",
                "Character error",
                "Word error",
                "Precision",
                "Recall",
              ]}
              rows={[
                [
                  ocrQuality.count,
                  percent(ocrQuality.character_error_rate),
                  percent(ocrQuality.word_error_rate),
                  percent(ocrQuality.extraction_precision),
                  percent(ocrQuality.extraction_recall),
                ],
              ]}
            />
          ) : (
            <Empty title="No labeled OCR evaluation recorded" />
          )}
        </Card>
      </div>
      <Card title="Incident timeline" description="Observed lifecycle changes">
        {data.incident.length ? (
          <Table
            headings={["Workload", "State", "Opened", "Resolved"]}
            rows={data.incident.map((row) => [
              row.target,
              row.state,
              clock(row.opened),
              row.resolved ? clock(row.resolved) : "—",
            ])}
          />
        ) : (
          <Empty title="No recorded incidents" />
        )}
      </Card>
    </>
  );
}
