# TRACE Frontend Integration Guide

> ✅ marks an endpoint connected in Track B tasks 1–9. Task 10 remains pending. This is an annotated copy of the original guide.

**Audience:** TRACE frontend team\
**Backend base path:** `/api`\
**API scope covered:** Analysis creation, analysis listing/detail, final
assessment, files, dependency graph, SATD comments, and technical-debt
trend.\
**Status:** Describes the endpoints currently exposed by
`AnalysisController`. Confirm the DTO records in the backend repository
before treating any abbreviated shape below as a generated OpenAPI
contract.

------------------------------------------------------------------------

## 1. Overview

All analysis endpoints are rooted at:

``` text
/api/analyses
```

  -------------------------------------------------------------------------------------
  Method                  Endpoint                              Purpose
  ----------------------- ------------------------------------- -----------------------
  `POST`                  `/api/analyses`                       Queue an analysis for a
                                                                repository, branch, and
                                                                commit

  `GET`                   `/api/analyses`                       List the authenticated
                                                                user's analyses

  `GET`                   `/api/analyses/{id}`                  Get analysis metadata
                                                                and stage progress

  `GET`                   `/api/analyses/{id}/result`           Get the final
                                                                assessment

  `GET`                   `/api/analyses/{id}/files`            Get paginated per-file
                                                                results

  `GET`                   `/api/analyses/{id}/files/{fileId}`   Get detailed
                                                                information for one
                                                                file

  `GET`                   `/api/analyses/{id}/dependencies`     Get dependency graph
                                                                nodes and edges

  `GET`                   `/api/analyses/{id}/comments`         Get paginated SATD
                                                                comments, with filters

  `GET`                   `/api/analyses/{id}/debt-trend`       Get current debt
                                                                snapshot, historical
                                                                points, and forecasts
  -------------------------------------------------------------------------------------

The controller also relies on the application's existing GitHub OAuth
authentication configuration. These endpoints are not public endpoints.

------------------------------------------------------------------------

## 2. Authentication and HTTP conventions

### Authentication

-   Requests must be made as an authenticated user through the
    application's configured OAuth2 login/session.
-   The backend resolves the current user from the authenticated
    principal and scopes analysis access to that user.
-   An analysis belonging to another user is treated as not found.
-   The analysis creation endpoint also requires the authorized GitHub
    OAuth client named `github`, because the backend validates
    repository, branch, and commit access through GitHub.
-   If the frontend and backend are on different origins, configure the
    frontend HTTP client to send the required session
    cookies/credentials and configure backend CORS accordingly. Confirm
    the deployed CORS and cookie settings with the backend team; they
    are not defined by this controller.

Example with `fetch` when cookie-based session authentication is used:

``` javascript
const response = await fetch(`${API_BASE_URL}/api/analyses`, {
  method: "GET",
  credentials: "include",
  headers: {
    Accept: "application/json"
  }
});
```

Do not store or send the user's GitHub access token from frontend code.
The backend uses the authorized OAuth client.

### Content and response formats

-   Send JSON request bodies with `Content-Type: application/json`.
-   Request JSON responses with `Accept: application/json`.
-   Timestamps are ISO-8601 strings, generally UTC with `Z` suffix.
-   IDs are numeric in the current API DTOs.
-   Nullable numeric fields may be `null`; do not coerce them to zero.

### Common status-code expectations

  -----------------------------------------------------------------------
  Status                              Meaning / frontend behavior
  ----------------------------------- -----------------------------------
  `200 OK`                            GET request succeeded

  `202 Accepted`                      Analysis request accepted/queued;
                                      continue polling the analysis
                                      resource

  `400 Bad Request`                   Invalid request, filter, or
                                      pagination input

  `401 Unauthorized`                  User is not authenticated; redirect
                                      to or initiate login

  `404 Not Found`                     Analysis/file does not exist or is
                                      not owned by the current user

  `409 Conflict`                      Final assessment is not ready, or
                                      an idempotency key was reused with
                                      a different request

  `502 Bad Gateway`                   GitHub/AI service rejected an
                                      analysis trigger

  `503 Service Unavailable`           AI service could not be reached
                                      during submission
  -----------------------------------------------------------------------

