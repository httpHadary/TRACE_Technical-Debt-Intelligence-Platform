"""Executable docs and migration invariants, without optional neural assets."""
import json
from pathlib import Path
import re
import subprocess
import sys

from app.orchestration.orchestrator.runner import run_analysis

ROOT = Path(__file__).resolve().parents[3]


def test_documented_example_executes_and_has_honest_status():
    path = ROOT / 'documentations/ai-service/request.example.json'
    request = json.loads(path.read_text())
    result = run_analysis(request)
    assert result['status'] == 'PARTIAL'  # explicitly incomplete columns
    assert result['features']['status'] == 'INCOMPLETE'
    assert result['forecast']['status'] == 'AVAILABLE'
    assert [f['prediction_minutes'] for f in result['forecast']['forecasts']] == [100] * 3
    assert result['satd']['detector'] == 'rules'
    completed = subprocess.run([sys.executable, str(ROOT / 'ai-service/main.py'), str(path)],
                               capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    assert json.loads(completed.stdout) == result


def test_new_documentation_links_resolve():
    docs = list((ROOT / 'documentations/ai-service').rglob('*.md'))
    docs.append(ROOT / 'ai-service/app/prediction-models/examples/td_mart_benchmarks/README.md')
    for doc in docs:
        for target in re.findall(r'\]\(([^)]+)\)', doc.read_text()):
            if target.startswith(('http:', 'https:', '#', 'mailto:')):
                continue
            assert (doc.parent / target.split('#')[0]).exists(), (doc, target)


def test_canonical_and_legacy_prediction_imports():
    service = ROOT / 'ai-service'
    for path, module in [(service, 'app.prediction.forecasting_mvp.persistence_flow'),
                         (service / 'app/prediction-models', 'prediction.forecasting_mvp.persistence_flow')]:
        code = f'import sys; sys.path.insert(0, {str(path)!r}); from {module} import derive; assert callable(derive)'
        completed = subprocess.run([sys.executable, '-c', code], capture_output=True, text=True)
        assert completed.returncode == 0, completed.stderr


def test_requirement_hashing_resolves_service_root():
    from prediction.forecasting_research.phase6_0.artifacts import source_identity
    identity = source_identity()
    assert len(identity['requirements-chronos-cpu-lock.txt']) == 64
