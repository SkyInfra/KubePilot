"""FastAPI transport for monitoring, experiments, and the operator controls."""

import asyncio
import csv
import io
import logging
from contextlib import asynccontextmanager, suppress
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query, Request, WebSocket
from fastapi.responses import Response
from kubernetes.client.exceptions import ApiException
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.websockets import WebSocketDisconnect

from infra.generate import DEPENDENCIES

from . import config, prometheus
from .agents import Operations
from .kube import Kubernetes
from .recovery import EXPERIMENTS
from .search import dependencies
from .storage import Storage

LOG = logging.getLogger("kubepilot")
LOCAL_ORIGINS = {
    "http://127.0.0.1:5173",
    "http://localhost:5173",
    "http://127.0.0.1:8000",
    "http://localhost:8000",
}
SAMPLE_FAILURES = ["checkout", "payment", "redis"]


async def supervise(ops):
    while True:
        await asyncio.to_thread(ops.poll)
        if ops.recovery.kube:
            await asyncio.to_thread(ops.recovery.cleanup)
            if ops.recovery.mode == "automatic" and not ops.recovery.stopped:
                for incident in (ops.snapshot or {}).get("incidents", []):
                    if incident["proof"]["proven"] and any(
                        row["target"] == incident["target"] for row in ops.recovery.pending()
                    ):
                        with suppress(ValueError, ApiException):
                            await asyncio.to_thread(
                                ops.execution.execute, incident["target"], False, False, True
                            )
        await asyncio.sleep(config.POLL_SECONDS)


@asynccontextmanager
async def lifespan(app):
    kube = None
    if config.CONTEXT:
        try:
            kube = Kubernetes(config.CONTEXT)
        except Exception as error:
            LOG.warning("Lab connection unavailable (%s)", type(error).__name__)
    ops = Operations(Storage(), kube)
    await asyncio.to_thread(ops.poll)
    app.state.ops = ops
    monitor = asyncio.create_task(supervise(ops))
    try:
        yield
    finally:
        monitor.cancel()
        with suppress(asyncio.CancelledError):
            await monitor


app = FastAPI(title="KubePilot", version="0.1.0", lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])


@app.middleware("http")
async def local_origin(request: Request, call_next):
    if request.method not in {"GET", "HEAD", "OPTIONS"} and request.headers.get(
        "origin"
    ) not in LOCAL_ORIGINS | {None}:
        return Response(status_code=403)
    return await call_next(request)


def operations(request: Request) -> Operations:
    return request.app.state.ops


@app.get("/api/snapshot")
def snapshot(request: Request):
    return operations(request).snapshot


@app.get("/api/metric-history")
def metric_history(minutes: Literal["15", "30", "60", "180"] = "15"):
    return prometheus.history(int(minutes))


@app.websocket("/api/events")
async def events(socket: WebSocket):
    if socket.headers.get("origin") not in LOCAL_ORIGINS | {None}:
        await socket.close(code=1008)
        return
    await socket.accept()
    try:
        while True:
            await socket.send_json(socket.app.state.ops.snapshot)
            await asyncio.sleep(config.POLL_SECONDS)
    except (WebSocketDisconnect, RuntimeError):
        pass


@app.get("/api/impact")
def impact(request: Request, target: str, algorithm: Literal["BFS", "DFS"] = "BFS"):
    try:
        return dependencies(operations(request).graph(), target, algorithm)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.get("/api/search")
def search(request: Request, failures: Annotated[list[str] | None, Query()] = None):
    ops = operations(request)
    graph = ops.graph() if failures else DEPENDENCIES
    try:
        results = ops.planner.benchmark(graph, failures or SAMPLE_FAILURES)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    ops.store.add("search", {"results": [{**row, "trace": None} for row in results]})
    return results


@app.get("/api/knowledge")
def knowledge(request: Request):
    ops = operations(request)
    incidents = ops.snapshot["incidents"]
    facts = {item["target"]: item["evidence"] for item in incidents}
    return dict(facts=facts, incidents=incidents, result=ops.diagnosis.diagnose(ops.graph(), facts))


@app.get("/api/optimization")
def optimize(request: Request, seed: int = 27, profile: Literal["reference", "live"] = "reference"):
    ops = operations(request)
    try:
        result = ops.optimization.run(
            seed, ops.snapshot["workloads"] if profile == "live" else None
        )
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    ops.store.add(
        "optimization",
        {
            "seed": seed,
            "initial_cost": result["initial_cost"],
            "hill_cost": result["hill"]["cost"],
            "genetic_cost": result["genetic"]["cost"],
        },
    )
    return result


