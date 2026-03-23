"""
Agent registry — all agents available for use in pipelines.
"""
from app.agents.base import BaseAgent, AgentOutput  # noqa: F401
from app.agents.planner import PlannerAgent  # noqa: F401
from app.agents.discovery import CompetitorDiscoveryAgent  # noqa: F401
from app.agents.crawler import WebResearchAgent  # noqa: F401
from app.agents.extractor import ExtractionAgent  # noqa: F401
from app.agents.analyst import (  # noqa: F401
    PositioningAgent,
    ConversionAuditAgent,
    GTMStrategyAgent,
    CriticAgent,
)
from app.agents.report_synthesizer import ReportSynthesisAgent  # noqa: F401

# Registry maps agent name → class for dynamic instantiation
AGENT_REGISTRY: dict = {
    "planner": PlannerAgent,
    "competitor_discovery": CompetitorDiscoveryAgent,
    "web_research": WebResearchAgent,
    "extraction": ExtractionAgent,
    "positioning": PositioningAgent,
    "conversion_audit": ConversionAuditAgent,
    "gtm_strategy": GTMStrategyAgent,
    "critic": CriticAgent,
    "report_synthesis": ReportSynthesisAgent,
}