The exact error response JSON shape depends on the application's
exception handler. Do not assume every error has the same body until the
backend error contract is confirmed. Use the HTTP status as the primary
signal.

------------------------------------------------------------------------

## 3. Create an analysis

### `POST /api/analyses` ✅

Queues an analysis for one commit on one branch.

**Headers**

``` http
Content-Type: application/json
Accept: application/json
Idempotency-Key: <optional-client-generated-key>
```

The idempotency key is optional, but recommended for safe retries.
Maximum accepted key length is 200 characters.

**Request body**

``` json
{
  "repository": "owner/repository",
  "branch": "main",
  "commitSha": "full-commit-sha"
}
```

Fields:

  Field            Required Description
  -------------- ---------- ------------------------------------------
  `repository`          Yes GitHub repository in `owner/name` format
  `branch`              Yes Selected branch
  `commitSha`           Yes Commit SHA to analyze

The backend validates the repository, branch, and commit using the
current user's GitHub authorization. It also verifies that the selected
commit belongs to the selected branch's history.

**Success**

-   Returns `202 Accepted`.
-   Response body is an `AnalysisView`.
-   `Location` response header points to `/api/analyses/{id}`.

Example request:

``` javascript
const response = await fetch(`${API_BASE_URL}/api/analyses`, {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
    "Idempotency-Key": crypto.randomUUID()
  },
  body: JSON.stringify({
    repository: "owner/repository",
    branch: "main",
    commitSha: selectedCommitSha
  })
});

if (response.status === 202) {
  const analysis = await response.json();
  // Navigate to the analysis page and poll GET /api/analyses/{id}.
}
```

**Idempotency behavior**

-   Repeating the same request with the same key returns the original
    analysis ID.
-   Reusing the same key with a different repository, branch, or commit
    returns `409 Conflict`.
-   Generate a key once per logical submission and reuse it for retries
    of that submission.

------------------------------------------------------------------------

## 4. List analyses

### `GET /api/analyses` ✅

Returns the authenticated user's analyses, newest first.

**Query parameters**

  Parameter     Default Constraints
  ----------- --------- ----------------------------------
  `page`            `0` Zero-based; must be 0 or greater
  `size`           `20` 1--100

Example:

``` http
GET /api/analyses?page=0&size=20
```

**Response shape**

``` json
{
  "page": 0,
  "size": 20,
  "totalElements": 37,
  "totalPages": 2,
  "items": [
    {
      "id": 37
    }
  ]
}
```

The `items` entries are `AnalysisView` objects. The example above
abbreviates an item; see the analysis detail section for the known
metadata fields.

List responses intentionally omit detailed stage data (`stages` is empty
in the current implementation). Use `GET /api/analyses/{id}` for stage
progress.

**Frontend behavior**

-   Use server pagination; do not assume all analyses are returned in
    one response.
-   Use `totalElements` and `totalPages` to render pagination.
-   Preserve the zero-based page index in requests.
-   Expect failed analyses to retain their status and error message.

------------------------------------------------------------------------

## 5. Get analysis metadata and stage progress

### `GET /api/analyses/{id}` ✅

Returns an `AnalysisView` for an analysis owned by the authenticated
user.

Known metadata fields returned by the repository include:

-   `id`
-   `repository`
-   `branch`
-   `commitSha`
-   `commitDate`
-   `status`
-   `currentStage`
-   `errorMessage`
-   `createdAt`
-   `startedAt`
-   `finishedAt`
-   `stages`

The stage collection contains the per-stage execution information used
to display progress. Confirm the exact nested stage DTO field names
against `AnalysisView` and its nested records in the backend source.