@app.get("/api/constraints")
def constraints(
    request: Request,
    profile: Literal["reference", "live"] = "reference",
    scenario: Literal["standard", "single"] = "standard",
):
    ops = operations(request)
    try:
        return ops.constraints.solve(
            ops.snapshot["workloads"] if profile == "live" else None, single=scenario == "single"
        )
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


class RecoveryInput(BaseModel):
    target: Literal["payment", "redis"]
    approved: bool = False
    dry_run: bool = True


class TemplatePreviewInput(BaseModel):
    action: Literal["image", "resources", "configuration", "reschedule"]
    targets: list[Literal["payment", "checkout"]] = Field(min_length=1, max_length=2)


class CapacityInput(BaseModel):
    target: Literal["payment", "checkout"] = "payment"
    cpu_m: int = Field(ge=1, le=128_000)
    memory_mib: int = Field(ge=1, le=262_144)


class TemplateApplyInput(BaseModel):
    plan_id: str = Field(pattern=r"^[a-f0-9]{32}$")
    approved: bool = False


class ExperimentInput(BaseModel):
    experiment: str = Field(max_length=40)
    approved: bool = False
    dry_run: bool = True
    duration: int = Field(default=45, ge=10, le=90)


class ControlInput(BaseModel):
    stopped: bool


def mutation(call, *args):
    try:
        return call(*args)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error
    except ApiException as error:
        raise HTTPException(
            409, f"Kubernetes rejected the request (HTTP {error.status})."
        ) from error


@app.get("/api/recovery")
def recovery_state(request: Request):
    return operations(request).recovery.state()


@app.post("/api/recovery")
def recover(payload: RecoveryInput, request: Request):
    return mutation(
        operations(request).execution.execute, payload.target, payload.approved, payload.dry_run
    )


@app.post("/api/recovery/capacity")
def simulate_capacity(payload: CapacityInput, request: Request):
    kube = operations(request).recovery.kube
    if not kube:
        raise HTTPException(409, "Connect the lab to check live scheduling capacity.")
    resources = {"cpu": f"{payload.cpu_m}m", "memory": f"{payload.memory_mib}Mi"}
    return mutation(
        kube.capacity_check, payload.target, {"requests": resources, "limits": resources}
    )


@app.post("/api/recovery/template/preview")
def preview_template(payload: TemplatePreviewInput, request: Request):
    try:
        return mutation(operations(request).templates.preview, payload.action, payload.targets)
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from error


@app.post("/api/recovery/template/apply")
def apply_template(payload: TemplateApplyInput, request: Request):
    return mutation(operations(request).templates.execute, payload.plan_id, payload.approved)


@app.post("/api/emergency-stop")
def stop(payload: ControlInput, request: Request):
    return operations(request).recovery.emergency_stop(payload.stopped)


@app.post("/api/chaos")
def chaos(payload: ExperimentInput, request: Request):
    if payload.experiment not in EXPERIMENTS:
        raise HTTPException(422, "Unknown lab experiment.")
    return mutation(
        operations(request).recovery.inject,
        payload.experiment,
        payload.approved,
        payload.dry_run,
        payload.duration,
    )


@app.post("/api/cleanup")
def cleanup(payload: ControlInput, request: Request):
    if not payload.stopped:
        raise HTTPException(422, "Confirm experiment restoration.")
    return operations(request).recovery.cleanup(True)


@app.post("/api/vision")
async def ocr(request: Request):
    if request.headers.get("content-type") not in {"image/png", "image/jpeg", "image/webp"}:
        raise HTTPException(415, "Choose a PNG, JPG, or WebP screenshot.")
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 5_000_000:
            raise HTTPException(413, "Image exceeds 5 MB.")
        data.extend(chunk)
    ops = operations(request)
    try:
        result = await asyncio.to_thread(ops.visual.inspect, bytes(data), ops.snapshot)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except (RuntimeError, OSError) as error:
        raise HTTPException(503, "OCR engine could not process this screenshot.") from error
    ops.store.add("ocr", {key: result[key] for key in ("detected", "confidence", "redactions")})
    return result


@app.get("/api/reports")
def reports(request: Request):
    store = operations(request).store
    return {
        kind: store.recent(kind, 60)
        for kind in (
            "metric",
            "incident",
            "audit",
            "search",
            "optimization",
            "ocr",
            "baseline",
            "evaluation",
        )
    }


@app.get("/api/reports.csv")
def report_csv(request: Request):
    rows = operations(request).store.recent("metric", 500)
    stream = io.StringIO()
    columns = ["recorded_at", "availability", "cpu", "memory", "ready", "baseline"]
    writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return Response(
        stream.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="kubepilot-metrics.csv"'},
    )
