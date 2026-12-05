"""Hash-bound, read-only preliminary-analysis artifacts for API presentation."""
from pathlib import Path

from contracts import read_json, safe_id, write_json
from prediction.forecasting_multilanguage.contracts import digest, hash_id, revision

VERSION = 'cfamily.preliminary.bundle.v1'
DIRECTORY = '.cfamily-preliminary'


def make_artifact(repository_id, analysis):
    safe_id(repository_id)
    if not isinstance(analysis, dict) or analysis.get('version') != 'cfamily.preliminary.v1':
        raise ValueError('Versioned CFamily preliminary analysis required')
    inventory = analysis.get('inventory')
    if not isinstance(inventory, dict) or inventory.get('version') != 'cfamily.inventory.v2':
        raise ValueError('CFamily inventory v2 required')
    source_revision = inventory.get('revision')
    tree = inventory.get('source_tree_sha')
    if source_revision is not None: revision(source_revision)
    if tree is not None: revision(tree)
    payload = dict(version=VERSION, repository_id=repository_id,
                   revision=source_revision, source_tree_sha=tree,
                   analysis=analysis, analysis_sha256=digest(analysis))
    payload['artifact_sha256'] = digest(payload)
    return payload


def validate_artifact(value):
    fields = {'version', 'repository_id', 'revision', 'source_tree_sha',
              'analysis', 'analysis_sha256', 'artifact_sha256'}
    if not isinstance(value, dict) or set(value) != fields or value['version'] != VERSION:
        raise ValueError('Exact CFamily preliminary artifact v1 required')
    safe_id(value['repository_id'])
    if value['revision'] is not None: revision(value['revision'])
    if value['source_tree_sha'] is not None: revision(value['source_tree_sha'])
    hash_id(value['analysis_sha256']); hash_id(value['artifact_sha256'])
    if (not isinstance(value['analysis'], dict)
            or value['analysis'].get('version') != 'cfamily.preliminary.v1'
            or value['analysis_sha256'] != digest(value['analysis'])):
        raise ValueError('CFamily preliminary analysis digest mismatch')
    inventory = value['analysis'].get('inventory')
    if (not isinstance(inventory, dict) or inventory.get('revision') != value['revision']
            or inventory.get('source_tree_sha') != value['source_tree_sha']):
        raise ValueError('CFamily preliminary source identity mismatch')
    unsigned = dict(value); supplied = unsigned.pop('artifact_sha256')
    if supplied != digest(unsigned):
        raise ValueError('CFamily preliminary artifact digest mismatch')
    return value


def publish_artifact(registry, repository_id, analysis):
    root = Path(registry).resolve()
    if not root.is_dir() or root.is_symlink():
        raise ValueError('Existing real evidence registry required')
    directory = root / DIRECTORY
    if directory.exists() and (directory.is_symlink() or not directory.is_dir()):
        raise ValueError('Preliminary artifact path must be a real directory')
    directory.mkdir(exist_ok=True)
    destination = directory / (safe_id(repository_id) + '.json')
    artifact = make_artifact(repository_id, analysis)
    with destination.open('xb') as stream:
        stream.write(__import__('json').dumps(artifact, sort_keys=True, separators=(',', ':')).encode() + b'\n')
    return dict(repository_id=repository_id, path=str(destination),
                artifact_sha256=artifact['artifact_sha256'], status='PUBLISHED')


def list_artifacts(registry, *, max_artifacts=100):
    root = Path(registry).resolve()
    directory = root / DIRECTORY
    if not directory.exists():
        return []
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError('Preliminary artifact directory must be a real directory')
    paths = sorted(directory.iterdir())
    if len(paths) > max_artifacts:
        raise ValueError('Preliminary artifact registry exceeds the bounded listing')
    output = []
    for path in paths:
        if path.is_symlink() or not path.is_file() or path.suffix != '.json':
            raise ValueError('Unexpected preliminary artifact registry entry')
        if path.stat().st_size > 20_000_000:
            raise ValueError('Preliminary artifact exceeds size limit')
        artifact = validate_artifact(read_json(path))
        if path.stem != artifact['repository_id']:
            raise ValueError('Preliminary artifact filename/identity mismatch')
        output.append(artifact)
    return output
