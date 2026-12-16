package com.trace.analysis.infrastructure.persistence;

import com.trace.analysis.api.dto.AnalysisView;
import com.trace.common.exception.ConflictException;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Types;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.ZoneOffset;
import java.util.List;
import java.util.Optional;

@Repository
public class AnalysisRepository {

    private final JdbcClient jdbc;

    public AnalysisRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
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
                        ORDER BY stage_execution_id
                        """)
                .param("id", analysisId)
                .query((rs, n) -> new AnalysisView.StageView(
                        rs.getString("stage"), rs.getInt("attempt_number"), rs.getString("status"),
                        instant(rs, "started_at"), instant(rs, "finished_at"), rs.getString("error_message")))
                .list();
        return analysis.map(a -> a.withStages(stages));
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
}
