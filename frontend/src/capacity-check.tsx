import { useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { send } from "./api";
import { Badge, Button, Card, Empty, Table } from "./ui";

type CapacityReport = {
  allowed: boolean;
  reasons: string[];
  required_pods: number;
  eligible_slots: number;
  request_cpu_m: number;
  request_memory_mib: number;
  quotas: {
    quota: string;
    resource: string;
    remaining: number;
    additional: number;
  }[];
  nodes: {
    name: string;
    cpu_allocatable_m: number;
    cpu_available_m: number;
    memory_allocatable_mib: number;
    memory_available_mib: number;
    fits: number;
    reasons: string[];
  }[];
};

export function CapacityCheck({ connected }: { connected: boolean }) {
  const [target, setTarget] = useState("payment");
  const [cpu, setCpu] = useState(16000);
  const [memory, setMemory] = useState(28);
  const mutation = useMutation({
    mutationFn: () =>
      send<CapacityReport>("recovery/capacity", {
        target,
        cpu_m: cpu,
        memory_mib: memory,
      }),
  });
  const data = mutation.data;
  return (
    <Card
      title="Live scheduling preflight"
      description="Evaluate a proposed replacement against allocatable resources, existing pod requests, and namespace quotas. This preview does not submit a rollout."
    >
      <form
        className="toolbar padded"
        onSubmit={(event) => {
          event.preventDefault();
          mutation.mutate();
        }}
      >
        <label>
          Workload{" "}
          <select
            value={target}
            onChange={(event) => {
              setTarget(event.target.value);
              mutation.reset();
            }}
          >
            <option value="payment">payment</option>
            <option value="checkout">checkout</option>
          </select>
        </label>
        <label>
          CPU (mCPU){" "}
          <input
            type="number"
            min={1}
            max={128000}
            value={cpu}
            onChange={(event) => {
              setCpu(event.target.valueAsNumber || 0);
              mutation.reset();
            }}
            required
          />
        </label>
        <label>
          Memory (MiB){" "}
          <input
            type="number"
            min={1}
            max={262144}
            value={memory}
            onChange={(event) => {
              setMemory(event.target.valueAsNumber || 0);
              mutation.reset();
            }}
            required
          />
        </label>
        <Button
          kind="primary"
          type="submit"
          disabled={!connected || mutation.isPending}
        >
          Check capacity
        </Button>
      </form>
      {mutation.isPending && (
        <p className="padded" role="status">
          Reading scheduling capacity…
        </p>
      )}
      {mutation.error && <Empty error title={mutation.error.message} />}
      {data && (
        <>
          <div className="padded" role="status">
            <Badge tone={data.allowed ? "healthy" : "critical"}>
              {data.allowed ? "Capacity feasible" : "Capacity rejected"}
            </Badge>
            <p>
              {data.required_pods} replacement pod(s) needed.{" "}
              {data.eligible_slots} current slot(s) fit {data.request_cpu_m}{" "}
              mCPU and {data.request_memory_mib} MiB per pod.
            </p>
            {!!data.reasons.length && (
              <ul>
                {data.reasons.map((reason) => (
                  <li key={reason}>{reason}</li>
                ))}
              </ul>
            )}
          </div>
          <Table
            headings={[
              "Node",
              "CPU available / allocatable",
              "Memory available / allocatable",
              "Placement",
            ]}
            rows={data.nodes.map((node) => [
              node.name,
              `${node.cpu_available_m} / ${node.cpu_allocatable_m} mCPU`,
              `${node.memory_available_mib.toFixed(0)} / ${node.memory_allocatable_mib.toFixed(0)} MiB`,
              node.reasons.join(" ") || `${node.fits} slot(s)`,
            ])}
          />
          {!!data.quotas.length && (
            <Table
              headings={["Quota", "Resource", "Remaining", "Additional"]}
              rows={data.quotas.map((row) => [
                row.quota,
                row.resource,
                row.resource.includes("memory")
                  ? `${(row.remaining / 1048576).toFixed(1)} MiB`
                  : row.resource.includes("cpu")
                    ? `${row.remaining * 1000} mCPU`
                    : row.remaining,
                row.resource.includes("memory")
                  ? `${(row.additional / 1048576).toFixed(1)} MiB`
                  : row.resource.includes("cpu")
                    ? `${row.additional * 1000} mCPU`
                    : row.additional,
              ])}
            />
          )}
        </>
      )}
    </Card>
  );
}
