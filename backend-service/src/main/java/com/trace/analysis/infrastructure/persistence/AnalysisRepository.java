package com.trace.analysis.infrastructure.persistence;

import com.trace.analysis.api.dto.*;
import com.trace.common.exception.ConflictException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;
import tools.jackson.databind.json.JsonMapper;

import java.math.BigDecimal;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Optional;
import java.util.Map;

@Repository
public class AnalysisRepository {

    private final JdbcClient jdbc;
    private final JsonMapper jsonMapper;

    public AnalysisRepository(JdbcClient jdbc, JsonMapper jsonMapper) {
        this.jdbc = jdbc;
        this.jsonMapper = jsonMapper;
    }

    /**
     * Inserts the QUEUED analysis and its PENDING stage rows in one transaction. With an idempotency key,
     * a repeated identical request returns the original analysis id; the same key with a different
     * repository, branch or commit is rejected with a ConflictException (409).
     */
    @Transactional
    public long create(long userId, long repositoryId, String branch, String commitSha,
                       Instant commitDate, String idempotencyKey) {

        Optional<Long> inserted = jdbc.sql("""
                        INSERT INTO analyses (repository_id, requested_by, branch, commit_sha, commit_date, idempotency_key)
                        VALUES (:repositoryId, :userId, :branch, :sha, :commitDate, :key)
                        ON CONFLICT (requested_by, idempotency_key) DO NOTHING
                        RETURNING analysis_id
                        """)
                .param("repositoryId", repositoryId)
                .param("userId", userId)
                .param("branch", branch)
                .param("sha", commitSha)
                .param("commitDate", offset(commitDate), Types.TIMESTAMP_WITH_TIMEZONE)
                .param("key", idempotencyKey, Types.VARCHAR)
                .query(Long.class)
                .optional();

        if (inserted.isEmpty()) {
            return jdbc.sql("""
                            SELECT analysis_id, repository_id, branch, commit_sha
                            FROM analyses WHERE requested_by = :userId AND idempotency_key = :key
                            """)
                    .param("userId", userId)
                    .param("key", idempotencyKey)
                    .query((rs, n) -> {
                        boolean same = rs.getLong("repository_id") == repositoryId
                                && rs.getString("branch").equals(branch)
                                && rs.getString("commit_sha").equalsIgnoreCase(commitSha);
                        if (!same) {
                            throw new ConflictException(
                                    "This Idempotency-Key was already used for a different repository, branch or commit.");
                        }
                        return rs.getLong("analysis_id");
                    })
                    .single();
        }

        jdbc.sql("""
                        INSERT INTO analysis_stages (analysis_id, stage)
                        SELECT :id, s FROM unnest(enum_range(NULL::enum_analysis_stages)) AS s
                        """)
                .param("id", inserted.get())
                .update();
        return inserted.get();
    }

    public Optional<AnalysisView> findById(long analysisId, long userId) {
        Optional<AnalysisView> analysis = jdbc.sql("""
                        SELECT a.analysis_id, r.full_name, a.branch, a.commit_sha, a.commit_date,
                               a.status::text AS status, a.current_stage::text AS current_stage,
                               a.error_message, a.created_at, a.started_at, a.finished_at
                        FROM analyses a
                        JOIN repositories r ON r.repository_id = a.repository_id
                        WHERE a.analysis_id = :id AND a.requested_by = :userId
                        """)
                .param("id", analysisId)
                .param("userId", userId)
                .query((rs, n) -> new AnalysisView(
                        rs.getLong("analysis_id"), rs.getString("full_name"), rs.getString("branch"),
                        rs.getString("commit_sha"), instant(rs, "commit_date"), rs.getString("status"),
                        rs.getString("current_stage"), rs.getString("error_message"),
                        instant(rs, "created_at"), instant(rs, "started_at"), instant(rs, "finished_at"),
                        List.of()))
                .optional();
        if (analysis.isEmpty()) return analysis;

        List<AnalysisView.StageView> stages = jdbc.sql("""
                        SELECT stage::text AS stage, attempt_number, status::text AS status,
                               started_at, finished_at, error_message
                        FROM analysis_stages
                        WHERE analysis_id = :id
                        ORDER BY stage
                        """)
                .param("id", analysisId)
                .query((rs, n) -> new AnalysisView.StageView(
                        rs.getString("stage"), rs.getInt("attempt_number"), rs.getString("status"),
                        instant(rs, "started_at"), instant(rs, "finished_at"), rs.getString("error_message")))
                .list();
        return analysis.map(a -> a.withStages(stages));
    }

