# Tesoro CodeBERT bounded evaluation (preserved upstream findings)

Source: FadyYosry77/TechDebt360-MVP at
`8806bfd35072c554d4e9b9a49ef40b46c00f1977`,
`TESORO_INFERENCE_EVALUATION.md`. **This is historical upstream evidence, not
a new run in TRACE.** No checkpoint was downloaded or loaded for this port.

## Decision

The pretrained model is **not ready to drive user-facing risk claims or
priority decisions**. Keep disabled by default, explicitly experimental and
limited to possible debt-type warnings. Sonar and Git alone drive priority.

## Upstream setup

- Checkpoint: `NamCyan/codebert-base-technical-debt-code-tesoro`
- Revision: `849dd197ba21ba88651d400af95103c5bc30e21e`
- CPU PyTorch; `transformers==4.40.2`; `javalang==0.13.0`
- 24 synthetic Java methods, parsed with the Java AST adapter
- Review set: six clean, five design-debt, five implementation-debt, five
  defect, three test-debt methods; labels declared separately before inference
- Sigmoid threshold >=0.5; zero inference failures

This is synthetic integration evidence, **not** a production corpus, real
Sonar export or representative model-quality benchmark.

| Measure | Upstream result |
| --- | ---: |
| Exact method match | 5/24 (20.8%) |
| Micro precision | 20.8% |
| Micro recall | 27.8% |
| Micro F1 | 23.8% |
| Clean methods falsely flagged | 6/6 |
| Defect examples detected as DEFECT | 0/5 |
| Test examples detected as TEST | 0/3 |

All clean examples received DESIGN warnings (usually 0.65–0.98). Off-by-one,
null dereference, resource leak, always-false condition and wrong-sign examples
were mostly labelled DESIGN, not DEFECT. Missing unit/boundary/regression-test
examples were labelled DESIGN, IMPLEMENTATION or none, not TEST. Some
implementation examples were recognized, but category distinctions were
inconsistent.

## Semantic mapping risk

Tesoro `data/README.md` documents the four-vector order
`DESIGN, IMPLEMENTATION, DEFECT, TEST`; its multilabel training path uses
sigmoid/BCE-style handling. The checkpoint exposes generic LABEL_0–LABEL_3,
not independently provable semantic metadata. A separate single-label training
map (`DESIGN, DEFECT, DOCUMENTATION, TEST, IMPLEMENTATION, ...`) must not be
applied to the four-output checkpoint. Repository/data attribution is retained
as mapping provenance, **not** proof of training-path identity.

## Remaining blockers

1. The model card declares no checkpoint license. The Tesoro repository's MIT
   license does not establish permission for production use/redistribution of
   Hugging Face weights.
2. The tiny fixture cannot establish calibration, domain performance or a
   validated decision threshold.
3. Java-only scope: Python, JS and TS remain UNSUPPORTED.

This is an optional integration, not an AI-validation claim. See
[FILE_RISK_EXPLORER.md](FILE_RISK_EXPLORER.md) for the offline-only local-asset
boundary; do not follow historical implicit-download instructions.