**Suggested UI states**

-   `QUEUED`: show that the analysis is waiting to start.
-   Running/in-progress status: show current stage and stage progress.
-   `COMPLETED`: show links/tabs for results, files, dependencies,
    comments, and debt trend.
-   `FAILED`: show `errorMessage` and provide a retry action.

Do not infer completion from a missing `currentStage`; use the analysis
`status`.

------------------------------------------------------------------------

## 6. Get the final assessment

### `GET /api/analyses/{id}/result` ✅

Returns the persisted final assessment for the selected analysis.

**Response structure**

``` json
{
  "analysis": {},
  "schemaVersion": "trace.final-assessment.v1",
  "assessmentStatus": "COMPLETE",
  "assessment": {
    "schemaVersion": "trace.final-assessment.v1",
    "identity": {},
    "scope": {},
    "coverage": {},
    "technicalDebt": {},
    "riskAndPriority": {},
    "satd": {},
    "architecture": {},
    "forecast": {},
    "limitations": []
  },
  "createdAt": "2026-12-19T14:26:53.270857Z",
  "updatedAt": "2026-12-19T14:26:53.270857Z"
}
```

The `assessment` property is JSON and its detailed schema is versioned
by `schemaVersion`. The keys above describe the verified assessment
structure; nested properties can evolve and should be interpreted using
the schema version.

**Important behavior**

-   If the analysis exists but the final assessment has not been
    persisted yet, the endpoint returns `409 Conflict`.
-   A missing or unowned analysis returns `404 Not Found`.
-   Do not treat `assessmentStatus = COMPLETE` as proof that every
    optional AI model executed.

### Current assessment interpretation caveats

For verified analysis 37:

-   Assessment status was `COMPLETE`.
-   Risk model status was `NOT_RUN` for all 173 discovered files.
-   Risk/priority interpretation was `HEURISTIC_REVIEW_PRIORITY`.
-   All 173 files were classified as `Low`.
-   Six forecasts were available, but they used `persistence-v1` and
    predicted no change.

The risk and prediction models currently generate their own data and
**do not yet consume the corresponding evidence persisted in the
database**. Until that integration is completed:

-   A heuristic priority is not a model-predicted risk score.
-   `persistence-v1` is a baseline forecast, not a learned prediction
    from persisted historical observations.
-   Show model status, interpretation, and limitations where available.
-   Do not label missing risk scores as zero or as low risk.

------------------------------------------------------------------------

## 7. Get paginated per-file results

### `GET /api/analyses/{id}/files` ✅

Returns file-level risk, remediation, and selected metrics.

**Query parameters**

  Parameter        Default Allowed values / constraints
  ----------- ------------ -----------------------------------
  `page`               `0` Zero-based; must be 0 or greater
  `size`              `20` 1--100
  `sort`        `priority` `priority`, `remediation`, `path`

Examples:

``` http
GET /api/analyses/37/files?page=0&size=20&sort=priority
GET /api/analyses/37/files?page=0&size=20&sort=remediation
GET /api/analyses/37/files?page=0&size=20&sort=path
```

**Response shape**

``` json
{
  "analysisId": 37,
  "page": 0,
  "size": 20,
  "totalElements": 173,
  "totalPages": 9,
  "sort": "priority",
  "items": [
    {
      "fileId": 2716,
      "path": "src/main/java/example/Draft.java",
      "fileName": "Draft.java",
      "language": "Java",
      "risk": {
        "priority": "Low",
        "priorityStatus": "HEURISTIC",
        "evidenceStatus": "OBSERVED",
        "modelStatus": "NOT_RUN",
        "riskScore": null,
        "riskLevel": null,
        "priorityScore": null,
        "priorityRank": null,
        "modelVersion": null,
        "reason": "Example reason"
      },
      "remediation": {
        "baseMinutes": 10.0,
        "adjustedMinutes": 12.0
      },
      "metrics": {
        "git": {
          "commits90d": 1,
          "linesAdded": 9,
          "linesDeleted": 5,
          "codeChurn": 14,
          "contributorsCount": null
        },
        "sonar": {
          "bugs": 0,
          "vulnerabilities": 0,
          "codeSmells": 2,
          "violations": 2,
          "sqaleIndex": 10,
          "ncloc": 100,
          "complexity": 5,
          "cognitiveComplexity": 3,
          "duplicatedLinesDensity": 0.0
        },
        "architecture": {
          "incomingDependencies": 2,
          "outgoingDependencies": 3,
          "sccId": null,
          "sccSize": null
        }
      }
    }
  ]
}
```

