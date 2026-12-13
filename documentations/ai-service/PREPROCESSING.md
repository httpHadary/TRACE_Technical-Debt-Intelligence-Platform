# Column preparation

Call `app.preprocessing.prepare(row, profile=...)` or `prepare_batch(rows)`.
No pandas, fitting, learned encoders, imputation, scans or labels are involved.
Every result is JSON compatible, ordered by the profile, and carries versioned
profile identity, a canonical profile SHA-256, a feature SHA-256, alias audit,
excluded column names, missing column names and structured errors. Private
excluded values are not returned or hashed. Inputs and profiles are read-only.

The default profile `trace-mvp-origin` version `1` maps:

| Ordered feature | Accepted additional names |
|---|---|
| ncloc | ncloc_t0 |
| complexity | complexity_t0 |
| cognitive_complexity | cognitive_complexity_t0 |
| maintainability_minutes | sqale_index, sqale_index_t0 |
| reliability_minutes | bug_remediation_effort_t0 |
| security_minutes | vulnerability_remediation_effort_t0 |
| commits | commits_t0 |
| churn | churn_t0 |

SQALE maintainability is not total principal. No SATD counts are mapped to minutes.
Null, absent and blank fields stay null. Numeric strings are converted; booleans,
nonfinite and negative default measurements are invalid. Multiple aliases must
agree, including missingness; null plus a measured alias is a conflict, not a
license to fill the unknown observation. Errors null the affected feature and
make the vector ineligible. Missing-only vectors are `INCOMPLETE`, not eligible.

Custom profiles contain exactly `id`, `version`, and a nonempty ordered `columns`
array. Each column contains exactly `name`, `aliases` (array), `nonnegative`
(boolean). Signed past slopes may explicitly set `nonnegative: false`.
Names/aliases are unique lowercase identifiers. Known target/label/future
families, including TD_3w, td_3w and `_t1` clocks, cannot be mapped. Unknown input
columns are excluded, never auto-promoted. A custom profile is an operator's
past-only mapping declaration, not proof that arbitrarily named source values
were available historically. Increase the version when changing semantics.

`prediction_eligible` is true only for complete valid vectors. The MVP has no
trained vector predictor; persistence independently validates its observation
contract. Invalid columns therefore cannot become a neural model input.
