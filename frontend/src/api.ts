export type Workload = {
  name: string;
  health: "healthy" | "warning" | "critical";
  ready: number;
  replicas: number;
  baseline: number;
  cpu: number | null;
  memory: number | null;
  restarts: number;
  reasons: string[];
  metrics_source?: string | null;
  depends_on: string[];
  pods: { name: string; node: string; phase: string }[];
};
export type Rule = {
  rule: string;
  requires: string[];
  conclusion: string;
  recommendation: string;
};
export type Proof = {
  goal: string;
  proven: boolean;
  source: string;
  children: Proof[];
};
export type Incident = {
  id: string;
  target: string;
  severity: "warning" | "critical";
  evidence: string[];
  impact: string[];
  hypotheses: Rule[];
  proof: Proof;
  opened: string;
  state: string;
};
export type Sample = {
  recorded_at: string;
  cpu: number | null;
  memory: number | null;
  availability: number | null;
  latency?: number;
  error_rate?: number;
};
export type Snapshot = {
  context: string;
  at: string;
  connection: "live" | "disconnected" | "error";
  summary: {
    healthy: number;
    total: number;
    ready: number;
    baseline: number;
    availability: number | null;
    cpu: number | null;
    memory: number | null;
  };
  workloads: Workload[];
  incidents: Incident[];
  nodes: string[];
  history: Sample[];
  events: {
    reason: string;
    target: string;
    type: string;
    count: number;
    at: string;
  }[];
  services: { name: string; type: string; ports: number[] }[];
  traffic_delta?: { latency: number; error_rate: number; requests: number };
};
export type Search = {
  algorithm: string;
  initial: string[];
  goal: string[];
  found: boolean;
  actions: string[];
  path: string[][];
  cost: number | null;
  explored: number;
  generated: number;
  peak_frontier: number;
  duration_ms: number;
  trace: {
    state: string[];
    parent: string[] | null;
    depth: number;
    g: number;
    h: number;
    f: number;
    frontier: string[][];
    frontier_details: { state: string[]; g: number; h: number; f: number }[];
    path: string[][];
    limit: number | null;
  }[];
};
export type Audit = {
  plan_id?: string;
  id: number;
  recorded_at: string;
  target: string;
  source: string;
  status: string;
  dry_run: boolean;
};
export type Recovery = {
  mode: string;
  stopped: boolean;
  audit: Audit[];
  pending: { target: string; due: number; state: string }[];
};
export type NodeUsage = {
  node: string;
  cpu: number;
  memory: number;
  cpu_capacity: number;
  memory_capacity: number;
};
export type Placement = {
  usage: NodeUsage[];
  placement: number[];
  cost: number;
  duration_ms: number;
  violations: string[];
  history: {
    step: number;
    placement: number[];
    fitness: number;
    average?: number;
    feasible_average?: number | null;
    feasible_share?: number;
    population?: number[];
    reproduction?: {
      parents: number[][];
      tournament_scores: number[][];
      split: number;
      crossover: number[];
      offspring: number[];
      mutations: { gene: number; before: number; after: number }[];
      elites: number[][];
      offspring_fitness: number;
    };
    neighbors?: [number, number[]][];
    accepted?: number[];
  }[];
};
export type Optimization = {
  initial_usage: NodeUsage[];
  input_source: string;
  initial: number[];
  initial_cost: number;
  seed: number;
  nodes: { name: string; hourly: number }[];
  workloads: { name: string; cpu: number; memory: number }[];
  hill: Placement;
  genetic: Placement;
};
export type Knowledge = {
  facts: Record<string, string[]>;
  incidents: Incident[];
  result: {
    available: boolean;
    hypotheses: { service: string; hypothesis: string }[];
    dependencies: { consumer: string; provider: string }[];
  };
};
export type MetricHistory = {
  status: "available" | "partial" | "unavailable";
  unavailable: string[];
  points: (Sample & {
    requests: number | null;
    error_rate: number | null;
    p95_latency: number | null;
  })[];
};

export type Vision = {
  raw_text: string;
  preprocessing: string;
  elapsed_ms: number;
  findings: {
    reason: string;
    workload: string | null;
    readiness: string | null;
    evidence: string;
  }[];
  text: string;
  processed: string;
  width: number;
  height: number;
  confidence: number | null;
  redactions: number;
  detected: string[];
  live_matches: string[];
  expert: Rule[];
  boxes: {
    text: string;
    confidence: number;
    left: number;
    top: number;
    width: number;
    height: number;
  }[];
  prolog: Knowledge["result"];
};

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch("/api/" + path, options);
  if (!response.ok) {
    const result = await response.json().catch(() => null);
    throw new Error(
      typeof result?.detail === "string"
        ? result.detail
        : "The request could not be completed.",
    );
  }
  return response.json();
}
export function send<T>(path: string, data: object) {
  return api<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}
export const clock = (date: string) =>
  new Intl.DateTimeFormat(undefined, {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(new Date(date));
export const value = (number?: number | null, unit = "") =>
  number == null ? "—" : number + unit;
export const stateName = (state: string[]) =>
  state.length ? state.join(" · ") : "All services restored";
export const label = (text: string) => text.replaceAll("_", " ");