    public AnalysisListView findAllByUser(long userId, int page, int size) {
        long totalElements = jdbc.sql("""
                    SELECT COUNT(*)
                    FROM analyses
                    WHERE requested_by = :userId
                    """)
                .param("userId", userId)
                .query(Long.class)
                .single();

        List<AnalysisView> items = jdbc.sql("""
                    SELECT a.analysis_id, r.full_name, a.branch, a.commit_sha,
                           a.commit_date, a.status::text AS status,
                           a.current_stage::text AS current_stage,
                           a.error_message, a.created_at, a.started_at, a.finished_at
                    FROM analyses a
                    JOIN repositories r ON r.repository_id = a.repository_id
                    WHERE a.requested_by = :userId
                    ORDER BY a.created_at DESC, a.analysis_id DESC
                    LIMIT :size OFFSET :offset
                    """)
                .param("userId", userId)
                .param("size", size)
                .param("offset", (long) page * size)
                .query((rs, rowNum) -> new AnalysisView(
                        rs.getLong("analysis_id"),
                        rs.getString("full_name"),
                        rs.getString("branch"),
                        rs.getString("commit_sha"),
                        instant(rs, "commit_date"),
                        rs.getString("status"),
                        rs.getString("current_stage"),
                        rs.getString("error_message"),
                        instant(rs, "created_at"),
                        instant(rs, "started_at"),
                        instant(rs, "finished_at"),
                        List.of()
                ))
                .list();

        int totalPages = (int) Math.ceil((double) totalElements / size);

        return new AnalysisListView(
                page, size, totalElements, totalPages, items
        );
    }

    private static OffsetDateTime offset(Instant i) {
        return i == null ? null : OffsetDateTime.ofInstant(i, ZoneOffset.UTC);
    }

    private static Instant instant(ResultSet rs, String column) throws SQLException {
        OffsetDateTime o = rs.getObject(column, OffsetDateTime.class);
        return o == null ? null : o.toInstant();
    }

    /** Marks a not-yet-finished analysis as FAILED (used by the pipeline, e.g. when the GitHub token was revoked). */
    public boolean markFailed(long analysisId, String errorMessage) {
        return jdbc.sql("""
                        UPDATE analyses
                        SET status = 'FAILED', error_message = :message, finished_at = now()
                        WHERE analysis_id = :id AND status IN ('QUEUED', 'RUNNING')
                        """)
                .param("id", analysisId)
                .param("message", errorMessage)
                .update() == 1;
    }

    public Optional<AnalysisResultView> findResult(long analysisId, long userId) {
        Optional<AnalysisView> analysis = findById(analysisId, userId);

        if (analysis.isEmpty()) {
            return Optional.empty();
        }

        return jdbc.sql("""
                    SELECT schema_version, assessment_status, result::text AS result,
                           created_at, updated_at
                    FROM analysis_final_assessments
                    WHERE analysis_id = :id
                    """)
                .param("id", analysisId)
                .query((rs, n) -> {
                    try {
                        return new AnalysisResultView(
                                analysis.get(),
                                rs.getString("schema_version"),
                                rs.getString("assessment_status"),
                                jsonMapper.readTree(rs.getString("result")),
                                instant(rs, "created_at"),
                                instant(rs, "updated_at")
                        );
                    } catch (tools.jackson.core.JacksonException ex) {
                        throw new IllegalStateException(
                                "Could not parse the persisted final assessment.", ex);
                    }
                })
                .optional();
    }

