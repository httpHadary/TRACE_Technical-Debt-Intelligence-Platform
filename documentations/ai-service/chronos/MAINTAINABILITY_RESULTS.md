# Separate historical maintainability-only comparison

This is a **different** historical Chronos-2 study from the total-principal E2 results. Do not combine or pool the metrics: this study forecasts SonarQube SQALE maintainability remediation stock only, with exact 30/60/90-day endpoints, while E2 forecasts total principal across distinct measured revisions.

The report describes an exposed historical development comparison, not a newly reproduced experiment. Errors are equal-repository macro MAE in estimated remediation minutes. Negative skill means full Chronos-2 had higher MAE than persistence.

| Cohort | Horizon | Cases / repositories | Persistence MAE | Full Chronos-2 MAE | Chronos skill |
|---|---:|---:|---:|---:|---:|
| Temporal test | 30 days | 555 / 15 | 50.326 | 57.897 | −15.04% |
| Temporal test | 60 days | 555 / 15 | 98.710 | 112.733 | −14.21% |
| Temporal test | 90 days | 555 / 15 | 148.708 | 160.593 | −7.99% |
| Historical repository holdout | 30 days | 222 / 6 | 179.599 | 215.730 | −20.12% |
| Historical repository holdout | 60 days | 222 / 6 | 327.941 | 385.952 | −17.69% |
| Historical repository holdout | 90 days | 222 / 6 | 470.252 | 542.793 | −15.43% |

Persistence was also selected at all three horizons by the registered validation rule. The report found common-native comparisons also favored persistence at all horizons. Native intervals were uncalibrated and had low changed-case coverage; no uniformly reliable uncertainty claim was established.

## Interpretation

Chronos-2 did not improve over persistence on any of these six full comparisons. Results are specific to this target, population, cohort, checkpoint and evaluation design. They are not evidence that Chronos-2 can never help on another domain, nor evidence that it should be deployed for the total-principal target.

This summary is based on the historical maintainability-only results report from the research workspace. It omits illustrative individual cases and raw prediction artifacts; those were not added to this repository folder.
