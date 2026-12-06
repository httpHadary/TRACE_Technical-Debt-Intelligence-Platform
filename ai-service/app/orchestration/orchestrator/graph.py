
from langgraph.graph import StateGraph, START, END

from app.orchestration.orchestrator.state import AnalysisState
from app.orchestration.orchestrator.nodes import (
    load_static_analysis,
    load_satd,
    load_architecture,
    prepare_features,
    calculate_risk_effort,
    adjust_architecture_effort,
    generate_insights,
)


def build_graph():

    graph = StateGraph(AnalysisState)

    # Register nodes
    graph.add_node("load_static", load_static_analysis)
    graph.add_node("load_satd", load_satd)
    graph.add_node("load_architecture", load_architecture)

    graph.add_node("prepare_features", prepare_features)
    graph.add_node("calculate_risk_effort", calculate_risk_effort)
    graph.add_node("adjust_architecture_effort", adjust_architecture_effort)
    graph.add_node("generate_insights", generate_insights)

    # Parallel database retrieval
    graph.add_edge(START, "load_static")
    graph.add_edge(START, "load_satd")
    graph.add_edge(START, "load_architecture")

    # Synchronize after all retrieval nodes finish
    graph.add_edge(
        [
            "load_static",
            "load_satd",
            "load_architecture",
        ],
        "prepare_features",
    )

    # Sequential processing
    graph.add_edge("prepare_features", "calculate_risk_effort")
    graph.add_edge("calculate_risk_effort", "adjust_architecture_effort")
    graph.add_edge("adjust_architecture_effort", "generate_insights")

    graph.add_edge("generate_insights", END)

    return graph.compile()


analysis_graph = build_graph()