    public AnalysisFilesView findFiles(
            long analysisId,
            long userId,
            int page,
            int size,
            String sort
    ) {
        String orderBy = switch (sort) {
            case "priority" ->
                    "CASE r.priority_level " +
                            "WHEN 'High' THEN 1 " +
                            "WHEN 'Medium' THEN 2 " +
                            "WHEN 'Low' THEN 3 " +
                            "ELSE 4 END, f.path ASC";

            case "remediation" ->
                    "i.adjusted_remediation_minutes DESC NULLS LAST, f.path ASC";

            case "path" ->
                    "f.path ASC";

            default ->
                    throw new IllegalArgumentException("Unsupported file sort: " + sort);
        };

        long totalElements = jdbc.sql("""
                    SELECT COUNT(*)
                    FROM analyses a
                    JOIN analysis_files f ON f.analysis_id = a.analysis_id
                    WHERE a.analysis_id = :id
                      AND a.requested_by = :userId
                    """)
                .param("id", analysisId)
                .param("userId", userId)
                .query(Long.class)
                .single();

        String sql = """
            SELECT
                f.file_id,
                f.path,
                f.file_name,
                COALESCE(f.language, r.result->>'language') AS language,

                r.priority_level,
                r.priority_status,
                r.evidence_status,
                r.model_status,
                r.result #>> '{priority,reason}' AS priority_reason,

                i.risk_score,
                i.risk_level,
                i.priority_score,
                i.priority_rank,
                i.model_version,
                i.base_remediation_minutes,
                i.adjusted_remediation_minutes,
                i.scc_id,
                i.scc_size,

                g.commits_90d,
                g.lines_added,
                g.lines_deleted,
                g.code_churn,
                g.contributors_count,

                s.bugs,
                s.vulnerabilities,
                s.code_smells,
                s.violations,
                s.sqale_index,
                s.ncloc,
                s.complexity,
                s.cognitive_complexity,
                s.duplicated_lines_density,

                arch.incoming_dependencies,
                arch.outgoing_dependencies

            FROM analyses a
            JOIN analysis_files f
                ON f.analysis_id = a.analysis_id

            LEFT JOIN analysis_file_risk r
                ON r.analysis_id = f.analysis_id
               AND r.analysis_file_id = f.file_id

            LEFT JOIN detailed_file_insights i
                ON i.analysis_id = f.analysis_id
               AND i.analysis_file_id = f.file_id

            LEFT JOIN file_git_metrics g
                ON g.analysis_file_id = f.file_id

            LEFT JOIN file_sonar_metrics s
                ON s.analysis_file_id = f.file_id

            LEFT JOIN file_architecture_metrics arch
                ON arch.analysis_file_id = f.file_id

            WHERE a.analysis_id = :id
              AND a.requested_by = :userId

            ORDER BY %s, f.file_id ASC
            LIMIT :size OFFSET :offset
            """.formatted(orderBy);

        List<AnalysisFilesView.FileView> items = jdbc.sql(sql)
                .param("id", analysisId)
                .param("userId", userId)
                .param("size", size)
                .param("offset", (long) page * size)
                .query((rs, rowNum) -> new AnalysisFilesView.FileView(
                        rs.getLong("file_id"),
                        rs.getString("path"),
                        rs.getString("file_name"),
                        rs.getString("language"),

                        new AnalysisFilesView.RiskView(
                                rs.getString("priority_level"),
                                rs.getString("priority_status"),
                                rs.getString("evidence_status"),
                                rs.getString("model_status"),
                                decimal(rs, "risk_score"),
                                rs.getString("risk_level"),
                                decimal(rs, "priority_score"),
                                nullableInt(rs, "priority_rank"),
                                rs.getString("model_version"),
                                rs.getString("priority_reason")
                        ),

                        new AnalysisFilesView.RemediationView(
                                decimal(rs, "base_remediation_minutes"),
                                decimal(rs, "adjusted_remediation_minutes")
                        ),

                        new AnalysisFilesView.MetricsView(
                                new AnalysisFilesView.GitView(
                                        nullableInt(rs, "commits_90d"),
                                        nullableLong(rs, "lines_added"),
                                        nullableLong(rs, "lines_deleted"),
                                        nullableLong(rs, "code_churn"),
                                        nullableInt(rs, "contributors_count")
                                ),

                                new AnalysisFilesView.SonarView(
                                        nullableInt(rs, "bugs"),
                                        nullableInt(rs, "vulnerabilities"),
                                        nullableInt(rs, "code_smells"),
                                        nullableInt(rs, "violations"),
                                        nullableLong(rs, "sqale_index"),
                                        nullableInt(rs, "ncloc"),
                                        nullableInt(rs, "complexity"),
                                        nullableInt(rs, "cognitive_complexity"),
                                        decimal(rs, "duplicated_lines_density")
                                ),

                                new AnalysisFilesView.ArchitectureView(
                                        nullableInt(rs, "incoming_dependencies"),
                                        nullableInt(rs, "outgoing_dependencies"),
                                        nullableLong(rs, "scc_id"),
                                        nullableInt(rs, "scc_size")
                                )
                        )
                ))
                .list();

        int totalPages = (int) Math.ceil((double) totalElements / size);

        return new AnalysisFilesView(
                analysisId, page, size, totalElements, totalPages, sort,
                withFileForecasts(analysisId, items)
        );
    }