The example values are illustrative, not a guaranteed live response. The
actual field structure is the DTO contract.

**Sorting**

-   `priority`: High, then Medium, then Low, then other/unknown; ties
    are ordered by path.
-   `remediation`: adjusted remediation minutes descending, nulls last;
    ties by path.
-   `path`: path ascending.

**Frontend behavior**

-   Use `fileId` to navigate to the file-detail endpoint.
-   Use `path` as the display identity.
-   Use `risk.priority` separately from `risk.riskScore`.
-   `riskScore`, `riskLevel`, priority scores/ranks, and model metadata
    can be null when model inference has not run.
-   The current endpoint returns all discovered files, including tests
    and examples; it does not currently expose a production-only filter.
-   Some metric values may be null because the metric is unavailable or
    not applicable.

------------------------------------------------------------------------

## 8. Get detailed information for one file

### `GET /api/analyses/{id}/files/{fileId}` ✅

Returns a detailed file record, including Git, SonarQube, architecture,
and SATD information.

Example:

``` http
GET /api/analyses/37/files/2762
```

The response is an `AnalysisFileDetailView` containing:

-   `analysisId`
-   `file`: file identity and summary/risk/remediation information
-   `gitDetails`: Git history and churn details
-   `sonarDetails`: SonarQube metrics
-   `architectureDetails`: incoming/outgoing dependencies and SCC
    information
-   `satdComments`: comments detected for this file

SATD comment entries include:

-   `commentId`
-   `lineStart`
-   `lineEnd`
-   `commentText`
-   `satdType`
-   `confidence`
-   `modelVersion`

The detailed Git section includes more history fields than the file-list
summary, such as commit windows, churn windows, slopes, acceleration,
burstiness, knowledge fragmentation, and major-author commit
information. The detailed Sonar section includes issue counts,
remediation effort, ratings, LOC, complexity, duplication, and related
metrics.

**Frontend behavior**

-   Use this endpoint when a user opens a file from the file table or
    dependency graph.
-   Do not fetch file detail for every row in a large file table; use
    the paginated summary endpoint first.
-   Render SATD comments with line numbers when available.
-   Null metric values should be rendered as unavailable/not collected,
    not zero.
-   A file ID must belong to the analysis ID in the URL. A file from a
    different analysis returns Not Found.

------------------------------------------------------------------------

## 9. Get dependency graph

### `GET /api/analyses/{id}/dependencies` ✅

Returns all graph nodes and edges for an analysis.

**Response shape**

``` json
{
  "analysisId": 37,
  "totalNodes": 173,
  "totalEdges": 302,
  "nodes": [
    {
      "fileId": 2716,
      "path": "src/main/java/example/Draft.java",
      "fileName": "Draft.java",
      "language": "Java",
      "sccId": null,
      "sccSize": null
    }
  ],
  "edges": [
    {
      "dependencyId": 1,
      "sourceFileId": 2716,
      "targetFileId": 2717,
      "dependencyCount": 2,
      "dependencyTypes": ["usage", "implementation"],
      "weight": null,
      "cyclic": false,
      "pointingUpwards": false,
      "sourceDeclarations": [],
      "targetDeclarations": [],
      "sourceKinds": [],
      "targetKinds": []
    }
  ]
}
```

