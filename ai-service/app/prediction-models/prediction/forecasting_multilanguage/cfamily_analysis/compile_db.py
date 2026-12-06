"""Strict, non-executing compilation-database and build-context adapters."""
from dataclasses import dataclass, asdict
import hashlib
import json
import posixpath
from pathlib import Path, PurePosixPath
import re
from typing import Mapping

from contracts import source_path
from prediction.forecasting_multilanguage.contracts import digest
from prediction.forecasting_multilanguage.contracts import canonical

BUILD_EVIDENCE_VERSION = 'cfamily.build.evidence.v2'


def _relative(path, root):
    value = str(path)
    root = Path(posixpath.normpath(str(root)))
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = root / candidate
    candidate = Path(posixpath.normpath(str(candidate)))
    try:
        relative = candidate.relative_to(root).as_posix()
    except ValueError as exc:
        raise ValueError('Build evidence path escapes repository root') from exc
    if relative != '.': source_path(relative)
    return relative


def _include_path(path, root):
    value = Path(path)
    if not value.is_absolute(): value = Path(root) / value
    normalized = Path(posixpath.normpath(str(value)))
    try:
        return normalized.relative_to(Path(root)).as_posix()
    except ValueError:
        # System/toolchain include roots may legitimately live outside the repo.
        # Record them as external context, never as repository inventory paths.
        return 'external:' + str(normalized)


def _args(row):
    if isinstance(row.get('arguments'), list) and row['arguments'] and all(isinstance(v, str) and '\0' not in v for v in row['arguments']):
        return list(row['arguments'])
    command = row.get('command')
    if isinstance(command, str):
        # compile_commands command strings are shell-like; support the common
        # quoted form without invoking a shell.  A malformed quote is rejected.
        import shlex
        try:
            args = shlex.split(command, posix=True)
            if not args or any('\0' in arg for arg in args):
                raise ValueError('Empty/invalid compiler command')
            return args
        except ValueError as exc:
            raise ValueError('Malformed compile command') from exc
    raise ValueError('Each compile command needs arguments or command')


def _flags(args, directory, root):
    includes, defines, flags = [], [], []
    skip_next = False
    for i, arg in enumerate(args):
        if skip_next:
            skip_next = False
            continue
        if arg in ('-I', '-isystem', '-iquote', '-include', '-D', '-U', '-std', '-x'):
            if i + 1 >= len(args):
                raise ValueError('Incomplete compiler flag')
            value = args[i + 1]
            skip_next = True
            if arg in ('-I', '-isystem', '-iquote'):
                includes.append(_include_path(Path(directory) / value, root))
            elif arg == '-D':
                defines.append(value)
            elif arg == '-U':
                defines.append('-U' + value)
            else:
                flags.append(arg + '=' + value)
        elif arg.startswith(('-I', '-isystem', '-iquote')) and len(arg) > 2:
            prefix = next(p for p in ('-isystem', '-iquote', '-I') if arg.startswith(p))
            includes.append(_include_path(Path(directory) / arg[len(prefix):], root))
        elif arg.startswith(('-D', '-U')):
            defines.append(arg[2:] if arg.startswith('-D') else arg)
        elif arg.startswith('-std='):
            flags.append(arg)
        elif arg not in ('-c',) and not arg.startswith(('-o', '/Fo')):
            flags.append(arg)
    return sorted(set(includes)), sorted(set(defines)), sorted(set(flags))


@dataclass(frozen=True)
class CompilationDatabase:
    version: str
    complete: bool
    repository_root: str
    translation_units: tuple
    commands: tuple
    database_sha256: str
    missing_context: tuple = ()

    def as_dict(self):
        return asdict(self)


