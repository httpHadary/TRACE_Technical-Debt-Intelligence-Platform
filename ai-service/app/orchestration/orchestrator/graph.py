"""LangGraph connecting data collection phases and their database persistence."""

from app.orchestration.orchestrator.state import AnalysisState


def _route(state):
    return "td_mart" if "trigger" in state else "offline"


def _offline_analysis(state):
    from app.orchestration.orchestrator.runner import run_analysis
    return run_analysis(state)


def build_graph():
    from langgraph.graph import END, START, StateGraph
    from app.orchestration.orchestrator.nodes import (
        collect_dependency_graph,
        collect_td_mart,
        calculate_architecture_effort,
        calculate_file_risk,
        detect_satd,
        calculate_td_forecast,
        final_assessment,
    )

    graph = StateGraph(AnalysisState)
    graph.add_node("offline", _offline_analysis)
    graph.add_node("td_mart", collect_td_mart)
    graph.add_node("satd", detect_satd)
    graph.add_node("dependency_graph", collect_dependency_graph)
    graph.add_node("architecture_analysis", calculate_architecture_effort)
    graph.add_node("risk_calculation", calculate_file_risk)
    graph.add_node("td_prediction", calculate_td_forecast)
    graph.add_node("final_assessment", final_assessment)
    graph.add_conditional_edges(START, _route, {"offline": "offline", "td_mart": "td_mart"})
    graph.add_edge("offline", END)
    graph.add_edge("td_mart", "satd")
    graph.add_edge("satd", "dependency_graph")
    graph.add_edge("dependency_graph", "risk_calculation")
    graph.add_edge("risk_calculation", "td_prediction")
    graph.add_edge("td_prediction", "architecture_analysis")
    graph.add_edge("architecture_analysis", "final_assessment")
    graph.add_edge("final_assessment", END)
    return graph.compile()


try:
    analysis_graph = build_graph()
except ModuleNotFoundError as exc:
    if not exc.name or not exc.name.startswith("langgraph"):
        raise

    class _OfflineGraph:
        def invoke(self, state):
            if "trigger" in state:
                raise RuntimeError("LangGraph is required for connected analysis runs")
            return _offline_analysis(state)

    analysis_graph = _OfflineGraph()
