"""Backend-neutral SQLite cache for bounded CFamily analysis reuse."""
import json
from pathlib import Path
import sqlite3
from time import time

from prediction.forecasting_multilanguage.contracts import canonical, digest


def cache_key(*, repository_id, revision, source_tree_sha, source_scope,
              tools, rules, commands=(), includes=(), macros=(), lookups=()):
    """Hash every input that can change an analysis result."""
    return digest(dict(repository_id=repository_id, revision=revision,
                       source_tree_sha=source_tree_sha, source_scope=source_scope,
                       tools=tools, rules=rules, commands=sorted(commands),
                       includes=sorted(includes), macros=sorted(macros),
                       lookups=sorted(lookups)))


class CFamilyAnalysisCache:
    """Small SQLite adapter with explicit parity/freshness gates.

    A cache entry is reusable only after a caller records fresh-output parity;
    unknown parity abstains.  The adapter does not infer parity or freshness.
    """
    VERSION = 'cfamily.cache.v2'

    def __init__(self, path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.execute('PRAGMA foreign_keys=ON')
        self.connection.execute('''CREATE TABLE IF NOT EXISTS cfamily_cache (
            cache_key TEXT PRIMARY KEY, result_sha256 TEXT NOT NULL,
            result_json TEXT NOT NULL, parity TEXT NOT NULL,
            source_fingerprint TEXT NOT NULL, created_utc REAL NOT NULL,
            elapsed_ms REAL, cpu_ms REAL, ram_bytes INTEGER,
            avoided_work INTEGER, abstention_reason TEXT)''')
        self.connection.commit()

    def close(self):
        self.connection.close()

    def __enter__(self): return self
    def __exit__(self, *_): self.close()

    def put(self, key, result, *, source_fingerprint, parity='UNKNOWN',
            elapsed_ms=None, cpu_ms=None, ram_bytes=None, avoided_work=None,
            abstention_reason=None):
        if parity != 'UNKNOWN':
            raise ValueError('Cache entries require fresh parity verification; use record_fresh_parity')
        raw = canonical(result).decode()
        result_sha = digest(result)
        self.connection.execute('''INSERT OR REPLACE INTO cfamily_cache
            (cache_key,result_sha256,result_json,parity,source_fingerprint,created_utc,
             elapsed_ms,cpu_ms,ram_bytes,avoided_work,abstention_reason)
             VALUES (?,?,?,?,?,?,?,?,?,?,?)''',
            (key, result_sha, raw, parity, source_fingerprint, time(), elapsed_ms,
             cpu_ms, ram_bytes, avoided_work, abstention_reason))
        self.connection.commit()
        return dict(cache_key=key, result_sha256=result_sha, parity=parity)

    def get(self, key, *, source_fingerprint, require_parity=True):
        row = self.connection.execute('SELECT * FROM cfamily_cache WHERE cache_key=?', (key,)).fetchone()
        if row is None:
            return dict(status='MISS', cache_key=key, reason='NO_ENTRY')
        (_, result_sha, raw, parity, fingerprint, created, elapsed, cpu, ram,
         avoided, abstention) = row
        if fingerprint != source_fingerprint:
            return dict(status='ABSTAIN', cache_key=key, reason='SOURCE_FINGERPRINT_MISMATCH')
        if require_parity and parity != 'PASS':
            return dict(status='ABSTAIN', cache_key=key, reason='FRESH_PARITY_NOT_PROVEN', parity=parity)
        result = json.loads(raw)
        if digest(result) != result_sha:
            return dict(status='ABSTAIN', cache_key=key, reason='RESULT_DIGEST_MISMATCH')
        return dict(status='HIT', cache_key=key, result=result, result_sha256=result_sha,
                    parity=parity, created_utc=created, elapsed_ms=elapsed, cpu_ms=cpu,
                    ram_bytes=ram, avoided_work=avoided, abstention_reason=abstention)

    def record_fresh_parity(self, key, fresh_result, *, source_fingerprint,
                            elapsed_ms=None, cpu_ms=None, ram_bytes=None,
                            avoided_work=None):
        """Compare a freshly computed result before enabling cache reuse."""
        row = self.connection.execute(
            'SELECT result_sha256,source_fingerprint FROM cfamily_cache WHERE cache_key=?',
            (key,)).fetchone()
        if row is None:
            return dict(status='ABSTAIN', cache_key=key, reason='NO_ENTRY')
        expected_sha, fingerprint = row
        if fingerprint != source_fingerprint:
            return dict(status='ABSTAIN', cache_key=key, reason='SOURCE_FINGERPRINT_MISMATCH')
        fresh_sha = digest(fresh_result)
        parity = 'PASS' if fresh_sha == expected_sha else 'FAIL'
        self.connection.execute('''UPDATE cfamily_cache SET parity=?,elapsed_ms=?,cpu_ms=?,
            ram_bytes=?,avoided_work=?,abstention_reason=? WHERE cache_key=?''',
            (parity, elapsed_ms, cpu_ms, ram_bytes, avoided_work,
             None if parity == 'PASS' else 'FRESH_RESULT_MISMATCH', key))
        self.connection.commit()
        return dict(status=parity, cache_key=key, expected_sha256=expected_sha,
                    fresh_sha256=fresh_sha,
                    reason=None if parity == 'PASS' else 'FRESH_RESULT_MISMATCH')

    def stats(self):
        row = self.connection.execute('''SELECT COUNT(*), SUM(parity='PASS'),
            SUM(parity!='PASS'), SUM(avoided_work) FROM cfamily_cache''').fetchone()
        return dict(version=self.VERSION, entries=row[0], parity_pass=row[1] or 0,
                    abstentions=row[2] or 0, avoided_work=row[3] or 0,
                    status='MEASURED_CACHE_STATS')