    public Optional<AnalysisFileDetailView> findFileDetail(
            long analysisId,
            long fileId,
            long userId
    ) {
        Optional<AnalysisFileDetailView> fileResult = jdbc.sql("""
            SELECT
                f.file_id,
                f.path,
                f.file_name,
                COALESCE(f.language, r.result->>'language') AS language,

                r.priority_level,
                r.priority_status,
                r.evidence_status,
                r.model_status,
                r.result #>> '{priority,reason}' AS priority_reason,

                i.risk_score,
                i.risk_level,
                i.priority_score,
                i.priority_rank,
                i.model_version,
                i.base_remediation_minutes,
                i.adjusted_remediation_minutes,
                i.scc_id,
                i.scc_size,

                g.commit_count,
                g.lines_added,
                g.lines_deleted,
                g.code_churn,
                g.contributors_count,
                g.window_days,
                g.commits_21d,
                g.commits_30d,
                g.commits_90d,
                g.commits_180d,
                g.lines_churned_21d,
                g.lines_churned_30d,
                g.lines_churned_90d,
                g.lines_churned_180d,
                g.churn_slope_21d,
                g.churn_slope_30d,
                g.churn_slope_90d,
                g.churn_slope_180d,
                g.commit_acceleration,
                g.churn_acceleration,
                g.commit_burstiness_180d,
                g.churn_burstiness_180d,
                g.knowledge_fragmentation_180d,
                g.major_author_commits,

                s.bugs,
                s.vulnerabilities,
                s.code_smells,
                s.violations,
                s.blocker_violations,
                s.critical_violations,
                s.major_violations,
                s.minor_violations,
                s.info_violations,
                s.sqale_index,
                s.reliability_remediation_effort,
                s.security_remediation_effort,
                s.total_principal,
                s.td_density,
                s.sqale_debt_ratio,
                s.sqale_rating,
                s.reliability_rating,
                s.security_rating,
                s.ncloc,
                s.lines,
                s.comment_lines,
                s.comment_lines_density,
                s.complexity,
                s.cognitive_complexity,
                s.duplicated_blocks,
                s.duplicated_lines,
                s.duplicated_lines_density,
                s.classes,
                s.functions,
                s.statements,

                arch.incoming_dependencies,
                arch.outgoing_dependencies

            FROM analyses a
            JOIN analysis_files f
                ON f.analysis_id = a.analysis_id

            LEFT JOIN analysis_file_risk r
                ON r.analysis_id = f.analysis_id
               AND r.analysis_file_id = f.file_id

            LEFT JOIN detailed_file_insights i
                ON i.analysis_id = f.analysis_id
               AND i.analysis_file_id = f.file_id

            LEFT JOIN file_git_metrics g
                ON g.analysis_file_id = f.file_id

            LEFT JOIN file_sonar_metrics s
                ON s.analysis_file_id = f.file_id

            LEFT JOIN file_architecture_metrics arch
                ON arch.analysis_file_id = f.file_id

            WHERE a.analysis_id = :analysisId
              AND a.requested_by = :userId
              AND f.file_id = :fileId
            """)
                .param("analysisId", analysisId)
                .param("fileId", fileId)
                .param("userId", userId)
                .query((rs, rowNum) -> {
                    AnalysisFilesView.FileView file = new AnalysisFilesView.FileView(
                            rs.getLong("file_id"),
                            rs.getString("path"),
                            rs.getString("file_name"),
                            rs.getString("language"),

                            new AnalysisFilesView.RiskView(
                                    rs.getString("priority_level"),
                                    rs.getString("priority_status"),
                                    rs.getString("evidence_status"),
                                    rs.getString("model_status"),
                                    decimal(rs, "risk_score"),
                                    rs.getString("risk_level"),
                                    decimal(rs, "priority_score"),
                                    nullableInt(rs, "priority_rank"),
                                    rs.getString("model_version"),
                                    rs.getString("priority_reason")
                            ),

                            new AnalysisFilesView.RemediationView(
                                    decimal(rs, "base_remediation_minutes"),
                                    decimal(rs, "adjusted_remediation_minutes")
                            ),

                            new AnalysisFilesView.MetricsView(
                                    new AnalysisFilesView.GitView(
                                            nullableInt(rs, "commits_90d"),
                                            nullableLong(rs, "lines_added"),
                                            nullableLong(rs, "lines_deleted"),
                                            nullableLong(rs, "code_churn"),
                                            nullableInt(rs, "contributors_count")
                                    ),
                                    new AnalysisFilesView.SonarView(
                                            nullableInt(rs, "bugs"),
                                            nullableInt(rs, "vulnerabilities"),
                                            nullableInt(rs, "code_smells"),
                                            nullableInt(rs, "violations"),
                                            nullableLong(rs, "sqale_index"),
                                            nullableInt(rs, "ncloc"),
                                            nullableInt(rs, "complexity"),
                                            nullableInt(rs, "cognitive_complexity"),
                                            decimal(rs, "duplicated_lines_density")
                                    ),
                                    new AnalysisFilesView.ArchitectureView(
                                            nullableInt(rs, "incoming_dependencies"),
                                            nullableInt(rs, "outgoing_dependencies"),
                                            nullableLong(rs, "scc_id"),
                                            nullableInt(rs, "scc_size")
                                    )
                            )
                    );

                    AnalysisFileDetailView.GitDetailView git =
                            new AnalysisFileDetailView.GitDetailView(
                                    nullableInt(rs, "commit_count"),
                                    nullableLong(rs, "lines_added"),
                                    nullableLong(rs, "lines_deleted"),
                                    nullableLong(rs, "code_churn"),
                                    nullableInt(rs, "contributors_count"),
                                    nullableInt(rs, "window_days"),
                                    nullableInt(rs, "commits_21d"),
                                    nullableInt(rs, "commits_30d"),
                                    nullableInt(rs, "commits_90d"),
                                    nullableInt(rs, "commits_180d"),
                                    nullableLong(rs, "lines_churned_21d"),
                                    nullableLong(rs, "lines_churned_30d"),
                                    nullableLong(rs, "lines_churned_90d"),
                                    nullableLong(rs, "lines_churned_180d"),
                                    decimal(rs, "churn_slope_21d"),
                                    decimal(rs, "churn_slope_30d"),
                                    decimal(rs, "churn_slope_90d"),
                                    decimal(rs, "churn_slope_180d"),
                                    decimal(rs, "commit_acceleration"),
                                    decimal(rs, "churn_acceleration"),
                                    decimal(rs, "commit_burstiness_180d"),
                                    decimal(rs, "churn_burstiness_180d"),
                                    decimal(rs, "knowledge_fragmentation_180d"),
                                    nullableInt(rs, "major_author_commits")
                            );

                    AnalysisFileDetailView.SonarDetailView sonar =
                            new AnalysisFileDetailView.SonarDetailView(
                                    nullableInt(rs, "bugs"),
                                    nullableInt(rs, "vulnerabilities"),
                                    nullableInt(rs, "code_smells"),
                                    nullableInt(rs, "violations"),
                                    nullableInt(rs, "blocker_violations"),
                                    nullableInt(rs, "critical_violations"),
                                    nullableInt(rs, "major_violations"),
                                    nullableInt(rs, "minor_violations"),
                                    nullableInt(rs, "info_violations"),
                                    nullableLong(rs, "sqale_index"),
                                    nullableLong(rs, "reliability_remediation_effort"),
                                    nullableLong(rs, "security_remediation_effort"),
                                    nullableLong(rs, "total_principal"),
                                    decimal(rs, "td_density"),
                                    decimal(rs, "sqale_debt_ratio"),
                                    rs.getObject("sqale_rating", Short.class),
                                    rs.getObject("reliability_rating", Short.class),
                                    rs.getObject("security_rating", Short.class),
                                    nullableInt(rs, "ncloc"),
                                    nullableInt(rs, "lines"),
                                    nullableInt(rs, "comment_lines"),
                                    decimal(rs, "comment_lines_density"),
                                    nullableInt(rs, "complexity"),
                                    nullableInt(rs, "cognitive_complexity"),
                                    nullableInt(rs, "duplicated_blocks"),
                                    nullableInt(rs, "duplicated_lines"),
                                    decimal(rs, "duplicated_lines_density"),
                                    nullableInt(rs, "classes"),
                                    nullableInt(rs, "functions"),
                                    nullableInt(rs, "statements")
                            );

                    AnalysisFileDetailView.ArchitectureDetailView architecture =
                            new AnalysisFileDetailView.ArchitectureDetailView(
                                    nullableInt(rs, "incoming_dependencies"),
                                    nullableInt(rs, "outgoing_dependencies"),
                                    nullableLong(rs, "scc_id"),
                                    nullableInt(rs, "scc_size")
                            );

                    return new AnalysisFileDetailView(
                            analysisId, file, git, sonar, architecture, List.of()
                    );
                })
                .optional();

        if (fileResult.isEmpty()) {
            return Optional.empty();
        }

        List<AnalysisFileDetailView.SatdCommentView> satdComments =
                jdbc.sql("""
                    SELECT comment_id, line_start, line_end, comment_text,
                           satd_type, confidence, model_version
                    FROM satd_comments
                    WHERE analysis_id = :analysisId
                      AND analysis_file_id = :fileId
                    ORDER BY line_start NULLS LAST, comment_id
                    """)
                        .param("analysisId", analysisId)
                        .param("fileId", fileId)
                        .query((rs, rowNum) -> new AnalysisFileDetailView.SatdCommentView(
                                rs.getLong("comment_id"),
                                nullableInt(rs, "line_start"),
                                nullableInt(rs, "line_end"),
                                rs.getString("comment_text"),
                                rs.getString("satd_type"),
                                decimal(rs, "confidence"),
                                rs.getString("model_version")
                        ))
                        .list();

        AnalysisFileDetailView result = fileResult.get();

        return Optional.of(new AnalysisFileDetailView(
                result.analysisId(),
                withFileForecasts(analysisId, List.of(result.file())).get(0),
                result.gitDetails(),
                result.sonarDetails(),
                result.architectureDetails(),
                satdComments
        ));
    }


