from __future__ import annotations

import re
from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.agents._schema_guard import sha256_of_obj
from maf.state.contracts import DevPlan, ApiEndpoint, DataModelEntity, DevTask


def _slug(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s.strip().lower()).strip("-")
    return s or "core"


def _stable_task_id(seed: dict[str, Any]) -> str:
    return f"task_{sha256_of_obj(seed)[:8]}"


def build_dev_plan(
    *,
    stories: list[dict[str, Any]] | None,
    uiux_pack: dict[str, Any] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
) -> dict[str, Any]:
    stories = list(stories or [])

    # Resources inferred deterministically from module-ish prefixes in titles.
    resources: set[str] = set()
    for s in stories:
        title = str(s.get("title") or "")
        prefix = title.split(":", 1)[0] if ":" in title else title.split(" ", 1)[0]
        resources.add(_slug(prefix))

    if not resources:
        resources = {"core"}

    resources_sorted = sorted(resources)

    endpoints: list[ApiEndpoint] = []
    for r in resources_sorted:
        endpoints.append(ApiEndpoint(resource=r, method="GET", path=f"/{r}"))
        endpoints.append(ApiEndpoint(resource=r, method="POST", path=f"/{r}"))
        endpoints.append(ApiEndpoint(resource=r, method="GET", path=f"/{r}/{{id}}"))
        endpoints.append(ApiEndpoint(resource=r, method="PUT", path=f"/{r}/{{id}}"))

    data_models: list[DataModelEntity] = []
    for r in resources_sorted:
        name = r.replace("-", "_").title().replace("_", "")
        data_models.append(DataModelEntity(name=name, key_fields=["id", "created_at", "updated_at"]))

    notes: list[str] = []
    if context_pack and context_pack.get("domain"):
        notes.append(f"Domain: {context_pack.get('domain')}")
    if domain_pack and domain_pack.get("ontology_ref"):
        notes.append(f"Ontology: {domain_pack.get('ontology_ref')}")
    if uiux_pack:
        notes.append("UI/UX pack is available; align API and UI components.")

    # Deterministic ordered tasks: DB → API → UI → Tests → Docs
    tasks: list[DevTask] = []
    task_specs = [
        ("DB", "Define data models and migrations"),
        ("API", "Implement REST endpoints"),
        ("UI", "Implement screens and components"),
        ("Tests", "Add unit/integration tests"),
        ("Docs", "Update API and implementation docs"),
    ]

    for category, title in task_specs:
        tid = _stable_task_id({"category": category, "resources": resources_sorted})
        tasks.append(DevTask(id=tid, title=title, category=category))

    nfr_plan = [
        "Security: authn/authz checks for all endpoints.",
        "Performance: add pagination and basic caching where needed.",
        "Observability: trace key steps and error paths.",
    ]

    plan = DevPlan(
        architecture_notes=notes,
        api_endpoints=endpoints,
        data_models=data_models,
        tasks=tasks,
        non_functional_plan=nfr_plan,
    )

    return plan.model_dump()


async def run_leaddev_agent(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    stories: list[dict[str, Any]] | None,
    uiux_pack: dict[str, Any] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
    rag_hits: list[dict[str, Any]] | None = None,
    rag_manifest_hash: str | None = None,
) -> dict[str, Any]:
    t0 = perf_counter()

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="leaddev_agent",
        type="agent_started",
        data={
            "node_id": node_id,
            "rag_hits_count": len(list(rag_hits or [])),
            "rag_manifest_hash": rag_manifest_hash,
        },
        node_id=node_id,
    )

    plan = build_dev_plan(
        stories=stories,
        uiux_pack=uiux_pack,
        context_pack=context_pack,
        domain_pack=domain_pack,
    )

    latency_ms = int((perf_counter() - t0) * 1000)

    await emit_trace(
        db=db,
        session_id=session_id,
        run_id=run_id,
        agent="leaddev_agent",
        type="agent_completed",
        data={
            "node_id": node_id,
            "endpoint_count": len((plan.get("api_endpoints") or [])),
            "task_count": len((plan.get("tasks") or [])),
        },
        latency_ms=latency_ms,
        node_id=node_id,
    )

    return plan
