# Four separate risk-service entry points

[Risk documentation index](RISK_README.md)

## Outcome semantics and asset availability

| Capability | Entry point | Meaning | Requires fitted weights? |
| --- | --- | --- | --- |
| File priority | `app.file_risk.build_bundle`, `verify_bundle` | High / Medium / Low / Unknown review priority, original evidence policy | No |
| SATD removal | `app.satd_removal.predict_batch` | Probability a SATD comment disappears by 30/60/90 days | Explicitly injected fitted RemovalModel; none provided/admitted |
| Forecast | `app.risk.run` → existing persistence `derive` | Future analyzer debt minutes, persistence baseline | No; no duplicate algorithm |
| Experimental warnings | File bundle `ai`, separately exposed by handoff | Possible Java debt-type warnings, never priority | Opt-in, operator-staged local safetensors Tesoro; none shipped |

No unified risk score, effort predictor, corrective-maintenance model or future
finding classifier is implemented. CMR90 research is production NO-GO; NPF90
research says not to freeze a model. These are not substitutes for admitted
artifacts. Located fictional SATD smoke artifacts have **not** been loaded,
copied, or presented as real-data models.

## Callable orchestrator boundary

From `ai-service/`, call `app.risk.run(request, *, removal_model=None,
removal_provenance=None)`. The request is JSON-compatible with exactly:

```python
from app.risk import run

request = {
    "version": "risk.handoff.v1",
    "repository_id": "my-repository",
    "revision": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
    "file_risk_bundle": None,  # or explicit local verified bundle directory
    "removal_inputs": None,   # or [{"row_id": 64_hex_digest, "text": past_comment}]
    "forecast_source": None,  # or existing persistence observations JSON object
}
response = run(request)
```

Repository IDs use safe alphanumeric/underscore/dot/hyphen spelling, max 128
characters; revision is a full lowercase 40/64-hex commit identity. All capability
inputs must be explicit (use null when absent). No database inference, database
credentials, repository lookup, or ambient model configuration occurs.

Response envelope:

```json
{
  "version": "risk.handoff.v1",
  "status": "COMPLETE",
  "repository_id": "my-repository",
  "revision": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "priority": {"status": "NOT_CONFIGURED", "reason": "NO_FILE_RISK_BUNDLE", "results": []},
  "removal": {"status": "NOT_CONFIGURED", "reason": "NO_REMOVAL_INPUTS", "results": []},
  "forecast": {"status": "NOT_CONFIGURED", "reason": "NO_FORECAST_SOURCE", "results": []},
  "experimental_warnings": {"status": "NOT_CONFIGURED", "reason": "NO_FILE_RISK_BUNDLE", "results": []}
}
```

`COMPLETE` means orchestration finished, **not** that every capability is available.
Read each status independently. An invalid envelope returns `INVALID_INPUT` and
does not infer. A missing/corrupt/foreign file bundle makes priority and warnings
`UNAVAILABLE` without suppressing removal or forecasting. Priority results carry
the bundle/policy identity and per-file priority/evidence. Warning results carry
separate per-file `warning` sections and model provenance; aggregate status is
AVAILABLE/PARTIAL/BLOCKED/NOT_RUN according to actual execution, not whether the
priority bundle could be read.

## Forecast source and compatibility

The narrow adapter calls the existing dev
`app/prediction-models/prediction/forecasting_mvp/persistence_flow.py:derive` in a
child interpreter. It uses the same interpreter, binds the legacy import root
only inside that child, has a 30-second timeout, and does not mutate host
`sys.path` or `sys.modules`. Existing algorithms, native targets, admission
checks and nullable components remain authoritative.

A runnable synthetic v1 source (origin must equal selected identity):

```python
request["forecast_source"] = {
    "version": "persistence.observations.v1",
    "source": {"source_id": "fictional", "kind": "SYNTHETIC",
        "description": "engineering fixture", "permission": "fictional",
        "provenance": "manually authored; not a Sonar scan"},
    "horizons": {"elapsed_day": [30, 60, 90]},
    "observations": [{"observation_id": "example", "repository_id": request["repository_id"],
        "revision": request["revision"], "revision_index": 0,
        "observed_utc": "2020-01-01T00:00:00Z", "domain_id": "fictional-domain",
        "scope_id": "fictional-scope",
        "components": {"maintainability": 120, "reliability": 5, "security": 0}}],
}
response = run(request)
assert [r["prediction_minutes"] for r in response["forecast"]["results"]] == [125]*3
```

