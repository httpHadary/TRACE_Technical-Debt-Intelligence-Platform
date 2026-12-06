
from app.orchestration.orchestrator.graph import analysis_graph


def run_analysis(
    analysis_id: str,
    repository_id: str,
    commit_sha: str,
):
    initial_state = {
        "analysis_id": analysis_id,
        "repository_id": repository_id,
        "commit_sha": commit_sha,
        "errors": [],
    }

    result = analysis_graph.invoke(initial_state)

    return result["insights"]
