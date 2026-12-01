"""Lightweight deterministic request router (Decision 4).

Routes ordinary conversation and simple single-tool requests to
AgentOrchestrator (streaming, low latency), and routes research, comparison,
evaluation, and multi-step requests to MultiAgentOrchestrator.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal


RouteMode = Literal["single", "multi"]


@dataclass(frozen=True)
class RoutingDecision:
    mode: RouteMode
    reason: str
    specialist_roles: tuple[str, ...]


_RESEARCH_RE = re.compile(
    r"\b(research|investigate|gather|survey|look up|find out|sources?|evidence)\b",
    re.IGNORECASE,
)
_ANALYSIS_RE = re.compile(
    r"\b(analy[sz]e|compare|comparison|evaluate|assess|trade-?offs?|pros and cons|benchmark|recommend)\b",
    re.IGNORECASE,
)
_EXECUTION_RE = re.compile(
    r"\b(calculate|compute|execute|run|use the tool|call the tool|fetch|query the database|create|build|draft|generate)\b",
    re.IGNORECASE,
)
_MULTI_STEP_RE = re.compile(
    r"\b(then|after that|step by step|multi-step|first\b.*\bthen|and also|as well as)\b",
    re.IGNORECASE,
)


def route_request(user_text: str) -> RoutingDecision:
    """Classify a user turn into single-agent vs multi-agent execution."""
    text = (user_text or "").strip()
    if not text:
        return RoutingDecision("single", "empty_or_trivial_input", ())

    has_research = bool(_RESEARCH_RE.search(text))
    has_analysis = bool(_ANALYSIS_RE.search(text))
    has_execution = bool(_EXECUTION_RE.search(text))
    has_multi_step = bool(_MULTI_STEP_RE.search(text))

    signal_count = sum([has_research, has_analysis, has_execution])
    roles: list[str] = []
    if has_research:
        roles.append("research")
    if has_execution:
        roles.append("execution")
    if has_analysis or (has_research and not roles):
        roles.append("analysis")

    if signal_count >= 2 or (has_multi_step and signal_count >= 1) or has_research or has_analysis:
        if not roles:
            roles.append("analysis")
        if has_research and "analysis" not in roles:
            roles.append("analysis")
        reason_parts = []
        if has_research:
            reason_parts.append("research")
        if has_analysis:
            reason_parts.append("analysis")
        if has_execution:
            reason_parts.append("execution")
        if has_multi_step:
            reason_parts.append("multi_step")
        return RoutingDecision(
            mode="multi",
            reason="multi_agent_" + "+".join(reason_parts),
            specialist_roles=tuple(roles[:3]),
        )

    if has_execution:
        return RoutingDecision("single", "single_tool_or_direct_action", ())

    return RoutingDecision("single", "conversational_or_simple_query", ())
