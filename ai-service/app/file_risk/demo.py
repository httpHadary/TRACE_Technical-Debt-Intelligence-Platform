"""Synthetic engineering demo only. python -m app.file_risk.demo."""
import json
from pathlib import Path
import subprocess
import tempfile

from .core import build_bundle


def git(repo, *args):
    return subprocess.run(['git', '-C', str(repo), *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def main():
    temp_root = Path('/tmp/opencode')
    root = Path(tempfile.mkdtemp(prefix='trace-synthetic-file-risk-',
                                dir=temp_root if temp_root.is_dir() else None))
    repo = root / 'demo-repository'
    repo.mkdir()
    git(repo, 'init', '-q')
    git(repo, 'config', 'user.email', 'demo@example.invalid')
    git(repo, 'config', 'user.name', 'TRACE synthetic demo')
    (repo / 'src').mkdir()
    for name, text in {'PaymentService.java': 'class PaymentService { void charge() { return; } }\n',
                       'auth.py': 'def authenticate(user):\n    return user\n',
                       'utils.ts': 'export const normalize = (x: string) => x.trim();\n'}.items():
        (repo / 'src' / name).write_text(text)
    git(repo, 'add', '.')
    git(repo, 'commit', '-q', '-m', 'synthetic demo files')
    revision = git(repo, 'rev-parse', 'HEAD')
    measures = root / 'synthetic-measures.json'
    measures.write_text(json.dumps({'measures': [dict(file_path='src/' + path, sqale_index=minutes,
        repository_id=repo.name, source_revision=revision, measurement_provenance='SYNTHETIC_NOT_SONAR_SCAN')
        for path, minutes in [('PaymentService.java', 240), ('auth.py', 85), ('utils.ts', 0)]]}))
    issues = root / 'synthetic-issues.json'
    issues.write_text(json.dumps({'issues': [dict(file_path='src/PaymentService.java', severity='MAJOR',
        type='CODE_SMELL', message='Synthetic demonstration issue', line=1,
        repository_id=repo.name, source_revision=revision)]}))
    registry = root / 'registry'
    build_bundle(repo, revision, registry / 'synthetic-file-risk', measures, issues)
    print(registry)


if __name__ == '__main__':
    main()