**Node fields**

-   `fileId`: stable identifier for joining graph nodes to
    file-list/detail records.
-   `path`, `fileName`, `language`: file metadata.
-   `sccId`, `sccSize`: strongly connected component metadata; currently
    observed as null in the tested response.

**Edge fields**

-   `sourceFileId`, `targetFileId`: node IDs; use these to build graph
    links.
-   `dependencyCount`: number of dependency references represented.
-   `dependencyTypes`: dependency categories, such as `usage`,
    `implementation`, and `inheritance`.
-   `weight`: nullable numeric weight.
-   `cyclic`, `pointingUpwards`: graph flags.
-   `sourceDeclarations`, `targetDeclarations`, `sourceKinds`,
    `targetKinds`: metadata arrays.

**Known current limitations**

-   Tested analysis 37 returned 173 nodes and 302 edges.
-   SCC fields were null for all nodes in the tested response, even
    though some edges were marked cyclic.
-   Edge `weight` was null in the tested response.
-   Some node languages were null.

Do not interpret null SCC values as proof that a node is not cyclic. Do
not treat null edge weight as zero. The graph can contain nodes without
edges.

**Frontend behavior**

-   Create graph nodes from `nodes`, not only from edge endpoints;
    isolated files must remain visible.
-   Resolve each edge's source and target using `sourceFileId` and
    `targetFileId`.
-   Use `fileId` to open the file-detail view.
-   Handle empty arrays and nullable graph metadata.

------------------------------------------------------------------------

## 10. Get SATD comments

### `GET /api/analyses/{id}/comments` ✅

Returns paginated SATD comments for an analysis.

**Query parameters**

  Parameter     Default Description
  ----------- --------- ---------------------------------------------
  `page`            `0` Zero-based page index; must be 0 or greater
  `size`           `20` Page size, 1--100
  `fileId`      omitted Optional file filter; must be positive
  `type`        omitted Optional SATD type filter

Supported `type` values:

-   `DESIGN`
-   `REQUIREMENT`
-   `DEFECT`
-   `TEST`
-   `DOCUMENTATION`

Type values are normalized to uppercase by the backend.

Examples:

``` http
GET /api/analyses/37/comments
GET /api/analyses/37/comments?type=DEFECT
GET /api/analyses/37/comments?fileId=2762
GET /api/analyses/37/comments?fileId=2762&type=DESIGN
GET /api/analyses/37/comments?page=0&size=20
```

**Response shape**

``` json
{
  "analysisId": 37,
  "page": 0,
  "size": 20,
  "totalElements": 6,
  "totalPages": 1,
  "items": [
    {
      "commentId": 43,
      "fileId": 2762,
      "path": "src/main/java/example/SSLSocketChannel2.java",
      "fileName": "SSLSocketChannel2.java",
      "lineStart": 431,
      "lineEnd": 431,
      "commentText": "Example SATD comment",
      "satdType": "DEFECT",
      "confidence": 0.9962,
      "modelVersion": "codebert-satd-multiclass-v1"
    }
  ]
}
```

Comments are ordered by file path, then line start (nulls last), then
comment ID.

**Frontend behavior**

-   Use `fileId` to navigate to or highlight the relevant file.
-   Use line numbers to position the code viewer when available.
-   Display the SATD type and confidence as classifier output, not as a
    guarantee that the comment is valid technical debt.
-   Support pagination and combined filters.
-   An unsupported type or invalid pagination input returns a client
    error.

------------------------------------------------------------------------

## 11. Get technical-debt trend

### `GET /api/analyses/{id}/debt-trend` ✅

Returns three distinct datasets:

1.  `currentSnapshot`: actual debt measurement for the selected
    analysis.
2.  `historical`: actual debt measurements from prior completed
    analyses, deduplicated by commit.
3.  `forecasts`: future projections for the selected analysis.

**Response shape**

