"""
LangGraph workflow graph definition.

The pipeline has three tiers:
  1. CORE (always run): planner → competitor_discovery → web_research → extraction
  2. ANALYSIS (configurable): selected from STAGE_NODE_MAP based on enabled_stages
  3. SYNTHESIS (always run): report_synthesis

enabled_stages controls which analysis nodes are included.
"""
import logging

from langgraph.graph import StateGraph, END

from app.orchestration.state import WorkflowState
from app.orchestration.nodes import make_nodes

logger = logging.getLogger(__name__)

# ── Core nodes that always run ─────────────────────────────────────────────────
CORE_NODES = [
    "planner",
    "competitor_discovery",
    "web_research",
    "extraction",
]

# ── Maps user-facing stage names → backend analysis node names ─────────────────
# Stages with the same node deduplicate automatically.
STAGE_NODE_MAP: dict[str, list[str]] = {
    "define_icp":          ["icp_definition"],
    "customer_pain":       ["customer_pain"],
    "competitor_analysis": ["positioning"],
    "market_gaps":         ["positioning"],    # same node as competitor_analysis
    "revenue_funnel":      ["revenue_funnel"],
    "bottlenecks":         ["bottleneck"],
    "revenue_impact":      ["conversion_audit", "gtm_strategy"],
    "recommend_strategy":  ["critic"],
}

# ── Canonical ordering of analysis nodes (for deterministic graph edges) ───────
ANALYSIS_NODE_ORDER = [
    "icp_definition",
    "customer_pain",
    "positioning",
    "revenue_funnel",
    "bottleneck",
    "conversion_audit",
    "gtm_strategy",
    "critic",
]

# ── All stages (default — enables everything) ──────────────────────────────────
ALL_STAGES = list(STAGE_NODE_MAP.keys())

SYNTHESIS_NODE = "report_synthesis"


def _resolve_analysis_nodes(enabled_stages: list[str] | None) -> list[str]:
    """
    Given a list of enabled stage names, return the ordered list of unique
    analysis node names to include in the pipeline.

    If enabled_stages is None or empty, all analysis nodes run.
    """
    stages = enabled_stages if enabled_stages else ALL_STAGES

    # Collect unique node names, preserving ANALYSIS_NODE_ORDER
    requested: set[str] = set()
    for stage in stages:
        for node in STAGE_NODE_MAP.get(stage, []):
            requested.add(node)

    return [n for n in ANALYSIS_NODE_ORDER if n in requested]


def build_research_graph(db, enabled_stages: list[str] | None = None):
    """
    Build and compile the LangGraph StateGraph for the research workflow.

    Args:
        db: AsyncSession — injected from the job service at runtime
        enabled_stages: Optional list of stage names to include. If None, all run.

    Returns:
        A compiled LangGraph graph ready for ainvoke()
    """
    analysis_nodes = _resolve_analysis_nodes(enabled_stages)
    node_order = CORE_NODES + analysis_nodes + [SYNTHESIS_NODE]

    logger.info(f"Building research graph with nodes: {node_order}")

    nodes = make_nodes(db)
    graph = StateGraph(WorkflowState)

    for node_name in node_order:
        graph.add_node(node_name, nodes[node_name])

    graph.set_entry_point(node_order[0])

    for i in range(len(node_order) - 1):
        graph.add_edge(node_order[i], node_order[i + 1])

    graph.add_edge(node_order[-1], END)

    return graph.compile()


async def run_research_workflow(
    db,
    initial_state: WorkflowState,
    enabled_stages: list[str] | None = None,
) -> WorkflowState:
    """
    Execute the full research workflow for a given job.

    Args:
        db: AsyncSession
        initial_state: WorkflowState with at minimum job_id, company_name,
                       website, and research_goal populated
        enabled_stages: Which analysis stages to run. None = all.

    Returns:
        Final WorkflowState after all nodes have run
    """
    graph = build_research_graph(db, enabled_stages=enabled_stages)

    logger.info(f"Starting research workflow for job: {initial_state.get('job_id')}")

    state: WorkflowState = {
        "errors": [],
        "completed_agents": [],
        "competitors": [],
        "icp_findings": [],
        "customer_pain_findings": [],
        "positioning_findings": [],
        "revenue_funnel_findings": [],
        "bottleneck_findings": [],
        "conversion_findings": [],
        "gtm_findings": [],
        "critic_findings": [],
        "report_ids": [],
        "enabled_stages": enabled_stages or ALL_STAGES,
        **initial_state,  # type: ignore[misc]
    }

    final_state = await graph.ainvoke(state)

    logger.info(
        f"Workflow complete for job {initial_state.get('job_id')}. "
        f"Completed agents: {final_state.get('completed_agents', [])}"
    )

    return final_state
