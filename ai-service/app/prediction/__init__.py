"""Compatibility boundary for the legacy prediction-models source tree.

New service callers import ``app.prediction.forecasting_mvp``; existing CLI
callers may still put app/prediction-models on PYTHONPATH and import prediction.
The legacy tree's sibling imports are retained here until a separate migration.
"""
from pathlib import Path
import sys

LEGACY_ROOT = Path(__file__).resolve().parents[1] / 'prediction-models'
__path__.append(str(LEGACY_ROOT / 'prediction'))
if str(LEGACY_ROOT) not in sys.path:
    sys.path.append(str(LEGACY_ROOT))
