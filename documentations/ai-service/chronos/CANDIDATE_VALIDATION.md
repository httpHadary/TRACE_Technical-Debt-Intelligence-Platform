# Chronos-2 candidate validation

## Later-revision backtest

Commons Validator and Commons Digester each contributed 132 newly scanned Java source revisions after the Technical Debt Dataset v2.0.1 publication cutoff. The scans used one SonarQube version and Java quality profile. Chronos-2 Small used the pinned checkpoint from the Java study and a 90-measurement context. Forecasts were sealed before the corresponding outcomes were joined. Each baseline was scored on the same origins and measured-revision horizons.

| Repository | Measured revisions ahead | Paired forecasts | Persistence MAE | Chronos MAE |
|---|---:|---:|---:|---:|
| Commons Validator | 10 | 33 | 10.27 | 11.02 |
| Commons Validator | 30 | 13 | 17.23 | 21.45 |
| Commons Digester | 30 | 13 | 6.69 | 17.65 |

Errors use estimated remediation minutes. Persistence also had lower RMSE than Chronos in each case. At Validator's 30-revision horizon, the recent ten-observation mean had the lowest MAE at 11.46 minutes. The forecast contexts overlap, so the 59 pairs are not independent replications.

## Historical sensitivity check

The alternate sampling grid covered 1,103 forecasts from the [Technical Debt Dataset v2.0.1](https://github.com/clowee/The-Technical-Debt-Dataset/releases/tag/2.0.1). It excluded original forecast origins and endpoints while allowing contexts to overlap the original study. The earlier Validator and Digester gains did not repeat. Hive at 30 measured revisions had 5.0% lower MAE with Chronos across 350 pairs, and RMSE rose from 19,892 to 20,939 minutes. Hive's result warrants further shadow evaluation on later measurements.

These results support keeping Java-WebSocket at 3 and 4 measured revisions as the opt-in Chronos shadow scope. Persistence continues to supply the served forecast.
