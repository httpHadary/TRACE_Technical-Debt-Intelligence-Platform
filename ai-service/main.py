"""Thin JSON-in/JSON-out offline launcher. Run: python main.py request.json."""
import argparse
import json
from pathlib import Path
import sys

from app.orchestration.orchestrator.runner import run_analysis


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('request', type=Path)
    args = parser.parse_args(argv)
    try:
        request = json.loads(args.request.read_text(encoding='utf-8'),
                             parse_constant=lambda value: (_ for _ in ()).throw(ValueError(value)))
        print(json.dumps(run_analysis(request), allow_nan=False, sort_keys=True))
    except (ValueError, OSError, TypeError) as exc:
        print(json.dumps(dict(status='INVALID', error=type(exc).__name__)), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