``` json
{
  "analysisId": 37,
  "unit": "minutes",
  "currentSnapshot": {
    "value": 90.0,
    "measuredAt": "2026-12-19T14:26:53.270857Z",
    "revision": "a0e26ae5292af0c066a58b658db8217157c9bde0"
  },
  "historical": {
    "status": "INSUFFICIENT_DATA",
    "points": [
      {
        "analysisId": 37,
        "value": 90.0,
        "measuredAt": "2026-12-12T15:57:34Z",
        "revision": "a0e26ae5292af0c066a58b658db8217157c9bde0",
        "revisionIndex": null
      }
    ]
  },
  "forecasts": {
    "status": "AVAILABLE",
    "points": [
      {
        "horizonUnit": "elapsed_day",
        "horizon": 30,
        "endpointRevisionIndex": null,
        "endpointUtc": "2027-01-11T15:57:34Z",
        "predictedValue": 90,
        "predictedChange": 0,
        "intervalLower": null,
        "intervalUpper": null,
        "status": "AVAILABLE",
        "unavailableReason": null,
        "modelVersion": "persistence-v1"
      }
    ]
  }
}
```

The example is shortened to one forecast point. The verified analysis 37
response returned six points:

-   `elapsed_day`: 30, 60, 90.
-   `revision_step`: 3, 4, 12.

**Status semantics**

Historical status: - `AVAILABLE`: at least two distinct historical
points are available. - `INSUFFICIENT_DATA`: fewer than two distinct
historical points are available.

Forecast aggregate status: - `AVAILABLE`: all returned forecast points
have status `AVAILABLE`. - `PARTIAL`: some returned forecast points are
available. - `UNAVAILABLE`: no points are available, or no forecast
points exist.

Each forecast point has its own `status`.

**Important interpretation rules**

-   `unit` is currently `minutes`.
-   `currentSnapshot.value` is actual debt for the selected analysis.
-   Historical points are actual measurements, not forecasts.
-   Historical points are deduplicated by commit SHA and restricted to
    the selected repository and branch.
-   The snapshot `measuredAt` is the assessment creation time;
    historical point `measuredAt` is the commit date. They represent
    different events.
-   A single historical point can be returned with `INSUFFICIENT_DATA`;
    do not draw it as a meaningful trend line.
-   `revisionIndex` and `endpointRevisionIndex` may be null.
-   `intervalLower` and `intervalUpper` may be null; do not invent
    confidence bands.
-   The currently verified forecasts used `persistence-v1`, all
    predicted 90 minutes, and predicted zero change.
-   The risk and prediction models do not yet consume the persisted
    database evidence as their input source. Treat current persistence
    forecasts as baseline projections, not learned predictions.

**Suggested chart design**

-   Show the current snapshot as a clearly identified actual
    measurement.
-   Render historical actuals as a separate series.
-   Render forecast points as a separate future series, visually
    differentiated from actual observations.
-   If historical status is `INSUFFICIENT_DATA`, show an explanatory
    empty/insufficient-history state rather than implying a trend.
-   Only draw uncertainty bands when both interval values are present
    and meaningful.

------------------------------------------------------------------------

## 12. Recommended frontend page structure

A practical mapping from pages/components to endpoints:

  Frontend view             Endpoint(s)
  ------------------------- -----------------------------------------
  Analysis history/list     `GET /api/analyses`
  New analysis form         `POST /api/analyses`
  Analysis progress page    `GET /api/analyses/{id}`
  Overview/dashboard        `GET /api/analyses/{id}/result`
  File table                `GET /api/analyses/{id}/files`
  File detail drawer/page   `GET /api/analyses/{id}/files/{fileId}`
  Dependency graph          `GET /api/analyses/{id}/dependencies`
  SATD explorer             `GET /api/analyses/{id}/comments`
  Technical-debt trend      `GET /api/analyses/{id}/debt-trend`