    public AnalysisDependenciesView findDependencies(long analysisId) {

        List<AnalysisDependenciesView.NodeView> nodes = jdbc.sql("""
                    SELECT
                        f.file_id,
                        f.path,
                        f.file_name,
                        f.language,
                        i.scc_id,
                        i.scc_size
                    FROM analysis_files f
                    LEFT JOIN detailed_file_insights i
                        ON i.analysis_file_id = f.file_id
                       AND i.analysis_id = f.analysis_id
                    WHERE f.analysis_id = :analysisId
                    ORDER BY f.path
                    """)
                .param("analysisId", analysisId)
                .query((rs, rowNum) -> new AnalysisDependenciesView.NodeView(
                        rs.getLong("file_id"),
                        rs.getString("path"),
                        rs.getString("file_name"),
                        rs.getString("language"),
                        nullableLong(rs, "scc_id"),
                        nullableInt(rs, "scc_size")
                ))
                .list();

        List<AnalysisDependenciesView.EdgeView> edges = jdbc.sql("""
                    SELECT
                        dependency_id,
                        from_file_id,
                        to_file_id,
                        dependency_count,
                        dependency_types,
                        weight,
                        is_cyclic_cc,
                        is_pointing_upwards,
                        source_declarations,
                        target_declarations,
                        source_kinds,
                        target_kinds
                    FROM file_dependencies
                    WHERE analysis_id = :analysisId
                    ORDER BY from_file_id, to_file_id
                    """)
                .param("analysisId", analysisId)
                .query((rs, rowNum) -> new AnalysisDependenciesView.EdgeView(
                        rs.getLong("dependency_id"),
                        rs.getLong("from_file_id"),
                        rs.getLong("to_file_id"),
                        rs.getInt("dependency_count"),
                        stringArray(rs, "dependency_types"),
                        rs.getBigDecimal("weight"),
                        rs.getObject("is_cyclic_cc", Boolean.class),
                        rs.getObject("is_pointing_upwards", Boolean.class),
                        stringArray(rs, "source_declarations"),
                        stringArray(rs, "target_declarations"),
                        stringArray(rs, "source_kinds"),
                        stringArray(rs, "target_kinds")
                ))
                .list();

        return new AnalysisDependenciesView(
                analysisId,
                nodes.size(),
                edges.size(),
                nodes,
                edges
        );
    }

