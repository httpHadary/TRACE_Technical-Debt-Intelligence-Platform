# AI service risk entry points

- [Four-part callable handoff, SATD input/output and forecast reuse](RISK_ENTRYPOINTS.md)
- [File Risk Explorer: setup, synthetic demo, API, priority and offline Tesoro](FILE_RISK_EXPLORER.md)
- [Exact upstream/local source mapping and source hashes](RISK_SOURCE_MAPPING.md)
- [Preserved negative Tesoro evaluation](TESORO_INFERENCE_EVALUATION.md)
- [Historical upstream Tesoro runtime receipt and its limitations](TESORO_INFERENCE_VERIFICATION.md)
- [Final software checks and remaining deployment limits](RISK_VERIFICATION.md)

Implementation lives in `ai-service/app/{file_risk,satd_removal,risk}`; tests in
`ai-service/tests/{file_risk,satd_removal,risk}`. Run commands from `ai-service/`.
No trained assets are included. Software verification is not predictive validation.