Registered v1 clocks are elapsed days `[30,60,90]` and revision steps `[3,4,12]`.
Native v2/CFamily contracts are passed through to existing validation, never
converted into per-file debt. See `persistence_flow.py`, `persistence_native.py`
and `forecasting_multilanguage/native_project.py` for those exact contracts.
All returned forecast origins must equal selected repository/revision. A source
including another repository is rejected rather than silently filtered.
Missing required debt components yield null predictions and `UNAVAILABLE`;
no missing component becomes zero. Output says `model=persistence`,
`unit=analyzer_debt_minutes`, and `current_accuracy=UNVALIDATED`.
This is an unchanged future stock baseline, not remediation labor or a learned
forecast. No calibration/accuracy claim is made.

## SATD batch contract

```python
from app.satd_removal import predict_batch
inputs = [{"row_id": "b"*64, "text": "TODO simplify this branch"}]
assert predict_batch(inputs)["status"] == "NOT_CONFIGURED"
```

Input is a list of at most 2000 exact `{row_id,text}` objects. `row_id` is a
64-lowercase-hex immutable identity; text is nonempty and at most 4 Mi characters.
Identity generation/association with a repository belongs to the caller; the
adapter cannot independently prove that supplied text came from the selected
commit. Outcomes, dates, partitions and model scores are rejected by exact
field validation. Duplicated identities are invalid. The contract preserves
NFC/casefold/whitespace normalized grouping helpers from the local source.

Injection requires a trusted fitted model object with the original
`predict(list[TextRequest])` contract and explicit JSON provenance:
`model_id`, `artifact_sha256` (64 lowercase hex), `training_data`, `admission`.
These are owner claims, not deployment permission granted by the wrapper.
The wrapper never unpickles, downloads or fits anything. The owner must separately
establish real-data training, held-out temporal performance, privacy/permissions,
dependency compatibility, artifact identity and deployment admission.

Successful result: `status=AVAILABLE`, `target=satd_comment_disappearance`,
`horizons_days=[30,60,90]`, `unit=probability`, source/fit attribution and
`predictions=[{row_id, probabilities_by_day:{"30":p30,"60":p60,"90":p90},
interval_hazards:[q1,q2,q3], status:"EXPLORATORY"}]`.
Every cumulative probability and hazard must be finite, within [0,1], and obey
`p30 <= p60 <= p90` and `p_j = 1 - product(1-q_1...q_j)`. No sorting/repair is
performed on invalid model outputs. Identity/target/unit/cardinality mismatch,
invalid values or prediction exceptions produce `UNAVAILABLE`, never fake scores.

The preserved algorithm is word TF-IDF (1–2 grams, max 20,000 features), then
three conditional logistic hazards with single-class/no-risk-set constants.
Fit labels are monotone binary event-by-30/60/90, used **only** in fit. This is
comment disappearance, which can include deletion/rewording and is not proof of
debt repayment, failure avoidance or remediation effort.

These horizons start at comment introduction. Training/admission must establish
introduction-time text and verified follow-up through the requested horizon;
blank removal dates alone do not prove survival. Do not apply the output as
residual removal risk for an already-aged comment without a separately admitted
age-conditioned contract.

Optional implementation dependencies are in `requirements-satd-removal.txt`.
`app.satd_removal.model.RemovalModel` retains the fit algorithm for compatibility;
do not train it without authorization. The only fit performed in verification
is a tiny in-memory fictional test, never serialized or published.

## Integration and publication

This feature runs standalone on dev. It adds no #301 orchestration/preprocessing
files, does not change that PR, and does not require it. After #301 merges, its
caller can use `app.risk.run` with explicit inputs. Avoid treating warning
scores, removal probabilities, priorities and future analyzer minutes as one
interchangeable score. Preserve versioned envelopes and per-capability status.

Publication is a separate risk-only PR targeting latest dev, handled by the
parent after review. No automatic merge is authorized. Verify the latest dev
base at publication time and state that SATD admission and Tesoro weights/license
remain unavailable/unresolved. No binary trained assets or private raw data
belong in the PR.