    public AnalysisCommentsView findComments(
            long analysisId,
            long userId,
            int page,
            int size,
            Long fileId,
            String type
    ) {
        StringBuilder conditions = new StringBuilder("""
            WHERE a.analysis_id = :analysisId
              AND a.requested_by = :userId
            """);

        if (fileId != null) {
            conditions.append(" AND c.analysis_file_id = :fileId");
        }

        if (type != null) {
            conditions.append(" AND c.satd_type = :type");
        }

        Map<String, Object> params = new java.util.HashMap<>();
        params.put("analysisId", analysisId);
        params.put("userId", userId);

        if (fileId != null) {
            params.put("fileId", fileId);
        }

        if (type != null) {
            params.put("type", type);
        }

        String joins = """
            FROM analyses a
            JOIN satd_comments c
                ON c.analysis_id = a.analysis_id
            JOIN analysis_files f
                ON f.analysis_id = c.analysis_id
               AND f.file_id = c.analysis_file_id
            """;

        String countSql = "SELECT COUNT(*) " + joins + conditions;

        var countQuery = jdbc.sql(countSql);
        for (var entry : params.entrySet()) {
            countQuery.param(entry.getKey(), entry.getValue());
        }

        long totalElements = countQuery
                .query(Long.class)
                .single();

        String sql = """
            SELECT
                c.comment_id,
                c.analysis_file_id AS file_id,
                f.path,
                f.file_name,
                c.line_start,
                c.line_end,
                c.comment_text,
                c.satd_type,
                c.confidence,
                c.model_version
            """ + joins + conditions + "\n" + """
                    ORDER BY f.path ASC,
                             c.line_start ASC NULLS LAST,
                             c.comment_id ASC
                    LIMIT :size OFFSET :offset
                    """;

        var query = jdbc.sql(sql);

        for (var entry : params.entrySet()) {
            query.param(entry.getKey(), entry.getValue());
        }

        List<AnalysisCommentsView.CommentView> items = query
                .param("size", size)
                .param("offset", (long) page * size)
                .query((rs, rowNum) -> new AnalysisCommentsView.CommentView(
                        rs.getLong("comment_id"),
                        rs.getLong("file_id"),
                        rs.getString("path"),
                        rs.getString("file_name"),
                        nullableInt(rs, "line_start"),
                        nullableInt(rs, "line_end"),
                        rs.getString("comment_text"),
                        rs.getString("satd_type"),
                        decimal(rs, "confidence"),
                        rs.getString("model_version")
                ))
                .list();

        int totalPages = (int) Math.ceil((double) totalElements / size);

        return new AnalysisCommentsView(
                analysisId, page, size, totalElements, totalPages, items
        );
    }


