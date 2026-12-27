"""Extract one project measurement series from an origin-pinned TD Mart."""

import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re

COMPONENT_COLUMNS = ("sonar_sqale_index", "sonar_reliability_remediation_effort", "sonar_security_remediation_effort")


def _minutes(raw):
    try:
        value = Decimal(raw)
    except (InvalidOperation, TypeError):
        return None
    if value.is_finite() and 0 <= value <= 2**63 - 1 and value == value.to_integral_value():
        return int(value)
    return None


def _measurement_domain(path):
    try:
        manifest = json.loads(path.with_name("manifest.json").read_text())
        [(project, captures)] = manifest["analyzer_per_run"].items()
        domains = {
            (capture["sonarqube_version"], capture["quality_profile"], capture["rules_hash"])
            for capture in captures
        }
        [(version, profile, rules)] = domains
        if not version or not profile or not re.fullmatch(r"[0-9a-f]{16,64}", rules or ""):
            return None
    except (OSError, KeyError, AttributeError, TypeError, ValueError):
        return None
    fingerprint = hashlib.sha256(json.dumps([version, profile, rules]).encode()).hexdigest()
    return project, f"td-mart-{fingerprint}"


def pinned_project_history(mart_path: str, through: str, origin_sha: str):
    """Return the scoped native rows and domain, with an unknown row at a missing origin."""
    path = Path(mart_path)
    origin = (origin_sha, date.fromisoformat(through), (None, None, None))
    measured = _measurement_domain(path)
    if measured is None:
        return [origin], "td-mart-unverified"
    project, domain = measured
    project_path = path.with_name("mart_project.csv")
    if project_path.is_file():
        path = project_path
    by_week = {}
    with path.open(newline="", encoding="utf-8-sig") as stream:
        for row in csv.DictReader(stream):
            if row.get("level") != "project":
                continue
            sha = (row.get("sha") or "").lower()
            try:
                week = date.fromisoformat(row["week"])
            except (KeyError, TypeError, ValueError):
                return [origin], domain
            if week > origin[1]:
                continue
            if row.get("project_id") != project or not re.fullmatch(r"[0-9a-f]{40}", sha) or week in by_week:
                return [origin], "td-mart-unverified"
            by_week[week] = (sha, week, tuple(_minutes(row.get(key)) for key in COMPONENT_COLUMNS))

    by_revision = {}
    for week, observation in sorted(by_week.items()):
        sha, _, components = observation
        if sha == origin_sha:
            origin = (sha, origin[1], components)
            break
        if week >= origin[1]:
            # The final slot belongs to the exact pinned origin.
            break
        if sha not in by_revision or (None in by_revision[sha][2] and None not in components):
            by_revision[sha] = observation
    return sorted(by_revision.values(), key=lambda row: row[1]) + [origin], domain