The frontend can load independent result sections in parallel after the
analysis reaches `COMPLETED`. The final assessment endpoint may still
return `409` if persistence has not completed yet; handle that as a
not-ready state rather than a permanent failure.

------------------------------------------------------------------------

## 13. Suggested TypeScript types

These types are a starting point based on the current API response
contracts. Keep them aligned with the backend DTO records as those
evolve.

``` typescript
type Page<T> = {
  page: number;
  size: number;
  totalElements: number;
  totalPages: number;
  items: T[];
};

type AnalysisStatus =
  | "QUEUED"
  | "RUNNING"
  | "COMPLETED"
  | "FAILED";

type AnalysisRequest = {
  repository: string; // owner/name
  branch: string;
  commitSha: string;
};

type AnalysisListResponse = Page<AnalysisView>;

type AnalysisView = {
  id: number;
  repository: string;
  branch: string;
  commitSha: string;
  commitDate: string | null;
  status: AnalysisStatus;
  currentStage: string | null;
  errorMessage: string | null;
  createdAt: string;
  startedAt: string | null;
  finishedAt: string | null;
  stages: AnalysisStageView[];
};

type AnalysisStageView = {
  // Confirm exact field names against the backend stage DTO.
  stage: string;
  status: string;
  startedAt?: string | null;
  finishedAt?: string | null;
  errorMessage?: string | null;
};

type AnalysisFilesResponse = Page<AnalysisFileSummary> & {
  analysisId: number;
  sort: string;
};

type AnalysisFileSummary = {
  fileId: number;
  path: string;
  fileName: string;
  language: string | null;
  risk: {
    priority: string | null;
    priorityStatus: string | null;
    evidenceStatus: string | null;
    modelStatus: string | null;
    riskScore: number | null;
    riskLevel: string | null;
    priorityScore: number | null;
    priorityRank: number | null;
    modelVersion: string | null;
    reason: string | null;
  };
  remediation: {
    baseMinutes: number | null;
    adjustedMinutes: number | null;
  };
  metrics: {
    git: {
      commits90d: number | null;
      linesAdded: number | null;
      linesDeleted: number | null;
      codeChurn: number | null;
      contributorsCount: number | null;
    };
    sonar: {
      bugs: number | null;
      vulnerabilities: number | null;
      codeSmells: number | null;
      violations: number | null;
      sqaleIndex: number | null;
      ncloc: number | null;
      complexity: number | null;
      cognitiveComplexity: number | null;
      duplicatedLinesDensity: number | null;
    };
    architecture: {
      incomingDependencies: number | null;
      outgoingDependencies: number | null;
      sccId: number | null;
      sccSize: number | null;
    };
  };
};

type AnalysisCommentsResponse = Page<AnalysisComment> & {
  analysisId: number;
};

type AnalysisComment = {
  commentId: number;
  fileId: number;
  path: string;
  fileName: string;
  lineStart: number | null;
  lineEnd: number | null;
  commentText: string;
  satdType: "DESIGN" | "REQUIREMENT" | "DEFECT" | "TEST" | "DOCUMENTATION";
  confidence: number | null;
  modelVersion: string | null;
};

type AnalysisDebtTrend = {
  analysisId: number;
  unit: "minutes";
  currentSnapshot: {
    value: number | null;
    measuredAt: string | null;
    revision: string | null;
  } | null;
  historical: {
    status: "AVAILABLE" | "INSUFFICIENT_DATA";
    points: Array<{
      analysisId: number;
      value: number;
      measuredAt: string | null;
      revision: string | null;
      revisionIndex: number | null;
    }>;
  };
  forecasts: {
    status: "AVAILABLE" | "PARTIAL" | "UNAVAILABLE";
    points: Array<{
      horizonUnit: string;
      horizon: number;
      endpointRevisionIndex: number | null;
      endpointUtc: string | null;
      predictedValue: number | null;
      predictedChange: number | null;
      intervalLower: number | null;
      intervalUpper: number | null;
      status: string;
      unavailableReason: string | null;
      modelVersion: string | null;
    }>;
  };
};
```

