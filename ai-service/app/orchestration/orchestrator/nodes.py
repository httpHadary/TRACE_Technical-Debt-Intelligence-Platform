
from app.orchestration.orchestrator.state.py import AnalysisState

def load_static_analysis(state: AnalysisState):
    data = analysis_repository.get_static_analysis(
        state["analysis_id"]
    )

    return {"static_analysis": data}


def load_satd(state: AnalysisState):
    data = analysis_repository.get_satd_data(
        state["analysis_id"]
    )

    return {"satd_data": data}


def load_architecture(state: AnalysisState):
    data = analysis_repository.get_architecture_data(
        state["analysis_id"]
    )

    return {"architecture_data": data}


def prepare_features(state: AnalysisState):
    features = feature_preparation.prepare(
        static_analysis=state["static_analysis"],
        satd_data=state["satd_data"],
        architecture_data=state["architecture_data"],
    )

    feature_validation.validate(features)

    return {"model_features": features}


def calculate_risk_effort(state: AnalysisState):
    results = risk_remediation_model.predict(
        state["model_features"]
    )

    return {"baseline_results": results}


def adjust_architecture_effort(state: AnalysisState):
    results = effort_adjustment.calculate(
        baseline_results=state["baseline_results"],
        architecture_data=state["architecture_data"],
    )

    return {"adjusted_results": results}


def generate_insights(state: AnalysisState):
    insights = insight_generator.generate(
        baseline_results=state["baseline_results"],
        adjusted_results=state["adjusted_results"],
        static_analysis=state["static_analysis"],
        satd_data=state["satd_data"],
        architecture_data=state["architecture_data"],
    )

    return {"insights": insights}
