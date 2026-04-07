from __future__ import annotations

import os
import logging
from typing import Any

from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session as DBSession

from db.session import get_db
from integrations.jira.jira_contracts import JiraPullRequestOptions, JiraSyncError
from integrations.jira.jira_sync_service import JiraSyncService
from storage.supabase import SupabaseStorage

router = APIRouter()
logger = logging.getLogger(__name__)
storage = SupabaseStorage()
SIGNED_URL_EXPIRES_SECONDS = int(os.getenv("SIGNED_URL_EXPIRES_SECONDS", "3600"))


def _status_for_error(code: str) -> int:
    code_map = {
        "RUN_NOT_FOUND": 404,
        "RUN_NOT_EXPORT_ELIGIBLE": 409,
        "MISSING_REQUIRED_ARTIFACTS": 409,
        "VALIDATION_POLICY_BLOCKED": 409,
        "NO_STORIES_FOUND": 404,
        "JIRA_CONFIG_ERROR": 500,
        "JIRA_INTEGRATION_DISABLED": 503,
        "JIRA_PULL_ALREADY_COMPLETED": 409,
        "JIRA_MAPPING_NOT_FOUND": 404,
        "JIRA_FORBIDDEN": 403,
        "JIRA_PROJECT_NOT_ALLOWED": 403,
        "JIRA_NETWORK_ERROR": 502,
        "JIRA_CREATE_FAILED": 502,
        "JIRA_UPDATE_FIELDS_FAILED": 502,
        "JIRA_EPIC_CREATE_FAILED": 502,
        "JIRA_SPRINT_CREATE_FAILED": 502,
        "JIRA_STORY_EPIC_ASSIGN_FAILED": 502,
        "JIRA_STORY_SPRINT_ASSIGN_FAILED": 502,
        "JIRA_BOARD_NOT_FOUND": 404,
        "JIRA_BOARD_LOOKUP_FAILED": 502,
        "JIRA_BOARD_TYPE_UNKNOWN": 400,
        "JIRA_BOARD_TYPE_MISMATCH": 409,
        "JIRA_BOARD_ID_REQUIRED": 400,
        "JIRA_EPIC_LINK_FIELD_NOT_CONFIGURED": 400,
        "JIRA_EPIC_PILOT_PROJECT_NOT_ALLOWED": 403,
        "JIRA_SPRINT_PILOT_BOARD_NOT_ALLOWED": 403,
    }
    return code_map.get(code, 400)


def _redact_details(value: Any) -> Any:
    sensitive_keys = {"token", "api_token", "secret", "password", "authorization", "api_key", "key"}

    if isinstance(value, dict):
        redacted: dict[str, Any] = {}
        for key, item in value.items():
            key_l = str(key).lower()
            if any(s in key_l for s in sensitive_keys):
                redacted[key] = "***REDACTED***"
            else:
                redacted[key] = _redact_details(item)
        return redacted
    if isinstance(value, list):
        return [_redact_details(item) for item in value]
    return value


def _require_jira_access(
    x_user_role: str | None = Header(default=None, alias="X-User-Role"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
):
    if os.getenv("JIRA_RBAC_ENABLED", "1") != "1":
        return {"role": x_user_role, "user_id": x_user_id}

    allowed_roles = {
        role.strip().lower()
        for role in os.getenv("JIRA_PULL_ALLOWED_ROLES", "admin,product-owner,pm").split(",")
        if role.strip()
    }
    allowed_users = {
        user.strip().lower()
        for user in os.getenv("JIRA_PULL_ALLOWED_USERS", "").split(",")
        if user.strip()
    }

    role_ok = bool(x_user_role and x_user_role.strip().lower() in allowed_roles)
    user_ok = bool(x_user_id and x_user_id.strip().lower() in allowed_users) if allowed_users else False

    if not role_ok and not user_ok:
        raise JiraSyncError(
            code="JIRA_FORBIDDEN",
            message="User is not allowed to trigger Jira pull actions.",
            details={
                "required_roles": sorted(allowed_roles),
            },
        )

    return {"role": x_user_role, "user_id": x_user_id}


def _error_response(exc: JiraSyncError):
    safe_details = _redact_details(exc.details)
    logger.warning(
        "[Jira Integration] %s: %s | details=%s",
        exc.code,
        exc.message,
        safe_details,
    )
    return JSONResponse(
        status_code=_status_for_error(exc.code),
        content={
            "ok": False,
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": safe_details,
            },
        },
    )


@router.post("/dry-run/{run_id}")
def jira_dry_run(
    run_id: str,
    options: JiraPullRequestOptions | None = None,
    db: DBSession = Depends(get_db),
    x_user_role: str | None = Header(default=None, alias="X-User-Role"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
):
    service = JiraSyncService()
    request_options = options or JiraPullRequestOptions()

    try:
        _require_jira_access(x_user_role=x_user_role, x_user_id=x_user_id)
        result = service.dry_run(db=db, run_id=run_id, options=request_options)
        return JSONResponse(status_code=200, content={
            "ok": True,
            "data": result.model_dump(),
        })
    except JiraSyncError as exc:
        return _error_response(exc)


@router.post("/pull/{run_id}")
def jira_pull(
    run_id: str,
    options: JiraPullRequestOptions | None = None,
    db: DBSession = Depends(get_db),
    x_user_role: str | None = Header(default=None, alias="X-User-Role"),
    x_user_id: str | None = Header(default=None, alias="X-User-Id"),
):
    service = JiraSyncService()
    request_options = options or JiraPullRequestOptions()

    try:
        _require_jira_access(x_user_role=x_user_role, x_user_id=x_user_id)
        result = service.pull(db=db, run_id=run_id, options=request_options)
        return JSONResponse(status_code=200, content={
            "ok": True,
            "data": result.model_dump(),
        })
    except JiraSyncError as exc:
        return _error_response(exc)


@router.get("/status/{run_id}")
def jira_pull_status(run_id: str, db: DBSession = Depends(get_db)):
    service = JiraSyncService()
    try:
        data = service.get_pull_status(db=db, run_id=run_id)
        for key in ["jira_pull_report", "jira_issue_mapping", "jira_planning_preview"]:
            artifact = data["artifacts"].get(key)
            if artifact and artifact.get("storage_key"):
                artifact["url"] = storage.signed_url(
                    key=artifact["storage_key"],
                    expires_in=SIGNED_URL_EXPIRES_SECONDS,
                )
        return JSONResponse(status_code=200, content={"ok": True, "data": data})
    except JiraSyncError as exc:
        return _error_response(exc)


@router.get("/mapping/{run_id}")
def jira_issue_mapping(run_id: str, db: DBSession = Depends(get_db)):
    service = JiraSyncService()
    try:
        data = service.get_issue_mapping(db=db, run_id=run_id)
        artifact = data.get("artifact")
        if artifact and artifact.get("storage_key"):
            artifact["url"] = storage.signed_url(
                key=artifact["storage_key"],
                expires_in=SIGNED_URL_EXPIRES_SECONDS,
            )
        return JSONResponse(status_code=200, content={"ok": True, "data": data})
    except JiraSyncError as exc:
        return _error_response(exc)