    public Optional<AnalysisDebtTrendView> findDebtTrend(
            long analysisId,
            long userId
    ) {
        // Load the requested analysis and its ownership information.
        var analysis = jdbc.sql("""
            SELECT
                a.repository_id,
                a.branch,
                a.commit_sha
            FROM analyses a
            WHERE a.analysis_id = :analysisId
              AND a.requested_by = :userId
            """)
                .param("analysisId", analysisId)
                .param("userId", userId)
                .query((rs, rowNum) -> new Object[] {
                        rs.getLong("repository_id"),
                        rs.getString("branch"),
                        rs.getString("commit_sha")
                })
                .optional();

        if (analysis.isEmpty()) {
            return Optional.empty();
        }

        Object[] analysisData = analysis.get();
        long repositoryId = (long) analysisData[0];
        String branch = (String) analysisData[1];
        String commitSha = (String) analysisData[2];

        // Use the same measurement scope for the current snapshot, trend and forecast.
        var snapshot = jdbc.sql("""
            SELECT maintainability::numeric + reliability + security AS total_td_minutes,
                   recorded_at AS created_at
            FROM analysis_project_td_history
            WHERE analysis_id = :analysisId AND revision = lower(:commitSha)
            UNION ALL
            SELECT (result->'technicalDebt'->>'totalTdMinutes')::numeric AS total_td_minutes,
                   created_at
            FROM analysis_final_assessments
            WHERE analysis_id = :analysisId
              AND NOT EXISTS (SELECT 1 FROM analysis_project_td_history WHERE analysis_id = :analysisId)
            """)
                .param("analysisId", analysisId)
                .param("commitSha", commitSha)
                .query((rs, rowNum) -> new AnalysisDebtTrendView.SnapshotView(
                        rs.getBigDecimal("total_td_minutes"),
                        instant(rs, "created_at"),
                        commitSha
                ))
                .optional();

        List<AnalysisDebtTrendView.HistoricalPointView> historicalPoints =
                jdbc.sql("""
                    WITH native_history AS (
                        SELECT analysis_id, revision AS commit_sha, observed_at AS commit_date,
                               maintainability::numeric + reliability + security AS total_td_minutes,
                               revision_index
                        FROM analysis_project_td_history
                        WHERE analysis_id = :analysisId
                    ),
                    distinct_revisions AS (
                        SELECT DISTINCT ON (a.commit_sha)
                            a.analysis_id,
                            a.commit_sha,
                            a.commit_date,
                            a.created_at,
                            (
                                fa.result->'technicalDebt'->>'totalTdMinutes'
                            )::numeric AS total_td_minutes
                        FROM analyses a
                        JOIN analysis_final_assessments fa
                            ON fa.analysis_id = a.analysis_id
                        WHERE a.repository_id = :repositoryId
                          AND a.status = 'COMPLETED'
                          AND a.branch = :branch
                          AND a.commit_sha IS NOT NULL
                          AND NOT EXISTS (SELECT 1 FROM native_history)
                          AND fa.result->'technicalDebt'->>'totalTdMinutes' IS NOT NULL
                          AND a.created_at <= (
                              SELECT selected.created_at
                              FROM analyses selected
                              WHERE selected.analysis_id = :analysisId
                          )
                        ORDER BY
                            a.commit_sha,
                            a.created_at DESC,
                            a.analysis_id DESC
                    )
                    SELECT analysis_id, commit_sha, commit_date, total_td_minutes, revision_index
                    FROM native_history
                    WHERE total_td_minutes IS NOT NULL
                    UNION ALL
                    SELECT analysis_id, commit_sha, commit_date, total_td_minutes, NULL AS revision_index
                    FROM distinct_revisions
                    ORDER BY commit_date ASC NULLS LAST, analysis_id ASC
                    """)
                        .param("repositoryId", repositoryId)
                        .param("analysisId", analysisId)
                        .param("branch", branch)
                        .query((rs, rowNum) ->
                                new AnalysisDebtTrendView.HistoricalPointView(
                                        rs.getLong("analysis_id"),
                                        rs.getBigDecimal("total_td_minutes"),
                                        instant(rs, "commit_date"),
                                        rs.getString("commit_sha"),
                                        rs.getObject("revision_index", Integer.class)
                                ))
                        .list();

        // Load forecasts belonging to the requested analysis.
        List<AnalysisDebtTrendView.ForecastPointView> forecastPoints =
                jdbc.sql("""
                    SELECT
                        horizon_unit,
                        horizon,
                        endpoint_revision_index,
                        endpoint_utc,
                        predicted_td_minutes,
                        predicted_change_minutes,
                        interval_lower,
                        interval_upper,
                        forecast_status,
                        unavailable_reason,
                        model_version
                    FROM repository_td_forecasts
                    WHERE analysis_id = :analysisId
                    ORDER BY
                        CASE horizon_unit
                            WHEN 'elapsed_day' THEN 1
                            WHEN 'revision_step' THEN 2
                            ELSE 3
                        END,
                        horizon
                    """)
                        .param("analysisId", analysisId)
                        .query(this::forecastPoint)
                        .list();

        String historicalStatus = historicalPoints.size() >= 2
                ? "AVAILABLE"
                : "INSUFFICIENT_DATA";

        return Optional.of(new AnalysisDebtTrendView(
                analysisId,
                "minutes",
                snapshot.orElse(null),
                new AnalysisDebtTrendView.HistoricalView(
                        historicalStatus,
                        historicalPoints
                ),
                forecastView(forecastPoints)
        ));
    }

