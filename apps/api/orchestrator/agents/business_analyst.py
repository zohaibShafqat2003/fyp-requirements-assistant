# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import Any, Dict, List

from pydantic import ValidationError

from dda.models import AgentKit
from orchestrator.client import ModelClient, ModelClientError
from orchestrator.state import ContextPack, StorySet


class BusinessAnalystAgentError(Exception):
    """Raised when BusinessAnalystAgent fails to produce a valid StorySet."""


class BusinessAnalystAgent:
    """
    Minimal Business Analyst agent for L3 MVP.

    Responsibilities:
    - Take ContextPack + AgentKit + (optionally) a few RAG snippets again
    - Produce a list of user stories in canonical Story format (StorySet)
      as defined in RULES.md and your shared contracts.

    This agent:
    - Uses simple prompts
    - Limits number of stories (e.g. ≤ 10) for early MVP
    - Enforces JSON-only output
    """

    def __init__(self, model_client: ModelClient) -> None:
        self._client = model_client

    def _build_system_prompt(self) -> str:
        """
        System prompt for the Business Analyst.

        Emphasizes INVEST-like stories but focuses on correct JSON shape.
        """
        return (
            "You are a Business Analyst creating high-quality user stories.\n"
            "You will receive:\n"
            "- A ContextPack summarizing goals, personas, journeys, risks, assumptions\n"
            "- A set of domain roles and guardrails from AgentKit\n\n"
            "Your job is to produce a list of user stories in JSON format ONLY.\n"
            "Each story must follow this schema (do not include comments):\n"
            "{\n"
            '  "id": string,                 // semantic id like "story-001"\n'
            '  "journey": string,            // e.g. "opd" or "billing"\n'
            '  "persona": string,            // one of the key personas\n'
            '  "title": string,\n'
            '  "story": string,              // full user story sentence\n'
            '  "objective": string,          // business value / why\n'
            '  "flow": string[],             // main steps in order\n'
            '  "ac": string[],               // up to 6 acceptance criteria\n'
            '  "tags": string[],\n'
            '  "links": {},                  // keep empty for MVP\n'
            '  "linked_nfr_ids": []          // keep empty for MVP\n'
            "}\n\n"
            "Rules:\n"
            "- Output ONLY valid JSON (no markdown, no explanations).\n"
            "- Return an object: { \"stories\": [Story, ...], \"version\": 1 }.\n"
            "- Generate at most 10 stories.\n"
            "- Use short, clear English.\n"
            "- Acceptance criteria should be testable but simple (no metrics yet).\n"
        )

    def _build_user_prompt(
        self,
        context_pack: ContextPack,
        agent_kit: AgentKit,
        rag_hits: List[Dict[str, Any]],
    ) -> str:
        """
        Build user prompt merging context + roles + optional few RAG snippets for flavor.
        """
        # Personas from ContextPack and AgentKit roles
        personas_from_context = context_pack.key_personas
        roles_from_agent_kit = [agent.role for agent in agent_kit.agents]

        # Small RAG summary again (optional)
        snippets: List[str] = []
        for idx, hit in enumerate(rag_hits[:3]):
            text = hit.get("text") or hit.get("chunk") or ""
            if not text:
                continue
            if len(text) > 300:
                text = text[:300] + "..."
            snippets.append(f"{idx+1}. {text}")
        rag_block = "\n".join(snippets) if snippets else "No example story snippets provided."

        goals_str = "; ".join(context_pack.main_goals) or "N/A"
        risks_str = "; ".join(context_pack.risks) or "None listed."

        return (
            f"ContextPack:\n"
            f"- Domain: {context_pack.domain}\n"
            f"- Main goals: {goals_str}\n"
            f"- Key personas: {', '.join(personas_from_context) or 'N/A'}\n"
            f"- Core journeys: {', '.join(context_pack.core_journeys) or 'N/A'}\n"
            f"- Risks: {risks_str}\n"
            f"- Assumptions: {', '.join(context_pack.assumptions) or 'N/A'}\n\n"
            f"AgentKit roles: {', '.join(roles_from_agent_kit)}\n\n"
            f"Example RAG/story snippets:\n{rag_block}\n\n"
            "Now produce a JSON object with this exact shape:\n"
            "{\n"
            '  "stories": [Story, ...],\n'
            '  "version": 1\n'
            "}\n"
            "Use semantic ids like \"story-001\", \"story-002\", etc.\n"
            "Make sure journeys and personas are consistent with the context.\n"
        )

    def run(
        self,
        *,
        context_pack: ContextPack,
        agent_kit: AgentKit,
        rag_hits: List[Dict[str, Any]],
    ) -> StorySet:
        """
        Execute the Business Analyst step and return a validated StorySet.

        Raises BusinessAnalystAgentError on any failure.
        """
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(context_pack, agent_kit, rag_hits)

        try:
            raw = self._client.complete_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                schema=None,
            )
        except ModelClientError as e:
            raise BusinessAnalystAgentError(f"ModelClient failed for BusinessAnalyst: {e}") from e

        try:
            story_set = StorySet.model_validate(raw)
        except ValidationError as e:
            raise BusinessAnalystAgentError(f"Invalid StorySet JSON shape: {e}") from e

        # NOTE: L3 trace emission will be wired later in the runner.
        return story_set