**Type warning:** `AnalysisView`, stage DTOs, detailed file DTOs,
dependency DTOs, and final-assessment nested structures should be
generated from or checked against the actual backend DTO records. The
types above intentionally do not pretend to define every nested field.

------------------------------------------------------------------------

## 14. Frontend implementation checklist

### API client

-   [ ] Configure one `API_BASE_URL`.
-   [ ] Configure cookie/session credentials as required by deployment.
-   [ ] Centralize JSON parsing and HTTP error handling.
-   [ ] Handle `401`, `404`, `409`, `400`, `502`, and `503`.
-   [ ] Use an idempotency key for each logical analysis submission.
-   [ ] Avoid putting GitHub access tokens in frontend storage or
    requests.

### Analysis lifecycle

-   [ ] Submit repository, branch, and commit SHA.
-   [ ] Handle `202 Accepted`.
-   [ ] Navigate using the returned analysis ID.
-   [ ] Poll the analysis detail endpoint while it is queued/running.
-   [ ] Stop polling on `COMPLETED` or `FAILED`.
-   [ ] Display the failed analysis error message.
-   [ ] Fetch result sections after completion; handle result `409` as
    not ready.

### Results

-   [ ] Build overview widgets from the versioned final assessment.
-   [ ] Build the file table with server pagination and sorting.
-   [ ] Fetch detailed file data on demand.
-   [ ] Build graph nodes from all returned nodes and edges from
    source/target IDs.
-   [ ] Add SATD filtering and pagination.
-   [ ] Build debt trend with separate actual and forecast series.

### Data semantics

-   [ ] Never convert null metrics to zero.
-   [ ] Distinguish heuristic priority from model risk score.
-   [ ] Distinguish persistence forecasts from learned model
    predictions.
-   [ ] Show insufficient historical data explicitly.
-   [ ] Do not show confidence bands when interval bounds are null.
-   [ ] Display model status, evidence status, and limitations where
    relevant.
-   [ ] Treat assessment schema version as part of the contract.

------------------------------------------------------------------------

## 15. Backend follow-ups that may affect the frontend

These are known current limitations, not frontend implementation
mistakes:

1.  **Risk/prediction integration:** models currently generate their own
    data and do not yet read the persisted database evidence. Their
    outputs must not be presented as database-derived model results.
2.  **Risk model status:** analysis 37 had `NOT_RUN` for all files and
    heuristic `Low` priorities.
3.  **Forecast model:** analysis 37's forecasts used `persistence-v1`,
    predicted no change, and had null intervals.
4.  **Historical trend:** analysis 37 had only one distinct assessed
    commit and returned `INSUFFICIENT_DATA`.
5.  **Dependency graph:** SCC fields and edge weights were null in the
    tested response; some node languages were null.
6.  **Git metric consistency:** a discrepancy was observed between
    `file_git_metrics` and Git evidence embedded in `analysis_file_risk`
    for `Draft.java`.
7.  **Scope:** the file list includes discovered tests/examples as well
    as production files; no production-only filter currently exists.
8.  **Coverage semantics:** final-assessment scope and coverage counts
    use different denominators that need clearer naming/documentation.

The frontend should handle these cases defensively and avoid
manufacturing values or implying model capabilities that are not yet
integrated.

------------------------------------------------------------------------

## 16. Source-of-truth and contract maintenance

The route list in this guide is taken from the current
`AnalysisController`. The response summaries are based on the current
DTO/repository implementation and endpoint responses available during
integration.

When backend DTOs change:

-   Update this guide and frontend TypeScript types together.
-   Prefer an OpenAPI specification or generated client as the long-term
    source of truth.
-   Keep final-assessment JSON schema versioning explicit.
-   Add contract tests for response field names, nullability, and
    enum/status values.
-   Coordinate breaking changes with the frontend team before
    deployment.
