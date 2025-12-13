from __future__ import annotations

from typing import Any, Dict, List

from pydantic import ValidationError

from dda.models import BriefInput, DomainPack, AgentKit
from orchestrator.client import ModelClient, ModelClientError
from orchestrator.state import ContextPack


class SystemAnalystAgentError(Exception):
    """Raised when SystemAnalystAgent fails to produce a valid ContextPack."""


class SystemAnalystAgent:
    """
    Minimal System Analyst agent for L3 MVP.

    Responsibilities:
    - Read the brief + DomainPack + AgentKit + RAG hits
    - Produce a structured ContextPack (goals, personas, journeys, risks, assumptions)
    - Enforce JSON-only output (validated via Pydantic ContextPack model)

    This agent does NOT:
    - Call other agents
    - Perform persona rounds
    """

    def __init__(self, model_client: ModelClient) -> None:
        self._client = model_client

    def _build_system_prompt(self) -> str:
        """
        System-level instructions that never change between calls.
        Determinism requirement: keep this stable.
        """
        return (
            "You are a senior Systems Analyst helping to design a software system. "
            "You will receive:\n"
            "- A short project brief (title, scope, constraints)\n"
            "- A detected domain and journey (DomainPack)\n"
            "- A list of domain-specific agents/roles (AgentKit)\n"
            "- A few retrieved example snippets from similar systems (RAG hits)\n\n"
            "Your job is to output a single JSON object called ContextPack that summarizes:\n"
            "- main_goals: key business or system goals\n"
            "- key_personas: list of important personas/roles\n"
            "- core_journeys: IDs or names of main user journeys\n"
            "- risks: key risks or failure modes\n"
            "- assumptions: explicit assumptions about users, environment, or scope\n\n"
            "Rules:\n"
            "- Output ONLY valid JSON, no extra text, no comments, no markdown.\n"
            "- Do NOT use trailing commas.\n"
            "- Use simple, short English phrases.\n"
            "- If you are unsure about something, leave the list empty rather than guessing.\n"
        )

    def _build_user_prompt(
        self,
        brief: BriefInput,
        domain_pack: DomainPack,
        agent_kit: AgentKit,
        rag_hits: List[Dict[str, Any]],
    ) -> str:
        """
        Build the user prompt with concrete project context.
        RAG text is inlined as simple numbered snippets.
        """
        # Summarize roles from AgentKit
        role_names = [agent.role for agent in agent_kit.agents]

        # Summarize RAG hits as short snippets
        snippets: List[str] = []
        for idx, hit in enumerate(rag_hits[:5]):  # cap for prompt length
            text = hit.get("text") or hit.get("chunk") or ""
            if not text:
                continue
            # Trim long chunks
            if len(text) > 350:
                text = text[:350] + "..."
            snippets.append(f"{idx+1}. {text}")

        rag_block = "\n".join(snippets) if snippets else "No example snippets available."

        constraints = ", ".join(brief.constraints or [])

        return (
            f"Brief title: {brief.title}\n"
            f"Brief scope: {brief.scope}\n"
            f"Constraints (if any): {constraints}\n\n"
            f"Detected domain: {domain_pack.domain}\n"
            f"Primary journey: {domain_pack.journey}\n"
            f"Ontology ref: {domain_pack.ontology_ref}\n\n"
            f"Available roles from AgentKit: {', '.join(role_names)}\n\n"
            f"Example RAG snippets (similar systems):\n{rag_block}\n\n"
            "Now produce a ContextPack JSON with this exact shape:\n"
            "{\n"
            '  "domain": string,\n'
            '  "main_goals": string[],\n'
            '  "key_personas": string[],\n'
            '  "core_journeys": string[],\n'
            '  "risks": string[],\n'
            '  "assumptions": string[],\n'
            '  "version": 1\n'
            "}\n"
        )

    def run(
        self,
        *,
        brief: BriefInput,
        domain_pack: DomainPack,
        agent_kit: AgentKit,
        rag_hits: List[Dict[str, Any]],
    ) -> ContextPack:
        """
        Execute the System Analyst step and return a validated ContextPack.

        Raises SystemAnalystAgentError on any failure.
        """
        system_prompt = self._build_system_prompt()
        user_prompt = self._build_user_prompt(brief, domain_pack, agent_kit, rag_hits)

        try:
            raw = self._client.complete_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                schema=None,  # schema validation handled by Pydantic below
            )
        except ModelClientError as e:
            raise SystemAnalystAgentError(f"ModelClient failed for SystemAnalyst: {e}") from e

        try:
            context_pack = ContextPack.model_validate(raw)
        except ValidationError as e:
            raise SystemAnalystAgentError(f"Invalid ContextPack JSON shape: {e}") from e

        # NOTE: L3 trace emission will be wired later in the runner.
        return context_pack
