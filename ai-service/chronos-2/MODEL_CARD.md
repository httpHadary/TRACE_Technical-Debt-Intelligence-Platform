# Chronos-2 model card

## Model identity

| Field | Value |
|---|---|
| Upstream model | `amazon/chronos-2` |
| Checkpoint revision used in the historical records | `29ec3766d36d6f73f0696f85560a422f50e8498c` |
| Model family | Chronos-2, encoder-only time-series foundation model |
| Parameter count | 120 million |
| Model-card license | Apache-2.0 |
| Historical inference package | `chronos-forecasting==2.3.2` |
| Historical point forecast | Native q50; non-negative clipping was applied for the debt-stock experiments |
| Historical interval endpoints | Native q10/q90; not calibrated |

The checkpoint and runtime must be pinned independently in any new run. The versions above describe prior experiments; they are not a production lockfile or a statement that an inference service has been deployed.

## Capabilities and limits

The upstream model card describes zero-shot univariate, multivariate, and covariate-informed forecasting, with quantile outputs. It reports a maximum context length of 8,192 steps and a maximum prediction length of 1,024 steps. It supports CPU and GPU inference. These are model-card limits, not validated TRACE service limits or a guarantee of useful performance for technical-debt measurements.

Chronos produces forecasts in **steps**. A step only means a day, week, or month if the input data contract establishes that cadence. Irregular commit or scan histories must not be interpolated or presented as exact calendar-horizon forecasts without an independently supported time-series construction and evaluation.

## Upstream references

- [Hugging Face model card](https://huggingface.co/amazon/chronos-2)
- [Pinned checkpoint revision](https://huggingface.co/amazon/chronos-2/tree/29ec3766d36d6f73f0696f85560a422f50e8498c)
- [Chronos Forecasting source](https://github.com/amazon-science/chronos-forecasting)
- [Chronos-2 technical report](https://arxiv.org/abs/2510.15821)

Check the model card, checkpoint files, package dependencies, and applicable licenses again when changing the checkpoint or runtime. A model license does not grant rights to the input dataset.

## Evidence from this project

The project-specific evidence is negative on full-population point-error improvement over persistence in both historical studies documented here. Scenario-specific gains occurred, but neither study supports an across-the-board accuracy or uncertainty-calibration claim. See the [E2 results](E2_TOTAL_PRINCIPAL_RESULTS.md) and [maintainability-only results](MAINTAINABILITY_RESULTS.md).
