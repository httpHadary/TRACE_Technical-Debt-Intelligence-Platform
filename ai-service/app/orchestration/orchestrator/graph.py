"""Compatibility invoke facade for the explicit-input MVP (no LangGraph needed)."""
from .runner import run_analysis


class AnalysisGraph:
    def invoke(self, request):
        return run_analysis(request)


def build_graph():
    return AnalysisGraph()


analysis_graph = build_graph()
