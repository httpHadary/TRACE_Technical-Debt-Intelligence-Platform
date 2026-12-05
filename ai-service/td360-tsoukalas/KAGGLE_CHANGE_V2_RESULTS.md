# Tsoukalas change-v2: Kaggle result summary

**Run:** `tsoukalas-change-v2-development`<br>
**Status in returned artifacts:** `COMPLETE_EXPOSED_DEVELOPMENT_STUDY`<br>
**Evidence type:** historical Kaggle-returned artifacts inspected locally; this documentation task did not rerun the study.

## Result

The validation-selected strategy had higher repository-macro MAE than persistence at all three registered horizons. Positive skill favors the selected model; negative skill favors persistence.

| Horizon | Final examples | Projects | Validation-selected strategy MAE (minutes) | Persistence MAE (minutes) | Skill vs persistence | Normalized skill |
|---|---:|---:|---:|---:|---:|---:|
| 4 weeks / 28 days | 186 | 14 | 2,137.830 | 795.849 | −168.62% | −165.85% |
| 8 weeks / 56 days | 124 | 11 | 720.514 | 529.882 | −35.98% | −33.71% |
| 13 weeks / 91 days | 60 | 6 | 1,357.852 | 947.233 | −43.35% | −42.06% |

The result rows report the same final case population for the selected strategy and persistence. Selection was performed separately per project/horizon using validation data; the final evaluation was not used to choose the candidate. The returned comparison also reports negative repository-macro skill for every fixed regression configuration at each horizon. The chosen strategy therefore does not demonstrate an improvement over the baseline.

## Interval diagnostics

The validation-selected strategy used empirical absolute-residual calibration on the separate calibration block. Its intervals targeted nominal 80% coverage; this does not provide a distribution-free guarantee under temporal dependence or shift.

| Horizon | Nominal coverage | Observed coverage | Mean interval width (minutes) | Interval score | Stable final cases |
|---|---:|---:|---:|---:|---:|
| 28 days | 80% | 80.11% | 6,453.927 | 7,535.872 | 11 |
| 56 days | 80% | 71.77% | 5,606.188 | 6,979.972 | 0 |
| 91 days | 80% | 75.00% | 8,662.018 | 11,350.230 | 0 |

No unchanged-case conclusion is available at 56 or 91 days because those final groups have no stable cases. The interval widths are large relative to the target scale; coverage alone should not be read as useful uncertainty.

## Study and model details

- **Target:** future total principal in estimated remediation minutes, defined as `sqale_index + reliability_remediation_effort + security_remediation_effort`. This is analyzer-estimated outstanding stock, not actual developer labor, debt repayment, or introduction/removal flow.
- **Forecast form:** regressors predict signed change; the predicted future stock is reconstructed as `max(0, current_stock + predicted_delta)`.
- **Comparison:** persistence plus 12 fixed regression configurations: Ridge and conditional-median regression on history-only, quality-only, or combined panels, with expanding or recent-52-week training windows. The validation-selected policy chooses by project/horizon using validation MAE.
- **Features:** observed debt history and selected past Sonar quality metrics. Ca, activity histories, and gross-flow labels were unavailable and were not fabricated.
- **Data shape:** 15 published project CSVs (1,918 rows); 14 regular weekly projects used in the weekly study. Irregular Commons IO was excluded. These are project snapshots, not independent projects for each row.
- **Exposure:** all final endpoints were already exposed in the earlier v1 study; independent confirmatory cases = 0. This is development evidence, not unseen-project validation.

## Local artifact checks

The returned result ZIP's CRC passed, and all 28 SHA-256 entries in its artifact manifest matched. The output records a complete study, zero fit failures, and a successful bounded worker. The reported final comparison was internally checked against the `comparison.csv`: selected-strategy skill recomputes as `1 − selected_MAE / persistence_MAE` at all three horizons, with complete matched populations.

Recorded Kaggle runtime was Python 3.13.15, NumPy 2.1.3, SciPy 1.16.3, and scikit-learn 1.6.1. Worker wall time was about 12.61 seconds and peak RSS about 219.5 MB. These are run-specific measurements, not service capacity guarantees.

The returned archive's SHA-256 is `5e35d1d44c86871a5fe624cd56e036d01f9887e8c06a2c4e52a65d22d92c5256`. No model pickle, per-project score table, raw prediction/request file, or source data was loaded or copied into this repository.

## Data and engineering notes

The upstream source is the [Tsoukalas et al. replication dataset](https://zenodo.org/records/4534110), associated with [the paper](https://doi.org/10.1016/j.jss.2020.110777). Its record declares [CC BY-NC-ND 2.0](https://creativecommons.org/licenses/by-nc-nd/2.0/legalcode.en). The local run review records user/operator approval for the named private Kaggle use; external permission was not independently verified. It does not authorize public distribution of the input dataset, fitted models, or private run payloads. This folder contains aggregate research findings only and is not a substitute for a rights-holder review.

For any future data pipeline, retain project ID, snapshot date, actual measurement identity when available, the three component values, target units, and provenance/status. Do not impute absent components as zero, create artificial weekly rows, treat commit dates as scan timestamps, or label 28/56/91-day endpoints as exact 30/60/90-day forecasts. The current study has incomplete verification of Git revisions, scan clocks, operational availability, and analyzer-domain consistency; record those gaps rather than assuming them away.

## Interpretation

This run does not support promoting the tested regression strategy over persistence. Keep persistence as the measured reference, preserve the unfavorable result, and do not infer production usefulness from this exposed, limited cohort. Any new evaluation needs a separately frozen protocol and evidence covering its own data-use scope.
