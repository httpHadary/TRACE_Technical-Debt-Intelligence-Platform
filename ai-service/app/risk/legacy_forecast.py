"""Narrow process-isolated adapter to dev's existing persistence implementation.

The legacy directory has a hyphen and uses absolute `contracts`/`prediction`
imports. Resolve those in a child interpreter rather than changing the host's
sys.path/sys.modules, including in concurrent orchestrators. No DB is accessed.
"""
import json
from pathlib import Path
import subprocess
import sys

_ROOT = Path(__file__).resolve().parents[1] / 'prediction-models'
_SCRIPT = '''
import json, sys
sys.path.insert(0, sys.argv[1])
try:
    from prediction.forecasting_mvp.persistence_flow import derive
    history, forecasts = derive(json.load(sys.stdin))
    output = dict(status='OK', history=history, forecasts=forecasts)
except (ValueError, TypeError, KeyError, OverflowError) as exc:
    output = dict(status='INVALID_INPUT', reason=type(exc).__name__)
except ImportError as exc:
    output = dict(status='UNAVAILABLE', reason=type(exc).__name__)
print(json.dumps(output, allow_nan=False))
'''


def derive(source):
    """Run exactly persistence_flow.derive; return its history and forecasts."""
    try:
        result = subprocess.run([sys.executable, '-c', _SCRIPT, str(_ROOT)],
                                input=json.dumps(source, allow_nan=False),
                                capture_output=True, text=True, timeout=30, check=False)
    except subprocess.TimeoutExpired as exc:
        raise OSError('Legacy persistence runtime timeout') from exc
    if result.returncode:
        raise OSError('Legacy persistence runtime failed')
    output = json.loads(result.stdout)
    if output['status'] == 'INVALID_INPUT':
        raise ValueError(output['reason'])
    if output['status'] != 'OK':
        raise ImportError(output['reason'])
    return output['history'], output['forecasts']
