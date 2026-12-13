"""Aggregate publication and research-only boundary, no accuracy rerun."""
import json
from hashlib import sha256
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]
# Published bytes from be29c0641417b5356c08f333e6b56539bbf28e43. Tests must
# also run in a shallow checkout without the closed PR's Git object.
HASHES = {
    'benchmark_aggregates.json': 'd464ef957f02b7a7c124a3ede64afb0808bc5a942e24d7616caadf56c3c2f9e3',
    'provenance.json': '9638ff82e7b52a6d7ff8e9f43d46877791e9f5142ddc7a0b551bc551e362e641',
    'router_execution_aggregates.json': '45c6e98bd7283dbe31bf8edd99290309dd2ac6794b2656d54b0d8fd3e88f26b4',
}


def test_aggregate_evidence_preserved_byte_for_byte():
    folder = ROOT / 'ai-service/app/prediction-models/examples/td_mart_benchmarks'
    for name in ('benchmark_aggregates.json', 'provenance.json', 'router_execution_aggregates.json'):
        data = (folder / name).read_bytes()
        json.loads(data)
        # No private originals or historical experiment output is rewritten.
        assert sha256(data).hexdigest() == HASHES[name]


def test_runner_does_not_activate_research_router():
    runner = (ROOT / 'ai-service/app/orchestration/orchestrator/runner.py').read_text()
    assert 'app.benchmarks' not in runner
    assert 'chronos' not in runner.lower()
