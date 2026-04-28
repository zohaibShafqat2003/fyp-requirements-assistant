# -*- coding: utf-8 -*-
from __future__ import annotations

import logging
import re
from time import perf_counter
from typing import Any

from orchestrator.trace import emit_trace

from maf.agents._schema_guard import sha256_of_obj, stable_endpoint_id, stable_contract_id, normalize_resource_name
from maf.agents.normalize_guard import resolve_persona_to_canonical
from maf.agents.leaddev_domains import (
    resolve_domain,
    get_resource_fields,
    get_fk_hints,
    get_keyword_deps,
    get_readonly_personas,
    get_extra_authz,
    get_service_boundaries,
    get_pii_label,
)
from maf.state.contracts import (
    DevPlan,
    ApiEndpoint,
    DataModelEntity,
    DataModelField,
    DataModelRelation,
    DevTask,
    NfrControl,
    UIContract,
)

logger = logging.getLogger(__name__)


def _slug(s: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s.strip().lower()).strip("-")
    return s or "core"


def _model_name(slug: str) -> str:
    """Convert slug to PascalCase model name."""
    return slug.replace("-", "_").title().replace("_", "")


def _stable_task_id(seed: dict[str, Any]) -> str:
    return f"task_{sha256_of_obj(seed)[:8]}"


