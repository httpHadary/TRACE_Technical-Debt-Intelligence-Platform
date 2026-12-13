# Tesoro inference verification (historical upstream receipt)

Source: `TESORO_INFERENCE_VERIFICATION.md` in
FadyYosry77/TechDebt360-MVP at
`8806bfd35072c554d4e9b9a49ef40b46c00f1977`.
**No genuine checkpoint inference was run in this TRACE implementation.**
Local verification uses mocked neural boundaries; no weights are shipped.

Upstream reported a successful bounded CPU integration with
`NamCyan/codebert-base-technical-debt-code-tesoro`, pinned revision
`849dd197ba21ba88651d400af95103c5bc30e21e`, transformers 4.40.2, three parsed
synthetic Java methods, maximum three methods, tokenizer limit 512 and zero
inference failures. Bundle/API returned OBSERVED with source locations and
input SHA-256 identities.

| Aggregate sigmoid score | Historical value |
| --- | ---: |
| DESIGN | 0.955537 |
| IMPLEMENTATION | 0.916540 |
| DEFECT | 0.024871 |
| TEST | 0.021772 |

At 0.5 the warnings were DESIGN and IMPLEMENTATION. These are neither
calibrated probabilities, verified defects nor remediation-minute estimates.
The separate 24-method [negative evaluation](TESORO_INFERENCE_EVALUATION.md)
is why the integration must remain disabled by default and never affect priority.

The four-label order comes from
<https://github.com/NamCyan/tesoro#data-structure>, not checkpoint semantic
labels. Upstream config declared multi_label_classification with generic
LABEL_0–LABEL_3. Checkpoint licensing remains unresolved despite the research
repository's MIT license. Java-only scope is retained.

The historical source and Sonar-shaped fixture were explicitly
SYNTHETIC_NOT_SONAR_SCAN, not real scans or predictive validation. Reproduction
requires separate operator authorization, an approved local safetensors snapshot
and a compatible runtime. The port **never downloads** model/tokenizer files;
follow [current setup](FILE_RISK_EXPLORER.md#optional-experimental-tesoro), not
the old upstream download-based invocation. Local file hashes and pinned
operator revision claims are recorded without claiming independent admission.
