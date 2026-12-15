import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { send, type Recovery } from "./api";
import { Badge, Button, Card, Dialog, Empty, Table } from "./ui";

type RolloutPlan = {
  plan_id: string;
  algorithm: string;
  explored: number;
  valid_for_seconds: number;
  steps: { target: string; fields: string[]; restart: boolean }[];
};
type RolloutOutcome = {
  verified: boolean;
  steps: { target: string; status: string; rollback?: string }[];
};

export function TemplateRecovery({
  state,
  connected,
}: {
  state?: Recovery;
  connected: boolean;
}) {
  const cache = useQueryClient();
  const [action, setAction] = useState("configuration");
  const [scope, setScope] = useState("payment");
  const [confirm, setConfirm] = useState(false);
  const [plan, setPlan] = useState<RolloutPlan>();
  const [operation, setOperation] = useState("");
  const refresh = () =>
    void cache.invalidateQueries({ queryKey: ["recovery"] });
  const preview = useMutation({
    mutationFn: () =>
      send<RolloutPlan>("recovery/template/preview", {
        action,
        targets: scope === "both" ? ["checkout", "payment"] : [scope],
      }),
    onSuccess: (result) => {
      setPlan(result);
      setOperation(result.plan_id);
      refresh();
    },
  });
  const apply = useMutation({
    mutationFn: (id: string) =>
      send<RolloutOutcome>("recovery/template/apply", {
        plan_id: id,
        approved: true,
      }),
    onSettled: refresh,
  });
  const audit = state?.audit.filter((row) => row.plan_id === operation) || [];
  const busy = preview.isPending || apply.isPending;

  return (
    <Card
      title="Deployment recovery"
      description="Restore version-controlled settings or roll out a replacement pod in the dedicated lab."
    >
      <div className="toolbar padded">
        <select
          aria-label="Deployment recovery action"
          value={action}
          disabled={busy}
          onChange={(event) => {
            setAction(event.target.value);
            setPlan(undefined);
          }}
        >
          <option value="configuration">Known-good configuration</option>
          <option value="image">Container image</option>
          <option value="resources">CPU and memory allocation</option>
          <option value="reschedule">Replace pod through rolling update</option>
        </select>
        <select
          aria-label="Deployment recovery scope"
          value={scope}
          disabled={busy}
          onChange={(event) => {
            setScope(event.target.value);
            setPlan(undefined);
          }}
        >
          <option value="payment">payment</option>
          <option value="checkout">checkout</option>
          <option value="both">payment and checkout</option>
        </select>
        <Button
          disabled={busy || !connected}
          onClick={() => {
            setPlan(undefined);
            apply.reset();
            preview.mutate();
          }}
        >
          Preview rollout
        </Button>
        <Button
          kind="primary"
          disabled={
            busy ||
            !plan ||
            !state ||
            state.stopped ||
            state.mode === "disabled"
          }
          onClick={() => setConfirm(true)}
        >
          Approve rollout
        </Button>
      </div>
      {confirm && plan && (
        <Dialog
          title="Apply the validated deployment plan?"
          onClose={() => setConfirm(false)}
        >
          <p>{plan.steps.map((step) => step.target).join(" → ")}</p>
          <Button
            kind="primary"
            onClick={() => {
              setConfirm(false);
              setPlan(undefined);
              apply.mutate(plan.plan_id);
            }}
          >
            Confirm rollout
          </Button>
        </Dialog>
      )}
      {(preview.error || apply.error) && (
        <Empty
          error
          title={
            (preview.error || apply.error)?.message ?? "Rollout unavailable"
          }
        />
      )}
      {busy && (
        <div className="padded" role="status">
          <Badge tone="brand">
            {apply.isPending
              ? "Checking rollout readiness"
              : "Validating with Kubernetes"}
          </Badge>
        </div>
      )}
      {plan && (
        <>
          <div className="padded">
            <Badge tone="info">
              {plan.algorithm} · {plan.explored} explored states ·{" "}
              {plan.valid_for_seconds}s approval window
            </Badge>
          </div>
          <Table
            headings={["Order", "Workload", "Validated changes"]}
            rows={plan.steps.map((step, i) => [
              i + 1,
              step.target,
              step.restart
                ? "Replace pod through rolling update"
                : step.fields.join(", "),
            ])}
          />
        </>
      )}
      {apply.data && (
        <div className="padded" role="status">
          <Badge tone={apply.data.verified ? "healthy" : "critical"}>
            {apply.data.verified
              ? "Rollout verified"
              : "Plan stopped before full verification"}
          </Badge>
          <ul>
            {apply.data.steps.map((step) => (
              <li key={step.target}>
                {step.target} · {step.status}
                {step.rollback && ` · ${step.rollback}`}
              </li>
            ))}
          </ul>
        </div>
      )}
      {audit.length > 0 && (
        <Table
          headings={["Time", "Workload", "Rollout timeline"]}
          rows={[...audit]
            .reverse()
            .map((row) => [
              new Date(row.recorded_at).toLocaleTimeString(),
              row.target,
              row.status,
            ])}
        />
      )}
    </Card>
  );
}
