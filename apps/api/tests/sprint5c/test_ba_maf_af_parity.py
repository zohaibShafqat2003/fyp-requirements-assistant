from __future__ import annotations

import asyncio
import os
from unittest.mock import AsyncMock, patch

from af.agents.base import AgentRunResult
from af.agents.business_analyst import StoriesBundle, StorySchema
from af.agents.business_analyst import run_business_analyst_agent_af
from maf.agents.business_analyst import generate_stories, looks_like_nfr_story
from maf.agents.system_analyst import build_context_pack

from tests.sprint4._system_analyst_fixtures import hospital_inputs


def _assert_no_nfr_leakage(stories: list[dict]) -> None:
    blocked = {"availability", "performance", "backup", "recovery"}
    for story in stories:
        assert str(story.get("journey") or "").strip().lower() not in blocked
        assert not looks_like_nfr_story(
            str(story.get("title") or ""),
            str(story.get("journey") or ""),
            list(story.get("tags") or []),
            str(story.get("story") or ""),
        )


def test_sprint5c_maf_af_parity_on_ba_cleanup_rules():
    payload = hospital_inputs()
    pack = build_context_pack(**payload)
    expected_journeys = set(pack.get("core_journeys") or [])
    expected_personas = set(pack.get("key_personas") or [])

    maf_stories = generate_stories(
        context_pack=pack,
        agent_kit=payload["agent_kit"],
        rag_hit_ids=pack.get("rag_hit_ids") or [],
        rag_hits=payload.get("rag_hits") or [],
    )

    prev_mock = os.environ.get("AF_MOCK_MODE")
    os.environ["AF_MOCK_MODE"] = "0"

    schema_stories = [
        StorySchema(
            id=str(s.get("id") or ""),
            title=str(s.get("title") or ""),
            story=str(s.get("story") or ""),
            journey=str(s.get("journey") or ""),
            persona=str(s.get("persona") or ""),
            objective=str(s.get("objective") or ""),
            flow=list(s.get("flow") or []),
            ac=list(s.get("ac") or []),
            tags=list(s.get("tags") or []),
            entities=list(s.get("entities") or []),
            trace_hints=dict(s.get("trace_hints") or {}),
        )
        for s in maf_stories
    ]

    async def _fake_run_with_schema(**kwargs):
        return AgentRunResult(
            value=StoriesBundle(stories=schema_stories),
            usage={},
            raw_text=None,
            parse_errors=[],
        )

    async def _run_af() -> tuple[list[dict], list[dict]]:
        with patch("af.agents.business_analyst.run_with_schema", _fake_run_with_schema), patch(
            "af.agents.business_analyst.emit_trace", new=AsyncMock()
        ):
            result = await run_business_analyst_agent_af(
                db=object(),
                session_id="s-sprint5c",
                run_id="r-sprint5c",
                node_id="Business_Analyze",
                brief=payload["brief"],
                context_pack=pack,
                domain_pack=payload["domain_pack"],
                agent_kit=payload["agent_kit"],
                rag_hits=payload["rag_hits"],
                rag_manifest_hash=payload["rag_manifest_hash"],
                rich_roles=None,
                rich_capabilities=None,
                max_stories=None,
                primary_objective=None,
            )
            af_output = result.output or {}
            af_stories = list((af_output.get("stories") if isinstance(af_output, dict) else af_output) or [])
            af_derived_nfrs = list((af_output.get("derived_nfrs") if isinstance(af_output, dict) else []) or [])
            return af_stories, af_derived_nfrs

    try:
        af_stories, af_derived_nfrs = asyncio.run(_run_af())
    finally:
        if prev_mock is None:
            os.environ.pop("AF_MOCK_MODE", None)
        else:
            os.environ["AF_MOCK_MODE"] = prev_mock

    assert maf_stories
    assert af_stories
    assert len(af_stories) <= len(maf_stories)
    assert isinstance(af_derived_nfrs, list)

    maf_journeys = {str(s.get("journey") or "") for s in maf_stories}
    af_journeys = {str(s.get("journey") or "") for s in af_stories}
    assert maf_journeys.issubset(expected_journeys)
    assert af_journeys.issubset(expected_journeys)
    assert af_journeys.issubset(maf_journeys)

    maf_personas = {str(s.get("persona") or "") for s in maf_stories}
    af_personas = {str(s.get("persona") or "") for s in af_stories}
    assert maf_personas.issubset(expected_personas)
    assert af_personas.issubset(expected_personas)

    _assert_no_nfr_leakage(maf_stories)
    _assert_no_nfr_leakage(af_stories)