    private List<AnalysisFilesView.FileView> withFileForecasts(
            long analysisId, List<AnalysisFilesView.FileView> files) {
        if (files.isEmpty()) {
            return files;
        }

        Map<Long, List<AnalysisDebtTrendView.ForecastPointView>> pointsByFile = new HashMap<>();
        var points = jdbc.sql("""
                    SELECT analysis_file_id, horizon_unit, horizon, endpoint_revision_index,
                           endpoint_utc, predicted_td_minutes, predicted_change_minutes,
                           NULL::numeric AS interval_lower, NULL::numeric AS interval_upper,
                           forecast_status, unavailable_reason, ai_model_version AS model_version
                    FROM td_forecasts
                    WHERE analysis_id = :analysisId
                      AND analysis_file_id IN (:fileIds)
                      AND horizon_unit IS NOT NULL
                      AND ai_model_version = 'persistence-v1'
                    ORDER BY analysis_file_id, horizon_unit, horizon
                    """)
                .param("analysisId", analysisId)
                .param("fileIds", files.stream().map(AnalysisFilesView.FileView::fileId).toList())
                .query((rs, rowNum) -> Map.entry(rs.getLong("analysis_file_id"), forecastPoint(rs, rowNum)))
                .list();

        for (var point : points) {
            pointsByFile.computeIfAbsent(point.getKey(), ignored -> new ArrayList<>()).add(point.getValue());
        }
        return files.stream()
                .map(file -> new AnalysisFilesView.FileView(
                        file.fileId(), file.path(), file.fileName(), file.language(),
                        file.risk(), file.remediation(), file.metrics(),
                        forecastView(pointsByFile.getOrDefault(file.fileId(), List.of()))))
                .toList();
    }

    private AnalysisDebtTrendView.ForecastPointView forecastPoint(ResultSet rs, int rowNum) throws SQLException {
        return new AnalysisDebtTrendView.ForecastPointView(
                rs.getString("horizon_unit"),
                rs.getInt("horizon"),
                nullableInt(rs, "endpoint_revision_index"),
                instant(rs, "endpoint_utc"),
                rs.getBigDecimal("predicted_td_minutes"),
                rs.getBigDecimal("predicted_change_minutes"),
                rs.getBigDecimal("interval_lower"),
                rs.getBigDecimal("interval_upper"),
                rs.getString("forecast_status"),
                rs.getString("unavailable_reason"),
                rs.getString("model_version"));
    }

    private AnalysisDebtTrendView.ForecastView forecastView(
            List<AnalysisDebtTrendView.ForecastPointView> points) {
        long available = points.stream().filter(point -> "AVAILABLE".equals(point.status())).count();
        String status = available == 0 ? "UNAVAILABLE" : available == points.size() ? "AVAILABLE" : "PARTIAL";
        return new AnalysisDebtTrendView.ForecastView(status, points);
    }

    private List<String> stringArray(ResultSet rs, String column) throws SQLException {
        java.sql.Array sqlArray = rs.getArray(column);

        if (sqlArray == null) {
            return List.of();
        }

        Object[] values = (Object[]) sqlArray.getArray();

        List<String> result = new ArrayList<>(values.length);
        for (Object value : values) {
            result.add(value == null ? null : value.toString());
        }

        return result;
    }


    private static Double decimal(ResultSet rs, String column) throws SQLException {
        BigDecimal value = rs.getBigDecimal(column);
        return value == null ? null : value.doubleValue();
    }

    private static Integer nullableInt(ResultSet rs, String column) throws SQLException {
        return rs.getObject(column, Integer.class);
    }

    private static Long nullableLong(ResultSet rs, String column) throws SQLException {
        return rs.getObject(column, Long.class);
    }
}
