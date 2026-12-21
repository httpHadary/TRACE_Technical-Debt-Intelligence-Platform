
package com.trace.analysis.api.dto;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

public record AnalysisDebtTrendView(
        long analysisId,
        String unit,
        SnapshotView currentSnapshot,
        HistoricalView historical,
        ForecastView forecasts
) {
    public record SnapshotView(
            BigDecimal value,
            Instant measuredAt,
            String revision
    ) {}

    public record HistoricalView(
            String status,
            List<HistoricalPointView> points
    ) {}

    public record HistoricalPointView(
            long analysisId,
            BigDecimal value,
            Instant measuredAt,
            String revision,
            Integer revisionIndex
    ) {}

    public record ForecastView(
            String status,
            List<ForecastPointView> points
    ) {}

    public record ForecastPointView(
            String horizonUnit,
            int horizon,
            Integer endpointRevisionIndex,
            Instant endpointUtc,
            BigDecimal predictedValue,
            BigDecimal predictedChange,
            BigDecimal intervalLower,
            BigDecimal intervalUpper,
            String status,
            String unavailableReason,
            String modelVersion
    ) {}
}
