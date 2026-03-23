"""
LangGraph node functions — thin wrappers that call agents and merge their
output back into the WorkflowState.

Each function has the signature: (state: WorkflowState) -> dict
The returned dict is merged into the state by LangGraph.

Note: Nodes receive a DB session from the graph builder via closure.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.orchestration.state import WorkflowState
from app.agents.planner import PlannerAgent
from app.agents.discovery import CompetitorDiscoveryAgent
from app.agents.crawler import WebResearchAgent
from app.agents.extractor import ExtractionAgent
from app.agents.analyst import (
    ICPDefinitionAgent,
    CustomerPainAgent,
    PositioningAgent,
    RevenueFunnelAgent,
    BottleneckAgent,
    ConversionAuditAgent,
    GTMStrategyAgent,
    CriticAgent,
)
from app.agents.report_synthesizer import ReportSynthesisAgent

logger = logging.getLogger(__name__)


def _record_error(state: WorkflowState, agent_name: str, error: Exception) -> dict:
    """Append an error entry to state.errors."""
    errors = list(state.get("errors", []))
    errors.append({
        "agent": agent_name,
        "message": str(error),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    return {"errors": errors}


def make_nodes(db: AsyncSession):
    """
    Factory: creates all node functions with a shared DB session.
    Returns a dict of {node_name: async_function}.
    """

    async def planner_node(state: WorkflowState) -> dict:
        try:
            agent = PlannerAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("planner")
            return {
                "plan": output.plan.model_dump() if output.plan else None,
                "completed_agents": completed,
                "current_phase": "Discovery",
            }
        except Exception as e:
            logger.error(f"Planner node failed: {e}")
            return _record_error(state, "planner", e)

    async def discovery_node(state: WorkflowState) -> dict:
        try:
            agent = CompetitorDiscoveryAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("competitor_discovery")
            return {
                "competitors": [c.model_dump() for c in output.competitors],
                "completed_agents": completed,
            }
        except Exception as e:
            logger.error(f"Discovery node failed: {e}")
            return _record_error(state, "competitor_discovery", e)

    async def crawler_node(state: WorkflowState) -> dict:
        try:
            agent = WebResearchAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("web_research")
            return {
                "crawl_summary": output.model_dump(),
                "completed_agents": completed,
                "current_phase": "Extraction",
            }
        except Exception as e:
            logger.error(f"Crawler node failed: {e}")
            return _record_error(state, "web_research", e)

    async def extraction_node(state: WorkflowState) -> dict:
        try:
            agent = ExtractionAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("extraction")
            return {
                "extraction_complete": output.target_extracted,
                "completed_agents": completed,
                "current_phase": "Analysis",
            }
        except Exception as e:
            logger.error(f"Extraction node failed: {e}")
            return _record_error(state, "extraction", e)

    async def icp_definition_node(state: WorkflowState) -> dict:
        try:
            agent = ICPDefinitionAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("icp_definition")
            return {
                "icp_findings": [f.model_dump() for f in output.findings],
                "completed_agents": completed,
            }
        except Exception as e:
            logger.error(f"ICP definition node failed: {e}")
            return _record_error(state, "icp_definition", e)

    async def customer_pain_node(state: WorkflowState) -> dict:
        try:
            agent = CustomerPainAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("customer_pain")
            return {
                "customer_pain_findings": [f.model_dump() for f in output.findings],
                "completed_agents": completed,
            }
        except Exception as e:
            logger.error(f"Customer pain node failed: {e}")
            return _record_error(state, "customer_pain", e)

    async def positioning_node(state: WorkflowState) -> dict:
        try:
            agent = PositioningAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("positioning")
            return {
                "positioning_findings": [f.model_dump() for f in output.findings],
                "completed_agents": completed,
            }
        except Exception as e:
            logger.error(f"Positioning node failed: {e}")
            return _record_error(state, "positioning", e)

    async def revenue_funnel_node(state: WorkflowState) -> dict:
        try:
            agent = RevenueFunnelAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("revenue_funnel")
            return {
                "revenue_funnel_findings": [f.model_dump() for f in output.findings],
                "completed_agents": completed,
            }
        except Exception as e:
            logger.error(f"Revenue funnel node failed: {e}")
            return _record_error(state, "revenue_funnel", e)

    async def bottleneck_node(state: WorkflowState) -> dict:
        try:
            agent = BottleneckAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("bottleneck")
            return {
                "bottleneck_findings": [f.model_dump() for f in output.findings],
                "completed_agents": completed,
            }
        except Exception as e:
            logger.error(f"Bottleneck node failed: {e}")
            return _record_error(state, "bottleneck", e)

    async def conversion_node(state: WorkflowState) -> dict:
        try:
            agent = ConversionAuditAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("conversion_audit")
            return {
                "conversion_findings": [f.model_dump() for f in output.findings],
                "completed_agents": completed,
            }
        except Exception as e:
            logger.error(f"Conversion node failed: {e}")
            return _record_error(state, "conversion_audit", e)

    async def gtm_node(state: WorkflowState) -> dict:
        try:
            agent = GTMStrategyAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("gtm_strategy")
            return {
                "gtm_findings": [f.model_dump() for f in output.findings],
                "completed_agents": completed,
            }
        except Exception as e:
            logger.error(f"GTM node failed: {e}")
            return _record_error(state, "gtm_strategy", e)

    async def critic_node(state: WorkflowState) -> dict:
        try:
            agent = CriticAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("critic")
            return {
                "critic_findings": [f.model_dump() for f in output.findings],
                "completed_agents": completed,
                "current_phase": "Synthesis",
            }
        except Exception as e:
            logger.error(f"Critic node failed: {e}")
            return _record_error(state, "critic", e)

    async def report_synthesis_node(state: WorkflowState) -> dict:
        try:
            agent = ReportSynthesisAgent(db)
            output = await agent.run(state)
            completed = list(state.get("completed_agents", []))
            completed.append("report_synthesis")
            return {
                "report_ids": output.reports_generated,
                "completed_agents": completed,
                "current_phase": "Complete",
            }
        except Exception as e:
            logger.error(f"Report synthesis node failed: {e}")
            return _record_error(state, "report_synthesis", e)

    return {
        "planner": planner_node,
        "competitor_discovery": discovery_node,
        "web_research": crawler_node,
        "extraction": extraction_node,
        "icp_definition": icp_definition_node,
        "customer_pain": customer_pain_node,
        "positioning": positioning_node,
        "revenue_funnel": revenue_funnel_node,
        "bottleneck": bottleneck_node,
        "conversion_audit": conversion_node,
        "gtm_strategy": gtm_node,
        "critic": critic_node,
        "report_synthesis": report_synthesis_node,
    }