def read_compile_database(value, *, repository_root='.') -> dict:
    """Parse a compile DB object or file without running any command."""
    if isinstance(value, (str, Path)):
        raw = Path(value).read_bytes()
        try:
            from contracts import _unique_object
            entries = json.loads(raw, object_pairs_hook=_unique_object,
                                 parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError('Invalid compile_commands.json') from exc
        sha = hashlib.sha256(raw).hexdigest()
        raw_text = raw.decode('utf-8', errors='strict')
    else:
        entries = value
        raw_text = canonical(value).decode('utf-8')
        sha = hashlib.sha256(raw_text.encode()).hexdigest()
    if not isinstance(entries, list) or not entries:
        raise ValueError('Nonempty compilation database required')
    # Lexical normalization keeps self-contained archive replay independent of
    # the current host's symlinks or the existence of the original checkout.
    root = Path(posixpath.abspath(str(repository_root)))
    commands, seen = [], set()
    for row in entries:
        if not isinstance(row, dict) or not isinstance(row.get('file'), str) or not isinstance(row.get('directory', str(root)), str):
            raise ValueError('Compile database row requires file and directory')
        directory = Path(row.get('directory', root))
        if not directory.is_absolute(): directory = root / directory
        path = _relative(directory / row['file'], root)
        source_path(path)
        args = _args(row)
        includes, defines, flags = _flags(args, directory, root)
        command = dict(file=path, directory=_relative(directory, root),
                       arguments=args, includes=includes, defines=defines, flags=flags,
                       command_sha256=digest(dict(file=path, arguments=args, includes=includes, defines=defines, flags=flags)))
        # A TU can legitimately have debug/release, platform or macro variants.
        # Preserve argument/search order and every distinct command, never merge
        # their semantics into one synthetic configuration.
        identity = digest(command)
        if identity not in seen:
            commands.append(command)
            seen.add(identity)
    commands.sort(key=lambda c: (c['file'], c['directory'], c['command_sha256']))
    result = dict(version=BUILD_EVIDENCE_VERSION, complete=True, repository_root=str(root),
                  translation_units=sorted({c['file'] for c in commands}), commands=commands,
                  database_sha256=sha, database_raw=raw_text, missing_context=[])
    result['lookup_sha256'] = digest({k: result[k] for k in ('translation_units', 'commands')})
    return result


def validate_build_evidence(evidence: Mapping, *, revision=None, source_tree_sha=None) -> dict:
    """Validate an explicit hash-bound supported mode."""
    if not isinstance(evidence, Mapping) or evidence.get('version') != BUILD_EVIDENCE_VERSION:
        raise ValueError('CFamily build evidence v2 required')
    mode = evidence.get('mode')
    if mode not in ('COMPILATION_DATABASE', 'AUTOCONFIG'):
        raise ValueError('Supported CFamily build mode required')
    for field, expected in (('revision', revision), ('source_tree_sha', source_tree_sha)):
        if expected is not None and evidence.get(field) != expected:
            raise ValueError('Build evidence revision/tree binding mismatch')
    if mode == 'COMPILATION_DATABASE':
        db = evidence.get('compile_database')
        if not isinstance(db, Mapping) or db.get('complete') is not True:
            raise ValueError('Complete compilation database required')
        if (not db.get('database_sha256') or not db.get('lookup_sha256')
                or not isinstance(db.get('database_raw'), str)):
            raise ValueError('Hash-bound compilation database required')
        if hashlib.sha256(db['database_raw'].encode()).hexdigest() != db['database_sha256']:
            raise ValueError('Compilation database payload hash mismatch')
        from contracts import _unique_object
        raw_rows = json.loads(db['database_raw'], object_pairs_hook=_unique_object,
                              parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))
        rebuilt = read_compile_database(raw_rows, repository_root=db.get('repository_root', ''))
        for field in ('translation_units', 'commands', 'lookup_sha256'):
            if db.get(field) != rebuilt[field]:
                raise ValueError('Compilation database raw/normalized command mismatch: ' + field)
        if not isinstance(db.get('translation_units'), list) or not db['translation_units']:
            raise ValueError('Compilation database translation units required')
        if len(set(db['translation_units'])) != len(db['translation_units']):
            raise ValueError('Duplicate translation unit in compilation database')
        commands = db.get('commands')
        if not isinstance(commands, list) or sorted({c.get('file') for c in commands}) != sorted(db['translation_units']):
            raise ValueError('Compilation database commands/translation units mismatch')
        for command in commands:
            expected = digest({k: command[k] for k in ('file', 'arguments', 'includes', 'defines', 'flags')})
            if command.get('command_sha256') != expected:
                raise ValueError('Compilation command digest mismatch')
        lookup = digest({'translation_units': db['translation_units'], 'commands': commands})
        if db['lookup_sha256'] != lookup:
            raise ValueError('Compilation database lookup digest mismatch')
    else:
        for field in ('config_hash', 'result_hash'):
            if not isinstance(evidence.get(field), str) or not re.fullmatch(r'[0-9a-f]{64}', evidence[field]):
                raise ValueError('Hash-bound AutoConfig evidence required')
        if evidence.get('config_status') != 'SUCCESS' or evidence.get('result_status') != 'SUCCESS':
            raise ValueError('AutoConfig success evidence required')
        if (not isinstance(evidence.get('config_evidence'), str)
                or not isinstance(evidence.get('result_evidence'), str)
                or hashlib.sha256(evidence['config_evidence'].encode()).hexdigest() != evidence['config_hash']
                or hashlib.sha256(evidence['result_evidence'].encode()).hexdigest() != evidence['result_hash']):
            raise ValueError('AutoConfig evidence digest mismatch')
    return dict(evidence)