def _unique_strs(values: list[Any]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for v in values:
        s = str(v or "").strip()
        if not s or s in seen:
            continue
        seen.add(s)
        out.append(s)
    return out


def _grounding_from_evidence(evidence_ids: list[str], explicit: str | None = None) -> str:
    st = str(explicit or "").strip().lower()
    if st in {"supported", "unverified", "unsupported"}:
        return st
    return "supported" if evidence_ids else "unverified"


def _validate_endpoint_roles(
    endpoint_id: str,
    authz: list[str],
    allowed: set[str],
) -> list[str]:
    """Phase 6: Canonicalize endpoint authz roles against the allowed role set."""
    if not allowed:
        return authz
    _pseudo_tokens = {
        "authenticated",
        "authenticated_user",
        "logged_in",
        "any_authenticated",
        "public",
        "anonymous",
        "unauthenticated",
        "guest",
        "system",
    }

    clean: list[str] = []
    seen: set[str] = set()
    bad: list[str] = []
    for role in authz:
        role_s = str(role or "").strip()
        if not role_s:
            continue
        role_l = role_s.lower()
        if role_l in _pseudo_tokens:
            continue

        resolved, _mapped, reason = resolve_persona_to_canonical(
            raw_role=role_s,
            allowed_roles=sorted(allowed),
        )
        if resolved in allowed:
            k = resolved.lower()
            if k in seen:
                continue
            seen.add(k)
            clean.append(resolved)
            continue

        bad.append(role_s)
        logger.warning(
            "endpoint_authz_role_not_allowed: endpoint=%s role=%s reason=%s",
            endpoint_id,
            role_s,
            reason,
        )

    if bad and not clean:
        logger.warning(
            "endpoint_authz_roles_dropped: endpoint=%s rejected=%s",
            endpoint_id,
            bad,
        )
    return clean


# ── Standard fields every entity gets ─────────────────────────────────────────

_BASE_FIELDS: list[dict[str, Any]] = [
    {"name": "id", "type": "uuid", "constraints": ["PRIMARY KEY", "NOT NULL"]},
    {"name": "created_at", "type": "timestamp", "constraints": ["NOT NULL", "DEFAULT now()"]},
    {"name": "updated_at", "type": "timestamp", "constraints": ["NOT NULL", "DEFAULT now()"]},
    {"name": "status", "type": "varchar(32)", "constraints": ["NOT NULL", "DEFAULT 'active'"]},
    {"name": "created_by", "type": "uuid", "constraints": ["NOT NULL", "FK→User"]},
    # Soft-delete: records are never physically removed
    {"name": "deleted_at", "type": "timestamp", "constraints": ["NULLABLE", "INDEX"]},
    # Optimistic concurrency control
    {"name": "version", "type": "integer", "constraints": ["NOT NULL", "DEFAULT 1"]},
    # Row-level access control tenant
    {"name": "owner_role", "type": "varchar(64)", "constraints": ["NOT NULL", "INDEX"]},
]

# Extra fields are now loaded from leaddev_domains.py per domain.


def _fields_for_resource(slug: str, domain: str = "generic") -> list[DataModelField]:
    """Build column definitions for a resource.

    Looks up domain-specific + infra resource fields via leaddev_domains.
    Falls back to generic name + description if no match.
    """
    fields = [DataModelField(**f) for f in _BASE_FIELDS]
    resource_fields = get_resource_fields(domain)
    # Best-effort match: try exact, then first-word prefix
    extra = resource_fields.get(slug)
    if extra is None:
        for prefix, ef in resource_fields.items():
            if slug.startswith(prefix):
                extra = ef
                break
    if extra:
        fields.extend(DataModelField(**f) for f in extra)
    else:
        # Generic domain-agnostic fields
        fields.extend([
            DataModelField(name="name", type="varchar(200)", constraints=["NOT NULL"]),
            DataModelField(name="description", type="text", constraints=[]),
        ])
    return fields


def _infer_relations(resources: list[str], domain: str = "generic") -> dict[str, list[DataModelRelation]]:
    """Infer FK relationships between co-occurring resources."""
    canon = resolve_domain(domain)
    rels: dict[str, list[DataModelRelation]] = {r: [] for r in resources}
    resource_set = set(resources)

    # Domain + infra FK hints
    _fk_hints = get_fk_hints(domain)
    for src, tgt, rel_type in _fk_hints:
        if src in resource_set and tgt in resource_set:
            rels[src].append(DataModelRelation(
                target=_model_name(tgt),
                type=rel_type,
                foreign_key=f"{tgt}_id",
            ))
    # Reverse: one-to-many
    for src, tgt, _ in _fk_hints:
        if src in resource_set and tgt in resource_set:
            rels[tgt].append(DataModelRelation(
                target=_model_name(src),
                type="one-to-many",
                foreign_key=None,
            ))

    # Domain-specific keyword-based cross-references
    _slug_keywords_with_deps = get_keyword_deps(domain)

    _seen_rels: set[tuple[str, str]] = set()
    for r in resources:
        for keyword, deps in _slug_keywords_with_deps.items():
            if keyword in r:
                for dep_kw in deps:
                    for other in resources:
                        if other != r and dep_kw in other and (r, other) not in _seen_rels:
                            _seen_rels.add((r, other))
                            rels[r].append(DataModelRelation(
                                target=_model_name(other),
                                type="many-to-one",
                                foreign_key=f"{_slug(other)}_id",
                            ))
                            rels[other].append(DataModelRelation(
                                target=_model_name(r),
                                type="one-to-many",
                                foreign_key=None,
                            ))

    # Ensure every model has at least one relation (to a shared audit_logs)
    for r in resources:
        if not rels[r]:
            rels[r].append(DataModelRelation(
                target="AuditLogs",
                type="one-to-many",
                foreign_key=None,
            ))

    return rels


def _endpoint_authz(
    resource: str,
    method: str,
    resource_personas: dict[str, list[str]],
    domain: str = "generic",
) -> list[str]:
    """Determine roles allowed for an endpoint."""
    personas = resource_personas.get(resource, [])
    if not personas:
        return ["authenticated"]
    # Write operations require stricter roles — exclude domain-specific read-only personas
    if method in ("POST", "PUT", "DELETE", "PATCH"):
        readonly = get_readonly_personas(domain)
        writers = [p for p in personas if p.lower() not in readonly]
        return sorted(set(writers)) if writers else sorted(set(personas))
    return sorted(set(personas))


def _request_schema(method: str, resource: str, fields: list[DataModelField]) -> dict[str, str]:
    """Build request schema for an endpoint."""
    if method == "GET":
        return {
            "page": "integer",
            "limit": "integer",
            "cursor": "string",
            "sort": "string",
            "filter": "string",
            "fields": "string",
        }
    if method in ("POST", "PUT"):
        schema: dict[str, str] = {}
        for f in fields:
            if f.name in ("id", "created_at", "updated_at", "created_by", "deleted_at", "version", "owner_role"):
                continue  # Server-managed
            schema[f.name] = f.type
        if method == "PUT":
            schema["version"] = "integer"  # Required for optimistic lock
        return schema
    if method == "PATCH":
        # Partial update — all fields optional
        schema = {}
        for f in fields:
            if f.name in ("id", "created_at", "updated_at", "created_by", "deleted_at", "owner_role"):
                continue
            schema[f.name] = f"{f.type} (optional)"
        schema["version"] = "integer"  # Required for optimistic lock
        return schema
    if method == "DELETE":
        return {}  # ID in path, no body; soft-delete sets deleted_at
    return {}


def _response_schema(method: str, resource: str) -> dict[str, str]:
    """Build response schema for an endpoint."""
    model = _model_name(resource)
    if method == "GET" and "{id}" not in resource:
        return {
            "data": f"{model}[]",
            "meta": "PaginationMeta {page, limit, total, cursor_next, has_more}",
            "status": "string",
        }
    if method == "DELETE":
        return {"status": "string", "message": "string"}
    return {"data": model, "status": "string"}


def build_dev_plan(
    *,
    stories: list[dict[str, Any]] | None,
    derived_nfrs: list[dict[str, Any]] | None,
    uiux_pack: dict[str, Any] | None,
    context_pack: dict[str, Any] | None,
    domain_pack: dict[str, Any] | None,
) -> dict[str, Any]:
    stories = list(stories or [])
    derived_nfrs = list(derived_nfrs or [])
    domain_str = (context_pack or {}).get("domain", "unknown")
    canon_domain = resolve_domain(domain_str)
    _canonical_roles: set[str] = set((context_pack or {}).get("key_personas") or [])

    # ── Resource extraction from story title prefixes ─────────────────────────
    resources: set[str] = set()
    resource_stories: dict[str, list[dict[str, Any]]] = {}
    resource_personas: dict[str, list[str]] = {}
    resource_evidence_ids: dict[str, list[str]] = {}
    resource_grounding_status: dict[str, str] = {}
    all_story_ids: list[str] = []

    for s in stories:
        sid = str(s.get("id") or "")
        if sid:
            all_story_ids.append(sid)
        title = str(s.get("title") or "")
        prefix = title.split(":", 1)[0] if ":" in title else title.split(" ", 1)[0]
        r = _slug(prefix)
        resources.add(r)
        resource_stories.setdefault(r, []).append(s)
        _sid_evidence = list(s.get("evidence_ids") or (s.get("links") or {}).get("rag_hit_ids") or [])
        if _sid_evidence:
            existing = resource_evidence_ids.get(r, [])
            resource_evidence_ids[r] = _unique_strs([*existing, *_sid_evidence])
        _sid_ground = str(s.get("grounding_status") or "").strip().lower()
        if _sid_ground == "unsupported":
            resource_grounding_status[r] = "unsupported"
        elif _sid_ground == "supported" and resource_grounding_status.get(r) != "unsupported":
            resource_grounding_status[r] = "supported"
        persona = str(s.get("persona") or "").strip()
        if persona:
            resource_personas.setdefault(r, []).append(persona)

    if not resources:
        resources = {"core"}

    # Ensure mandatory infrastructure resources always exist
    _MANDATORY_RESOURCES = {"user", "audit-logs", "notification", "system-setting"}
    resources |= _MANDATORY_RESOURCES

    # ── Domain-specific keyword-based resource additions ──────────────────
    # If any story mentions "refill" in hospital domain, ensure a dedicated
    # RefillRequest model is created rather than piggy-backing on Prescription.
    if canon_domain == "hospital":
        _all_story_text = " ".join(
            f"{s.get('title', '')} {s.get('story', '')} {s.get('objective', '')}"
            for s in stories
        ).lower()
        if "refill" in _all_story_text:
            resources.add("refill-request")

    resources_sorted = sorted(resources)

    # ── Data models with fields + relations ───────────────────────────────────
    relations_map = _infer_relations(resources_sorted, domain_str)

    data_models: list[DataModelEntity] = []
    model_fields_map: dict[str, list[DataModelField]] = {}
    for r in resources_sorted:
        name = _model_name(r)
        fields = _fields_for_resource(r, domain_str)
        model_fields_map[r] = fields
        data_models.append(DataModelEntity(
            name=name,
            key_fields=["id", "created_at", "updated_at"],
            fields=fields,
            relations=relations_map.get(r, []),
        ))

    # ── API endpoints with authz + schemas ────────────────────────────────────
    endpoints: list[ApiEndpoint] = []
    # Resources that require idempotency_key on POST (financial, booking, integration)
    _IDEMPOTENT_KEYWORDS = {"payment", "billing", "transaction", "integration",
                            "appointment", "invoice", "lab", "booking"}
    # Resources with sensitive/PHI data that require access_reason on GET
    _SENSITIVE_KEYWORDS = {"patient", "medical", "clinical", "prescription", "lab",
                           "billing", "appointment", "invoice", "report"}

    for r in resources_sorted:
        model = _model_name(r)
        fields = model_fields_map.get(r, [])

        ep_specs: list[tuple[str, str, str]] = [
            ("GET", f"/{r}", f"List all {r} records with cursor-based pagination, sort, and filter"),
            ("POST", f"/{r}", f"Create a new {r} record"),
            ("GET", f"/{r}/{{id}}", f"Get a single {r} record by ID"),
            ("PUT", f"/{r}/{{id}}", f"Full update of an existing {r} record (optimistic lock via version)"),
            ("PATCH", f"/{r}/{{id}}", f"Partial update of specific fields on a {r} record"),
            ("DELETE", f"/{r}/{{id}}", f"Soft-delete a {r} record (sets deleted_at, never physical)"),
        ]

        for method, path, purpose in ep_specs:
            authz = _endpoint_authz(r, method, resource_personas, domain_str)
            # Inject domain-specific extra roles (e.g. Pharmacist on prescription GET)
            extra_roles = get_extra_authz(domain_str, r, method)
            for er in extra_roles:
                if _canonical_roles:
                    resolved_er, _mapped_er, _reason_er = resolve_persona_to_canonical(
                        raw_role=er,
                        allowed_roles=sorted(_canonical_roles),
                        domain_id=canon_domain,
                    )
                    if resolved_er in _canonical_roles and resolved_er not in authz:
                        authz.append(resolved_er)
                    continue
                if er not in authz:
                    authz.append(er)
            req_schema = _request_schema(method, r, fields)
            resp_schema = _response_schema(method, r)
            # Add idempotency_key for POST on payment/integration resources
            if method == "POST" and any(kw in r for kw in _IDEMPOTENT_KEYWORDS):
                req_schema["idempotency_key"] = "string (UUID, prevents duplicate submissions)"
            # Add access_reason for GET on sensitive resources in healthcare domain
            if method == "GET" and canon_domain == "hospital" and any(kw in r for kw in _SENSITIVE_KEYWORDS):
                req_schema["access_reason"] = "string (optional, logged for audit trail on PHI access)"
            endpoints.append(ApiEndpoint(
                resource=r,
                method=method,
                path=path,
                purpose=purpose,
                authz=authz,
                request_schema=req_schema,
                response_schema=resp_schema,
                # Phase 3 — stable ID + story back-links (screen/contract links added in second pass below)
                endpoint_id=stable_endpoint_id(method, path),
                derived_from_story_ids=sorted({
                    str(s.get("id", "")) for s in resource_stories.get(r, []) if s.get("id")
                }),
                evidence_ids=list(resource_evidence_ids.get(r, [])),
                grounding_status=resource_grounding_status.get(
                    r,
                    _grounding_from_evidence(list(resource_evidence_ids.get(r, []))),
                ),
            ))

    # ── Audit log verification endpoint ──────────────────────────────────────
    _audit_verify_authz: list[str] = ["Admin", "Compliance Officer"]
    if _canonical_roles:
        _audit_verify_authz = []
        _audit_seen: set[str] = set()
        for candidate in ["Hospital Admin", "Admin", "Auditor", "Compliance Officer"]:
            resolved_candidate, _mapped_candidate, _reason_candidate = resolve_persona_to_canonical(
                raw_role=candidate,
                allowed_roles=sorted(_canonical_roles),
                domain_id=canon_domain,
            )
            key = resolved_candidate.lower()
            if resolved_candidate in _canonical_roles and key not in _audit_seen:
                _audit_seen.add(key)
                _audit_verify_authz.append(resolved_candidate)

    endpoints.append(ApiEndpoint(
        resource="audit-logs",
        method="GET",
        path="/audit-logs/verify",
        purpose="Verify audit log integrity: validates hash chain, returns first broken index if tampered",
        authz=_audit_verify_authz,
        request_schema={
            "from": "datetime (ISO 8601, start of verification window)",
            "to": "datetime (ISO 8601, end of verification window)",
        },
        response_schema={
            "status": "string (ok | tampered)",
            "entries_verified": "integer",
            "first_broken_index": "integer | null",
            "first_broken_id": "string | null",
            "verified_at": "datetime",
        },
        endpoint_id=stable_endpoint_id("GET", "/audit-logs/verify"),
        evidence_ids=[],
        grounding_status="unverified",
    ))

    # ── Architecture notes ────────────────────────────────────────────────────
    notes: list[str] = []
    if context_pack and context_pack.get("domain"):
        notes.append(f"Domain: {context_pack.get('domain')} — domain-driven design with bounded contexts per service.")
    if domain_pack and domain_pack.get("ontology_ref"):
        notes.append(f"Ontology: {domain_pack.get('ontology_ref')}")
    if uiux_pack:
        screens_count = len((uiux_pack or {}).get("screens") or [])
        notes.append(f"UI/UX pack: {screens_count} screens; align API contracts with screen data requirements.")
    notes.append(f"Data models: {len(data_models)} entities with column-level specs, FK relationships, soft-delete, and version columns.")
    notes.append(f"API surface: {len(endpoints)} endpoints with per-endpoint RBAC, request/response schemas, optimistic locking.")
    svc_boundary = get_service_boundaries(domain_str, resources_sorted)
    notes.append(f"Service boundaries: {svc_boundary}")
    notes.append("Architecture: modular monolith (FastAPI) with logical bounded contexts as internal modules. "
                 "NOT microservices — single deployable, single database; ready for future extraction if needed.")
    notes.append("Database-per-service policy: single PostgreSQL instance with schema-level isolation per bounded context; "
                 "shared audit_logs schema accessible cross-context via read-only views.")
    notes.append("API versioning: URL-based (v1/v2); breaking changes require version bump; deprecation header for sunset.")
    notes.append("Audit event taxonomy: standardized action names — {resource}.created, {resource}.updated, {resource}.deleted, "
                 "{resource}.viewed, {resource}.exported, auth.login, auth.logout, auth.token_refresh, auth.failed_login, "
                 "rbac.permission_denied, audit.integrity_check, system.config_changed. All events include actor_id, "
                 "resource_type, resource_id, timestamp, ip_address, correlation_id.")
    notes.append("Audit log block signing: chain segmented daily; each segment’s final hash signed "
                 "using RSA-2048 private key stored in HashiCorp Vault. Public key published for "
                 "third-party verification. Hash algorithm: SHA-256. Segment boundaries at UTC midnight. "
                 "Key rotation: signing key rotated every 90 days; old segments remain verifiable with archived public keys.")

    # ── Build ui_contracts from UIUX screens ─────────────────────────────────
    ui_contracts: list[UIContract] = []
    _uiux_screens = list((uiux_pack or {}).get("screens") or [])
    _resource_endpoints: dict[str, list[dict[str, str]]] = {}
    for ep in endpoints:
        _resource_endpoints.setdefault(ep.resource, []).append(
            {"method": ep.method, "path": ep.path, "purpose": ep.purpose}
        )
    for sc in _uiux_screens:
        sc_name = str(sc.get("name") or "") if isinstance(sc, dict) else str(getattr(sc, "name", ""))
        sc_journey = str(sc.get("journey") or "") if isinstance(sc, dict) else str(getattr(sc, "journey", ""))
        sc_story_ids = (sc.get("derived_from_story_ids") or []) if isinstance(sc, dict) else (getattr(sc, "derived_from_story_ids", []) or [])
        sc_perms = (sc.get("permissions_required") or []) if isinstance(sc, dict) else (getattr(sc, "permissions_required", []) or [])
        sc_evidence_ids = (sc.get("evidence_ids") or []) if isinstance(sc, dict) else (getattr(sc, "evidence_ids", []) or [])
        sc_grounding_status = str((sc.get("grounding_status") if isinstance(sc, dict) else getattr(sc, "grounding_status", "")) or "")
        if not sc_name:
            continue
        _resource_key = _slug(sc_journey.split("_")[0]) if sc_journey else _slug(sc_name.split(":")[0] if ":" in sc_name else sc_name.split()[0])
        matched_calls = _resource_endpoints.get(_resource_key, [])
        if not matched_calls:
            matched_calls = _resource_endpoints.get(_slug(sc_journey), [])
        if not matched_calls:
            # Partial match: resource contains the stem of the first journey word (handles plural, hyphenation)
            _stem = _resource_key.rstrip("s")
            for _res_key, _calls in _resource_endpoints.items():
                if _res_key.startswith(_stem) or _stem in _res_key:
                    matched_calls = _calls
                    break
        if not matched_calls:
            # Try each word in the journey (e.g. "doctor_consultation_and_record_update" → "record" matches "clinical-records")
            for _part in sc_journey.split("_"):
                _part_stem = _slug(_part).rstrip("s")
                if len(_part_stem) < 3:
                    continue  # skip single/double-char tokens like "or", "of"
                for _res_key, _calls in _resource_endpoints.items():
                    if _res_key.startswith(_part_stem) or _part_stem in _res_key:
                        matched_calls = _calls
                        break
                if matched_calls:
                    break
        if not matched_calls:
            # Final fallback: parse screen name tokens (CamelCase split) for resource keywords
            # e.g. "FilterLabResultsScreen" → "Lab" → matches "lab-tests"
            _sc_tokens = re.sub(r"([A-Z][a-z]+)", r" \1", sc_name).split()
            for _tok in _sc_tokens:
                _tok_stem = _slug(_tok).rstrip("s")
                if len(_tok_stem) < 3:
                    continue
                for _res_key, _calls in _resource_endpoints.items():
                    if _res_key.startswith(_tok_stem) or _tok_stem in _res_key:
                        matched_calls = _calls
                        break
                if matched_calls:
                    break
        audit_events = [
            f"{sc_name}: page_view logged with user_id, role, IP, UTC timestamp",
            f"{sc_name}: create/update mutations emit audit event (actor_id, object_id, action, diff, timestamp)",
            f"{sc_name}: permission denied events emit 403 audit event with attempted action",
        ]
        # Phase 3 — get screen_id from UIUX screen and compute contract_id
        _sc_screen_id = (sc.get("screen_id") or "") if isinstance(sc, dict) else (getattr(sc, "screen_id", "") or "")
        _ctr_id = stable_contract_id(_sc_screen_id, sorted(str(s) for s in sc_story_ids))
        ui_contracts.append(UIContract(
            screen_name=sc_name,
            contract_id=_ctr_id,
            screen_id=_sc_screen_id,
            derived_from_story_ids=list(sc_story_ids),
            api_calls=matched_calls[:6],
            permissions_required=list(sc_perms),
            audit_events_emitted=audit_events,
            evidence_ids=_unique_strs(list(sc_evidence_ids)),
            grounding_status=_grounding_from_evidence(list(sc_evidence_ids), sc_grounding_status),
        ))

    # ── Phase 3: Endpoint back-links second pass (screen + contract IDs) ──────
    _ep_id_by_norm_path: dict[tuple[str, str], str] = {
        (ep.method.upper(), normalize_resource_name(ep.path)): ep.endpoint_id
        for ep in endpoints
        if ep.endpoint_id
    }
    _ep_screen_links: dict[str, list[str]] = {}
    _ep_contract_links: dict[str, list[str]] = {}
    for _ctr in ui_contracts:
        for _call in (_ctr.api_calls or []):
            _key = (_call.get("method", "").upper(), normalize_resource_name(_call.get("path", "")))
            _eid = _ep_id_by_norm_path.get(_key)
            if _eid:
                if _ctr.screen_id:
                    _ep_screen_links.setdefault(_eid, [])
                    if _ctr.screen_id not in _ep_screen_links[_eid]:
                        _ep_screen_links[_eid].append(_ctr.screen_id)
                if _ctr.contract_id:
                    _ep_contract_links.setdefault(_eid, [])
                    if _ctr.contract_id not in _ep_contract_links[_eid]:
                        _ep_contract_links[_eid].append(_ctr.contract_id)
    # Rebuild endpoints that now have back-links
    endpoints = [
        ApiEndpoint(**{
            **ep.model_dump(),
            "derived_from_screen_ids": sorted(_ep_screen_links.get(ep.endpoint_id, [])),
            "derived_from_contract_ids": sorted(_ep_contract_links.get(ep.endpoint_id, [])),
        })
        if (_ep_screen_links.get(ep.endpoint_id) or _ep_contract_links.get(ep.endpoint_id))
        else ep
        for ep in endpoints
    ]

    # Phase 6: validate endpoint authz roles against canonical context_pack.key_personas
    if _canonical_roles:
        endpoints = [
            ApiEndpoint(**{
                **ep.model_dump(),
                "authz": _validate_endpoint_roles(ep.endpoint_id, list(ep.authz or []), _canonical_roles),
            })
            for ep in endpoints
        ]

    # ── Deterministic ordered tasks with dependencies + story traceability ────
    # Pre-gather IDs for task linking
    _all_screen_ids = sorted({
        (sc.get("screen_id") or "") if isinstance(sc, dict) else (getattr(sc, "screen_id", "") or "")
        for sc in _uiux_screens
    } - {""})
    _all_endpoint_ids = sorted({ep.endpoint_id for ep in endpoints if ep.endpoint_id})
    _all_contract_ids = sorted({ctr.contract_id for ctr in ui_contracts if ctr.contract_id})
    _all_evidence_ids = sorted({eid for ep in endpoints for eid in (ep.evidence_ids or []) if eid})

    tasks: list[DevTask] = []
    task_id_by_cat: dict[str, str] = {}
    task_specs: list[tuple[str, str, list[str], str]] = [
        # (category, title, depends_on_cats, story_scope)
        # story_scope: "all" = links all story IDs, "infra_all" = infra task but applies globally (links all),
        #              "none" = standalone infra task (no story link)
        ("DB", "Define data models, migrations, seed data (soft-delete, version columns, encrypted field markers)", [], "infra_all"),
        ("RBAC", "Implement RBAC middleware, permission matrix, row-level access policies", ["DB"], "all"),
        ("Encryption", "Implement field-level encryption for sensitive columns, key management (envelope encryption via KMS)", ["DB"], "infra_all"),
        ("Secrets", "Implement secrets management: vault integration (HashiCorp Vault / cloud KMS), env-based config injection, automatic key rotation, zero plaintext secrets in code or config", ["DB"], "infra_all"),
        ("AuditInfra", "Implement immutable audit log: append-only table, hash chaining (prev_hash), tamper detection", ["DB"], "infra_all"),
        ("API", "Implement REST endpoints with RBAC, optimistic locking, soft-delete", ["DB", "RBAC", "Encryption", "Secrets", "AuditInfra"], "all"),
        ("Pagination", "Implement pagination framework: cursor-based pagination for all list endpoints, configurable page_size (max 100), consistent meta envelope (page, limit, total, next_cursor)", ["API"], "infra_all"),
        ("ErrorMiddleware", "Implement centralized error middleware: global exception handler, standard error envelope (code, message, details[], correlation_id), sanitized 5xx responses, structured error logging", ["API"], "infra_all"),
        ("APIGateway", "Implement API gateway: CORS, request validation, versioning (v1/v2 routing)", ["API"], "infra_all"),
        ("RateLimiting", "Implement rate limiting: per-user and per-role throttling (token bucket), endpoint-specific limits, 429 Retry-After headers, distributed counter via Redis", ["APIGateway", "Cache"], "infra_all"),
        ("Cache", "Implement caching layer: Redis for list aggregates, HTTP ETag for GET-by-ID, cache invalidation on write", ["API"], "infra_all"),
        ("Compliance", "Implement compliance automation: data retention job scheduler (auto-archive after retention period), secure archival storage (encrypted cold storage), audit log export with digital signing (SHA-256 + RSA signature)", ["AuditInfra", "Encryption"], "infra_all"),
        ("UI", "Implement screens, components, state management, and client-side RBAC guards", ["API"], "all"),
        ("Tests", "Unit, integration, E2E test suites with security, concurrency, and compliance tests", ["API", "UI", "Compliance", "RateLimiting", "ErrorMiddleware"], "infra_all"),
        ("Docs", "API docs (OpenAPI 3.1), architecture decision records, runbook, threat model", ["Tests"], "infra_all"),
    ]

    # Pre-compute IDs
    for category, _title, _deps, _scope in task_specs:
        task_id_by_cat[category] = _stable_task_id({"category": category, "resources": resources_sorted})

    for category, title, dep_cats, story_scope in task_specs:
        tid = task_id_by_cat[category]
        depends_on = [task_id_by_cat[d] for d in dep_cats if d in task_id_by_cat]
        # "all" = feature task traced to user stories.
        # "infra_all" = NFR-driven cross-cutting infrastructure — intentionally empty story_ids.
        story_ids = sorted(set(all_story_ids)) if story_scope == "all" else []
        # Phase 3 — link tasks to screens/endpoints/contracts for UI and API categories
        _linked_screen_ids: list[str] = []
        _linked_endpoint_ids: list[str] = []
        _linked_contract_ids: list[str] = []
        if category == "UI":
            _linked_screen_ids = _all_screen_ids
            _linked_contract_ids = _all_contract_ids
        elif category == "API":
            _linked_endpoint_ids = _all_endpoint_ids
            _linked_screen_ids = _all_screen_ids
        _task_evidence_ids: list[str] = []
        if category in {"UI", "API"}:
            _task_evidence_ids = list(_all_evidence_ids)
        tasks.append(DevTask(
            id=tid,
            title=title,
            category=category,
            depends_on=depends_on,
            story_ids=story_ids,
            linked_screen_ids=_linked_screen_ids,
            linked_endpoint_ids=_linked_endpoint_ids,
            linked_contract_ids=_linked_contract_ids,
            evidence_ids=_task_evidence_ids,
            grounding_status=_grounding_from_evidence(_task_evidence_ids),
        ))

    # ── NFR controls (structured) ────────────────────────────────────────────
    pii_label = get_pii_label(domain_str)
    # Collect encrypted field names from built models for NFR text
    _encrypted_fields: list[str] = []
    for m in data_models:
        for f in m.fields:
            if any("ENCRYPTED" in c for c in (f.constraints or [])):
                _encrypted_fields.append(f"{m.name}.{f.name}")
    _enc_summary = ", ".join(_encrypted_fields[:6]) if _encrypted_fields else "(none detected)"

    nfr_plan = [
        f"Security: RBAC + JWT authentication for all endpoints; field-level encryption for {pii_label}; secrets vault with auto-rotation.",
        "Performance: cursor-based pagination, Redis caching, rate limiting (token bucket), P95 < 500ms, 200 concurrent users.",
        "Observability: structured logging, distributed tracing (correlation_id), error alerting, centralized error middleware.",
        "Audit: immutable append-only audit log with hash chaining; tamper detection on read.",
        f"Data protection: AES-256 at rest, TLS 1.3 in transit, envelope encryption via KMS for {pii_label} fields.",
        "Concurrency: optimistic locking (version column) on all mutable resources; 409 on conflict.",
        "API gateway: CORS, request validation, versioned routing (v1/v2).",
        "Compliance: data retention scheduler, secure archival storage, digitally-signed log exports.",
    ]
    for nfr in derived_nfrs[:12]:
        _cat = str(nfr.get("category") or "quality").strip()
        _title = str(nfr.get("title") or "Derived NFR").strip()
        _stmt = str(nfr.get("statement") or "").strip()
        if _stmt:
            nfr_plan.append(f"Derived NFR [{_cat}]: {_title} — {_stmt}")
        else:
            nfr_plan.append(f"Derived NFR [{_cat}]: {_title}")

    nfr_controls: list[NfrControl] = [
        NfrControl(
            category="security",
            requirement="All endpoints enforce role-based access control with defence-in-depth",
            controls=[
                "JWT bearer token validation on every request; token refresh via rotating refresh tokens (httpOnly, 7d expiry)",
                "RBAC middleware checks user.roles against endpoint.authz; row-level policies filter by owner_role",
                "Input sanitization: parameterized queries, XSS filtering on text fields, OWASP Top-10 mitigations",
                "Rate limiting: 100 req/min per authenticated user, 20 req/min anonymous; 429 with Retry-After header",
                "CORS restricted to allowed origins only; Strict-Transport-Security header enforced",
                "Token refresh strategy: short-lived access token (15 min) + rotating refresh token; revocation list in Redis",
            ],
        ),
        NfrControl(
            category="performance",
            requirement="API latency P95 < 500ms for list endpoints under 200 concurrent users",
            controls=[
                "Database: connection pooling (pgBouncer), indexes on FK + status + deleted_at; EXPLAIN plans for all list queries",
                "Pagination: cursor-based for large collections, max page_size=100; no OFFSET for performance",
                "Caching: HTTP ETag for GET by ID; Redis TTL cache for list aggregates; cache invalidation on write",
                "Async: background tasks (Celery/ARQ) for report generation, email notifications, bulk operations",
                "Concurrency: 200 concurrent users target; load test with k6 before each release",
                "Bulk operations: batch create/update endpoints for admin imports (max 100 items per batch)",
            ],
        ),
        NfrControl(
            category="audit",
            requirement="Immutable, tamper-proof audit trail for all state-changing operations",
            controls=[
                "Audit log table: actor_id, action, resource_type, resource_id, diff_json, timestamp, prev_hash",
                "Append-only: no UPDATE/DELETE on audit_logs table; enforced via DB trigger + RLS policy",
                "Hash chaining: each row stores SHA-256(prev_row || current_data) for tamper detection",
                "Retention: 7 years minimum, archived to cold storage after 1 year; retention policy automated",
                "Read access: Compliance Officer and Admin roles only; tamper verification endpoint",
                "Integrity check: background job validates hash chain nightly; alerts on mismatch",
            ],
        ),
        NfrControl(
            category="error_handling",
            requirement="Consistent error responses across all endpoints",
            controls=[
                "Standard error envelope: {status, error: {code, message, details[]}}",
                "HTTP status code mapping: 400 validation, 401 unauthenticated, 403 forbidden, 404 not found, 409 conflict, 500 internal",
                "Validation errors include field-level detail: [{field, message, constraint}]",
                "5xx errors logged with correlation_id; client receives generic message only",
            ],
        ),
        NfrControl(
            category="data_protection",
            requirement=f"Data encrypted at rest and in transit with field-level {pii_label} encryption",
            controls=[
                "TLS 1.3 enforced for all API traffic; HSTS header with max-age=31536000",
                "Database encryption at rest via provider (Supabase/AWS RDS); AES-256",
                f"Encrypted fields: {_enc_summary} — application-layer envelope encryption",
                "Key management: data encryption keys (DEK) wrapped by key encryption key (KEK) in KMS; automatic rotation every 90 days",
                "Backup: daily automated backups, encrypted at rest; tested restore monthly; RPO < 24h, RTO < 4h",
                f"Field-level encryption mapping: ENCRYPTED_{pii_label} constraint tag on schema fields identifies encrypted columns",
            ],
        ),
        NfrControl(
            category="concurrency",
            requirement="Prevent data loss from concurrent edits via optimistic locking",
            controls=[
                "Every mutable resource has a 'version' column (integer, starts at 1)",
                "PUT/PATCH require 'version' in request body; DB WHERE clause includes version match",
                "On version mismatch: return 409 Conflict with current version in response body",
                "Time-slot resources: slot-level locking to prevent double-booking (SELECT FOR UPDATE on slot)",
                "Bulk operations: transactional with savepoint; partial success returns 207 Multi-Status",
            ],
        ),
        NfrControl(
            category="secrets_management",
            requirement="Zero plaintext secrets; all credentials managed via vault with automatic rotation",
            controls=[
                "All secrets (DB creds, API keys, JWT signing keys) stored in vault (HashiCorp Vault / cloud KMS)",
                "Application reads secrets via env injection at deploy-time; never committed to code or config files",
                "Automatic key rotation: encryption keys every 90 days, JWT signing keys every 30 days, DB passwords every 60 days",
                "Secret access audit: every secret read logged with accessor identity and timestamp",
                "Emergency revocation: break-glass procedure to rotate all secrets within 15 minutes",
            ],
        ),
        NfrControl(
            category="compliance",
            requirement="Regulatory compliance with automated data lifecycle and tamper-proof exports",
            controls=[
                "Data retention scheduler: background job auto-archives records past configurable retention period per entity type",
                "Secure archival: archived records encrypted (AES-256) and stored in cold storage (S3 Glacier / equivalent); immutable once written",
                "Log export signing: audit log exports digitally signed (SHA-256 digest + RSA-2048 signature) for regulatory submission",
                "Right to erasure: soft-delete + anonymization pipeline for PII fields on request (GDPR Article 17 / HIPAA equivalent)",
                "Compliance dashboard: retention policy status, overdue archives, signing certificate expiry, upcoming rotation dates",
            ],
        ),
    ]

    # ── Error envelope template ──────────────────────────────────────────────
    error_envelope: dict[str, Any] = {
        "success_response": {
            "status": "ok",
            "data": "<T | T[]>",
            "meta": {"page": "int", "limit": "int", "total": "int"},
        },
        "error_response": {
            "status": "error",
            "error": {
                "code": "<HTTP_STATUS | APP_ERROR_CODE>",
                "message": "<human-readable message>",
                "details": [{"field": "string", "message": "string", "constraint": "string"}],
                "correlation_id": "<uuid>",
            },
        },
    }

    # ── Deployment notes ─────────────────────────────────────────────────────
    deployment_notes: list[str] = [
        f"Architecture: modular monolith (FastAPI) for {domain_str} domain with bounded-context modules; Kubernetes-ready containerization.",
        "Database: PostgreSQL via Supabase with pgBouncer connection pooling; schema-per-context isolation.",
        "Storage: Supabase Storage for file uploads (signed URLs, 1hr expiry); CDN for static assets.",
        "Auth: JWT tokens (15 min access + rotating refresh) issued by Supabase Auth; RBAC middleware in API layer.",
        "CI/CD: Docker image → container registry → health-check deploy with rollback; automated migration on deploy.",
        "Monitoring: structured JSON logs → log aggregator; Prometheus metrics endpoint; Grafana dashboards for P95/error rate.",
        "Message queue: RabbitMQ for async tasks (notifications, report generation, audit event streaming).",
        "Caching: Redis for session store, list aggregate caches, rate-limit counters, token revocation list.",
        f"Capacity: designed for 200 concurrent users; horizontal scale via Kubernetes HPA on CPU/memory.",
        "Disaster recovery: daily backups (encrypted), cross-region replica; RPO < 24h, RTO < 4h; failover runbook documented.",
    ]

    plan = DevPlan(
        architecture_notes=notes,
        api_endpoints=endpoints,
        data_models=data_models,
        tasks=tasks,
        non_functional_plan=nfr_plan,
        nfr_controls=nfr_controls,
        ui_contracts=ui_contracts,
        error_envelope=error_envelope,
        deployment_notes=deployment_notes,
    )

    return plan.model_dump()


async def run_leaddev_agent(
    *,
    db: Any,
    session_id: str,
    run_id: str,
    node_id: str,
    stories: list[dict[str, Any]] | None,
    derived_nfrs: list[dict[str, Any]] | None,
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
        derived_nfrs=derived_nfrs,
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
