# TRACE Backend --- Authentication, GitHub Integration, and Repository Synchronization

> **Scope:** This document describes the completed backend
> authentication and GitHub integration work, including repository
> browsing, branch and commit exploration, repository synchronization,
> persistence, security, error handling, configuration, and tests.
>
> **Implementation basis:** The current `backend-service` source tree
> supplied for this review, together with the implementation and runtime
> checks discussed during the development session. This document does
> not describe future analysis-pipeline functionality.

## 1. Overview

The backend integrates TRACE with GitHub in three connected areas:

1.  **Authentication (`auth`)** --- signs users in through GitHub
    OAuth2, establishes a server-side session, exposes the authenticated
    GitHub profile, and securely persists GitHub credentials for later
    background work.
2.  **GitHub integration (`github`)** --- calls the GitHub REST API on
    behalf of the authenticated user to retrieve repositories,
    organizations, repository details, branches, and commits.
3.  **Repository catalog and synchronization (`catalog`)** ---
    explicitly mirrors GitHub repository metadata and user access
    relationships into TRACE's PostgreSQL database.

The design separates external GitHub API access from local database
persistence:

-   GitHub browsing endpoints are read-only with respect to TRACE's
    repository catalog.
-   Repository catalog writes happen through explicit synchronization
    endpoints and the `RepositorySyncService`.
-   The `GithubService` owns GitHub API communication and response
    mapping.
-   The `RepositorySyncService` owns the transactional synchronization
    workflow.
-   The `RepositoryCatalogRepository` contains SQL persistence
    operations.

## 2. Package Structure

The relevant production packages follow a **feature-first,
layer-second** organization:

``` text
com.trace
├── auth
│   ├── api
│   │   └── AuthController.java
│   ├── application
│   │   ├── CredentialsService.java
│   │   └── UserService.java
│   ├── domain
│   │   ├── StoredCredentials.java
│   │   └── exception
│   │       └── CredentialsUnavailableException.java
│   └── infrastructure
│       ├── persistence
│       │   └── UserRepository.java
│       └── security
│           ├── SecurityConfig.java
│           ├── SpaCsrfTokenRequestHandler.java
│           ├── TokenCipher.java
│           └── oauth
│               └── LoginSuccessHandler.java
├── catalog
│   ├── api
│   │   ├── RepositorySyncController.java
│   │   └── dto
│   │       ├── SyncedRepo.java
│   │       └── SyncResult.java
│   ├── application
│   │   └── RepositorySyncService.java
│   └── infrastructure
│       └── persistence
│           └── RepositoryCatalogRepository.java
├── github
│   ├── api
│   │   ├── GithubController.java
│   │   ├── GithubExceptionHandler.java
│   │   └── dto
│   │       ├── BranchDetails.java
│   │       ├── BranchSummary.java
│   │       ├── CommitInfo.java
│   │       ├── GithubRepo.java
│   │       ├── OrgSummary.java
│   │       ├── PageResult.java
│   │       └── RepoDetails.java
│   ├── application
│   │   ├── CompleteRepositorySnapshot.java
│   │   ├── GithubInputs.java
│   │   └── GithubService.java
│   ├── domain
│   │   └── exception
│   │       └── RepositoryLimitExceededException.java
│   └── infrastructure
│       ├── client
│       │   └── dto
│       │       └── GithubApiModels.java
│       └── config
│           └── GithubClientConfig.java
└── common
    └── exception
        ├── ApiExceptionHandler.java
        ├── ConflictException.java
        ├── InvalidRequestException.java
        ├── ResourceNotFoundException.java
        └── UnprocessableRequestException.java
```

### Package responsibilities

  --------------------------------------------------------------------------
  Package                                Responsibility
  -------------------------------------- -----------------------------------
  `auth.api`                             HTTP endpoints that expose the
                                         signed-in user's account
                                         information.

  `auth.application`                     User registration/update, internal
                                         user lookup, and stored-credential
                                         use cases.

  `auth.domain`                          Credential value object and
                                         authentication-related domain
                                         exception.

  `auth.infrastructure.persistence`      SQL access for users and encrypted
                                         GitHub credentials.

  `auth.infrastructure.security`         Spring Security, CSRF, and
                                         token-encryption implementation.

  `auth.infrastructure.security.oauth`   OAuth login-success integration
                                         with Spring Security.

  `github.api`                           GitHub-backed HTTP endpoints and
                                         GitHub-specific API error
                                         translation.

  `github.api.dto`                       Response models exposed by TRACE's
                                         API.

  `github.application`                   GitHub use cases, input validation,
                                         and complete-pagination result
                                         type.

  `github.infrastructure.client.dto`     Minimal models used to deserialize
                                         GitHub REST responses.

  `github.infrastructure.config`         Configuration of the outbound
                                         GitHub HTTP client.

  `catalog.api`                          Explicit repository synchronization
                                         endpoints and their response DTOs.

  `catalog.application`                  Transactional orchestration of
                                         repository synchronization.

  `catalog.infrastructure.persistence`   SQL operations for repositories,
                                         user-repository links, and
                                         languages.

  `common.exception`                     API error handling and exception
                                         types shared across features.
  --------------------------------------------------------------------------

## 3. Authentication Flow

### 3.1 OAuth2 login

GitHub OAuth2 is configured as a Spring Security client with the
registration ID `github`.

The browser login flow is:

1.  The frontend sends the browser to `/oauth2/authorization/github`.
2.  Spring Security redirects the user to GitHub for authorization.
3.  GitHub redirects back to Spring Security's OAuth2 callback.
4.  Spring Security establishes the authenticated principal and
    authorized client.
5.  `LoginSuccessHandler` runs after successful authentication.
6.  `UserService.registerLogin(...)` creates or updates the local TRACE
    user using the GitHub profile.
7.  The handler loads the authorized GitHub client and asks
    `UserService` to persist its credentials.
8.  The browser is redirected to the configured frontend URL.

The login-success handler uses `SimpleUrlAuthenticationSuccessHandler`
with `alwaysUseDefaultTargetUrl=true`, so the successful login returns
to the configured frontend URL rather than relying on a saved request
URL.

### 3.2 Local user registration and identity

`UserService.registerLogin(OAuth2User)` reads the authenticated GitHub
principal and delegates to `UserRepository.upsertOnLogin(...)`.

The GitHub numeric user ID is the stable external identity. The local
`users` row is inserted on first login and updated on subsequent logins.

The persisted profile fields include:

-   GitHub numeric ID
-   GitHub username
-   GitHub display name
-   GitHub profile URL
-   Email
-   Avatar URL
-   Last login timestamp

The upsert refreshes profile fields and `last_login_at`. If the latest
GitHub profile does not include an email, the SQL preserves the existing
local email using `COALESCE`.

`UserService.currentUserId(...)` resolves the internal TRACE user ID
from the authenticated GitHub ID. If a session exists without a
corresponding local user row, it heals the missing row by registering
the user on demand.

### 3.3 Current-user endpoint

`GET /api/me` returns the authenticated GitHub profile from the Spring
Security `OAuth2User` principal.

The response is a `MeResponse` containing:

  Field           Description
  --------------- -----------------------------------
  `id`            GitHub numeric user ID
  `login`         GitHub username
  `name`          Display name
  `avatarUrl`     Avatar URL
  `profileUrl`    GitHub profile URL
  `type`          GitHub account type
  `email`         Public/available email
  `bio`           Profile bio
  `company`       Company
  `location`      Profile location
  `blog`          Blog or website
  `publicRepos`   Number of public repositories
  `followers`     Follower count
  `following`     Following count
  `createdAt`     GitHub account creation timestamp

The controller converts profile attributes defensively: numeric values
are converted to `Long` or `Integer`, and other values are converted to
strings. Missing attributes are represented as `null`.

### 3.4 Logout

Spring Security's logout support is enabled. The configured logout
success URL is the frontend URL. The application uses session-cookie
authentication, so logout is part of the browser session lifecycle.

## 4. Security Configuration

### 4.1 Authentication requirements

The security filter chain requires authentication for all routes except
`/error`.

Authentication entry-point behavior is intentionally different depending
on the request:

-   `/api/**` requests receive HTTP `401 Unauthorized` instead of an
    OAuth redirect.
-   Browser requests that accept HTML are redirected to
    `/oauth2/authorization/github`.
-   Other non-browser requests receive HTTP `401 Unauthorized`.

This keeps API clients from unexpectedly receiving an HTML login
redirect while preserving the browser-based OAuth flow.

### 4.2 Session-based authentication

The application uses Spring Security's authenticated principal and
OAuth2 authorized client in the server-side session. Spring Session JDBC
is enabled, and schema initialization is disabled because Flyway owns
the database schema.

Relevant configuration:

``` properties
spring.session.store-type=jdbc
spring.session.jdbc.initialize-schema=never
```

The Spring Session tables are created by the Flyway migration
`V2__create_spring_session_tables.sql`.

### 4.3 CSRF protection for the SPA

CSRF protection remains enabled.

`CookieCsrfTokenRepository.withHttpOnlyFalse()` stores the CSRF token in
the `XSRF-TOKEN` cookie so the frontend can read it. The SPA sends the
raw cookie token back in the `X-XSRF-TOKEN` request header for
state-changing requests.

`SpaCsrfTokenRequestHandler` combines Spring Security's XOR-masked
request-attribute handling with plain header-token resolution:

-   It uses the XOR handler for the request attribute.
-   It forces resolution of the deferred token so the cookie is written.
-   If the `X-XSRF-TOKEN` header is present, it resolves the raw token
    from the header.
-   Otherwise, it uses the XOR handler.

The CSRF cookie can be configured with a parent domain for
sibling-subdomain deployments.

### 4.4 CORS

CORS is configured for `/api/**`.

-   Allowed origins are explicitly configured; wildcard origins are not
    used with credentials.
-   Allowed methods: `GET`, `POST`, and `OPTIONS`.
-   Allowed headers: `Content-Type`, `Accept`, `X-XSRF-TOKEN`, and
    `Idempotency-Key`.
-   Exposed response headers: `Location` and `Retry-After`.
-   Credentials are enabled because the browser uses the session cookie.
-   Preflight cache duration is one hour.

The allowed origins are configured through `CORS_ALLOWED_ORIGINS`,
defaulting to the frontend URL.

## 5. GitHub Credential Persistence

### 5.1 Why credentials are stored

The current browser session provides an authorized GitHub client for
interactive requests. TRACE also needs a way to access a user's GitHub
repository later from background work that may not have the original
HTTP request/session.

For this purpose, the application persists the GitHub access token and,
when present, refresh token in the `github_credentials` table.

### 5.2 Encryption at rest

`TokenCipher` encrypts tokens before they are stored.

Implementation details:

-   Algorithm: AES-256-GCM.
-   Key: Base64-encoded 32-byte value supplied through
    `TRACE_TOKEN_ENCRYPTION_KEY`.
-   IV: 12 cryptographically random bytes generated for each encryption.
-   Authentication tag: 128 bits.
-   Stored binary layout: 12-byte IV followed by ciphertext and
    authentication tag.

The IV is stored alongside the ciphertext because it is required for
decryption. A fresh random IV is generated for each encryption
operation.

Application startup fails if the configured key is missing, invalid
Base64, or does not decode to exactly 32 bytes.

`StoredCredentials.toString()` is overridden to return a redacted
representation so token values are not accidentally exposed through
ordinary object logging.

### 5.3 Persistence operations

`UserRepository` handles:

-   Looking up the internal user ID by GitHub ID.
-   Upserting the user profile on login.
-   Encrypting and saving access/refresh tokens.
-   Decrypting credentials for server-side use.
-   Deleting stored credentials.

The credentials are stored as binary encrypted values. The expiry
timestamp is persisted when supplied by the OAuth authorized client.

### 5.4 Background credential access

`CredentialsService.requireAccessToken(userId)` retrieves and decrypts a
user's stored credentials.

It throws `CredentialsUnavailableException` when:

-   No credentials exist for the user.
-   The stored access token has an expiry timestamp earlier than the
    current time.

`CredentialsService.invalidate(userId)` deletes the stored credential
row. This is used when GitHub rejects the token with HTTP 401.

**Current limitation:** Refresh-token rotation/refresh is not
implemented in this service. The code explicitly treats an expired
stored token as unavailable. GitHub OAuth app tokens commonly do not
expire, but deployments using expiring credentials need a refresh flow
if required.

## 6. GitHub REST Client

### 6.1 Client configuration

`GithubClientConfig` creates a dedicated Spring `RestClient` for GitHub.

Default base URL:

``` text
https://api.github.com
```

HTTP settings:

  Setting                                        Value
  -------------------- -------------------------------
  Connect timeout                            5 seconds
  Read timeout                              30 seconds
  Accept header          `application/vnd.github+json`
  GitHub API version                      `2022-11-28`

The base URL can be overridden with `github.api.base-url`.

Each request supplies the authenticated user's access token as a Bearer
token. The client does not use a single application-wide GitHub
credential; requests are made with the current user's authorized token.

### 6.2 OAuth scopes

The configured default scope is:

``` text
read:user,read:org,repo
```

The scopes serve these purposes:

-   `read:user`: read the authenticated user's profile.
-   `read:org`: read organization membership information, including
    private memberships where GitHub permits it.
-   `repo`: access repositories available to the user, including private
    repositories covered by the user's authorization.

The scope can be overridden using `GITHUB_OAUTH_SCOPE`. If scopes are
changed, users may need to authorize the application again for the new
permissions to take effect.

## 7. GitHub Repository and Organization Exploration

### 7.1 Repository listing

`GET /api/repos`

Returns the repositories accessible to the authenticated user, including
repositories that the user:

-   Owns.
-   Collaborates on.
-   Can access through an organization.

The GitHub request uses `/user/repos` with:

-   `per_page=100`
-   `sort=updated`
-   `visibility=all`
-   `affiliation=owner,collaborator,organization_member`

GitHub's `Link` response header is used to determine whether another
page exists.

Optional owner filter:

``` text
GET /api/repos?owner={login}
```

The filter is applied to the completed repository list and matches the
repository owner's login case-insensitively.

### 7.2 Complete pagination guarantee

`GithubService.fetchAllRepos(...)` returns a
`CompleteRepositorySnapshot`, not a raw partially populated list.

This is an important correctness guarantee for synchronization. If
GitHub indicates that another page exists after the configured maximum
page count, the service throws `RepositoryLimitExceededException`
instead of returning a truncated list.

The configured maximum is:

``` properties
github.api.max-pages=50
```

At 100 repositories per page, the configured safety ceiling is 5,000
repositories. The actual operation can return fewer.

`CompleteRepositorySnapshot` defensively copies the list with
`List.copyOf(...)`.

The `Link` parser checks for `rel="next"` and supports quoted or
unquoted relation values, multiple relation tokens, and multiple `Link`
header values.

### 7.3 Organization listing

`GET /api/orgs`

Returns organizations associated with the authenticated user.

The service calls GitHub's `/user/orgs` endpoint, requests up to 100
items per page, and maps the GitHub response into `OrgSummary` values:

-   `id`
-   `login`
-   `description`
-   `avatarUrl`

The organization login can be used as the `owner` filter when listing
repositories.

### 7.4 Repository details and languages

`GET /api/repos/{owner}/{repo}`

Returns a `RepoDetails` object containing:

-   `repo`: the repository metadata.
-   `languages`: a map from language name to the number of bytes
    attributed to that language by GitHub.

The language breakdown is retrieved from GitHub's
`/repos/{owner}/{repo}/languages` endpoint.

The `GithubRepo` response model includes repository identity, URLs,
visibility/private status, fork/archive flags, primary language, topics,
stars, forks, open issues, default branch, timestamps, owner
information, and the authenticated user's repository permissions.

## 8. Branch Exploration

### 8.1 Branch list

``` text
GET /api/repos/{owner}/{repo}/branches
```

Query parameters:

  Parameter     Default Validation
  ----------- --------- ---------------------------
  `page`            `1` Must be at least 1
  `perPage`        `30` Must be between 1 and 100

The response is a `PageResult<BranchSummary>` containing:

-   `items`
-   `page`
-   `perPage`
-   `hasNext`

Each `BranchSummary` includes:

-   Branch name.
-   Whether branch protection is enabled.
-   Head commit SHA.

The `hasNext` field is derived from GitHub's response `Link` header.

GitHub may return HTTP 409 for a repository with no commits. For
branch-list requests, this is represented as an empty page rather than
an application error.

### 8.2 Branch details

``` text
GET /api/repos/{owner}/{repo}/branch?name={branch}
```

The branch name is a query parameter because branch names can contain
`/`.

`BranchDetails` contains:

-   Repository full name.
-   Branch name.
-   Branch protection status.
-   Whether it is the default branch.
-   Default branch name.
-   Head commit.
-   Ahead/behind counts relative to the default branch.
-   Up to 10 recent commits.

For the default branch itself, `aheadOfDefault` and `behindDefault` are
`null`.

For another branch, the service fetches the default branch head and
calls GitHub's compare endpoint to obtain ahead/behind counts.

### 8.3 Branch-name URL handling

Git branch names can contain slashes, so they cannot safely be treated
as a single ordinary path variable.

The service splits the branch name into path segments and builds a URI
template with one encoded variable per segment. This preserves nested
branch names while avoiding unsafe direct string concatenation into the
URL.

## 9. Commit Exploration

### 9.1 Commit list

``` text
GET /api/repos/{owner}/{repo}/commits?branch={branch}&page=1&perPage=30
```

The endpoint returns a paginated `PageResult<CommitInfo>`.

The list representation includes:

-   Commit SHA.
-   Commit message.
-   Git author name.
-   GitHub author login and avatar, when available.
-   Commit timestamp.
-   GitHub commit URL.
-   Parent commit SHAs.

The list endpoint does not populate additions, deletions, or
changed-file count; those fields are reserved for the individual commit
endpoint.

A 409 response for an empty repository is represented as an empty page.

### 9.2 Individual commit

``` text
GET /api/repos/{owner}/{repo}/commits/{sha}
```

Returns a `CommitInfo` with the commit metadata plus:

-   `additions`
-   `deletions`
-   `filesChanged`

The SHA may be abbreviated, but validation requires 7--40 hexadecimal
characters.

### 9.3 Commit ancestry comparison

The service exposes `isAncestor(token, owner, repo, baseSha, headSha)`.

It uses GitHub's compare endpoint and returns `true` when the comparison
status is:

-   `identical`: both references point to the same commit.
-   `ahead`: the head contains the base in its history.

It returns `false` for a diverged comparison. The semantics match
whether the base commit is reachable from the head branch, similar to
`git branch --contains`.

## 10. Input Validation

`GithubInputs` validates caller-supplied values before they are used to
construct GitHub API URLs.

  -----------------------------------------------------------------------
  Input                               Validation
  ----------------------------------- -----------------------------------
  Owner                               1--100 characters; letters, digits,
                                      underscore, period, and hyphen;
                                      rejects `.` and `..`.

  Repository                          Same restricted name format as
                                      owner.

  Commit SHA                          7--40 hexadecimal characters;
                                      normalized to lowercase.

  Branch                              Non-empty, at most 255 characters;
                                      rejects control characters and
                                      unsafe Git-ref patterns such as
                                      `..`, `@{`, empty path segments,
                                      `.` segments, and `.lock` suffixes.

  Page                                At least 1.

  Per-page                            Between 1 and 100.
  -----------------------------------------------------------------------

Invalid values raise the shared `InvalidRequestException`, which is
handled by the common API exception handling layer.

## 11. GitHub Error Handling and Revoked-Token Cleanup

`GithubExceptionHandler` is a GitHub-specific `@RestControllerAdvice`.
It translates upstream GitHub failures into safe RFC 9457
`ProblemDetail` responses.

It deliberately avoids returning GitHub's raw response body, exception
message, token, or stack trace. HTTP client exception messages can
include upstream response content, so the handler logs status-oriented
information rather than the raw exception message.

### 11.1 Error mapping

  ------------------------------------------------------------------------------
  GitHub/upstream condition TRACE response               Behavior
  ------------------------- ---------------------------- -----------------------
  `401 Unauthorized`        `401 Unauthorized`           Removes the current
                                                         user's GitHub
                                                         authorized client and
                                                         invalidates their
                                                         stored credentials.
                                                         Returns a
                                                         reauthorization URL.

  `403 Forbidden` without   `403 Forbidden`              Reports that GitHub
  rate-limit indicators                                  denied access.

  `403` with rate-limit     `429 Too Many Requests`      Reports rate limiting
  indicators                                             and may include
                                                         `Retry-After`.

  `429 Too Many Requests`   `429 Too Many Requests`      Reports rate limiting
                                                         and may include
                                                         `Retry-After`.

  Other GitHub `4xx`        `502 Bad Gateway`            Reports an unexpected
                                                         GitHub response.

  GitHub `5xx`              `502 Bad Gateway`            Reports GitHub
                                                         unavailability.

  Connect/read timeout      `504 Gateway Timeout`        Reports that GitHub did
                                                         not respond in time.

  Other network failure     `502 Bad Gateway`            Reports that GitHub
                                                         could not be reached.

  Repository pagination     `422 Unprocessable Entity`   Explains the configured
  ceiling exceeded                                       repository listing
                                                         limit.
  ------------------------------------------------------------------------------

### 11.2 Rate-limit detection

The handler treats a GitHub `403` as rate limiting when either:

-   `X-RateLimit-Remaining` is `0`, or
-   `Retry-After` is present.

A GitHub `429` is always treated as rate limiting.

The retry delay is taken from `Retry-After` when available. Otherwise,
it is derived from `X-RateLimit-Reset`. When a delay is available, the
handler returns it in the HTTP `Retry-After` header.

### 11.3 Unauthorized-token cleanup

A GitHub `401` triggers cleanup only for the current authenticated user
and only for the `github` OAuth registration.

The handler:

1.  Removes the current user's GitHub authorized client through
    `OAuth2AuthorizedClientRepository`.
2.  Confirms that the current authentication is a GitHub
    `OAuth2AuthenticationToken`.
3.  Reads the numeric GitHub user ID from the authenticated principal.
4.  Resolves the internal TRACE user ID.
5.  Deletes that user's encrypted stored credentials through
    `CredentialsService.invalidate(...)`.
6.  Returns a `401` problem response with:

``` json
{
  "status": 401,
  "detail": "Your GitHub connection is invalid or has been revoked. Please sign in with GitHub again.",
  "reauthorizeUrl": "/oauth2/authorization/github"
}
```

Cleanup failures are caught and logged without exposing sensitive
details or replacing the original unauthorized response.

No other GitHub status triggers this credential cleanup.

## 12. Repository Catalog and Synchronization

### 12.1 Why synchronization is separate

The GitHub endpoints provide live browsing data. The local repository
catalog is a persisted representation used by later TRACE workflows.

Keeping these responsibilities separate avoids silently mutating the
database whenever a user browses repositories.

The write path is:

``` text
RepositorySyncController
        |
        v
RepositorySyncService
        |
        v
RepositoryCatalogRepository
        |
        v
PostgreSQL
```

The synchronization service calls are transactional. The repository
persistence component contains SQL but does not own the overall
transaction.

### 12.2 Synchronize all accessible repositories

``` text
POST /api/repos/sync
```

Flow:

1.  The controller receives the authenticated GitHub principal and
    authorized GitHub client.
2.  It fetches the user's complete repository snapshot through
    `GithubService.fetchAllRepos(...)`.
3.  It resolves the internal TRACE user ID through
    `UserService.currentUserId(...)`.
4.  It calls `RepositorySyncService.syncAll(...)`.
5.  The service upserts each repository.
6.  It creates or updates the user's access link to each repository.
7.  It removes that user's links to repositories no longer present in
    the complete GitHub snapshot.
8.  It returns `SyncResult`.

The response fields are:

  -----------------------------------------------------------------------
  Field                               Meaning
  ----------------------------------- -----------------------------------
  `repositoriesSynced`                Number of repositories in the
                                      complete snapshot.

  `accessLinksRemoved`                Number of user-to-repository access
                                      links removed because they were no
                                      longer present in the snapshot.
  -----------------------------------------------------------------------

**Important consistency rule:** `syncAll` accepts a
`CompleteRepositorySnapshot`, not an arbitrary list. It must never prune
links based on a truncated repository listing. If GitHub pagination
exceeds the configured maximum, fetching fails before synchronization
starts.

This method does not fetch each repository's language breakdown. That
avoids making an additional GitHub language request for every repository
during a full synchronization.

### 12.3 Synchronize one repository

``` text
POST /api/repos/{owner}/{repo}/sync
```

Flow:

1.  The controller fetches repository details and language breakdown
    from GitHub.
2.  It resolves the current internal TRACE user ID.
3.  It calls `RepositorySyncService.syncOne(...)`.
4.  The service upserts the repository.
5.  It creates or updates the user's access link.
6.  It replaces the repository's language rows with the current language
    set.
7.  It returns `SyncedRepo`.

The response fields are:

  -----------------------------------------------------------------------
  Field                               Meaning
  ----------------------------------- -----------------------------------
  `repositoryId`                      Internal TRACE repository ID.

  `fullName`                          GitHub repository full name, such
                                      as `owner/repository`.

  `languages`                         Sorted list of language names
                                      returned by GitHub.
  -----------------------------------------------------------------------

### 12.4 Repository upsert

`RepositoryCatalogRepository.upsert(...)` writes to the `repositories`
table.

The upsert uses GitHub's repository ID as the conflict key
(`github_repository_id`). On conflict, it refreshes metadata such as:

-   Owner GitHub ID and username.
-   Owner type.
-   Repository name and full name.
-   Description.
-   HTML and clone URLs.
-   Default branch.
-   Primary language.
-   Privacy flag.
-   Synchronization timestamp.

The internal database `repository_id` is returned to the caller.

The owner type is normalized to the database enum values `Organization`
or `User`.

### 12.5 User-repository access links

`linkUser(...)` writes to `user_repositories`.

The user's GitHub `push` permission is mapped to the TRACE permission
value:

-   `read_write` when GitHub reports `permissions.push=true`.
-   `read_only` otherwise.

The `(user_id, repository_id)` conflict path updates the permission
rather than creating a duplicate link.

### 12.6 Language replacement

`replaceLanguages(...)` makes the rows in `repository_languages` match
the language set supplied by GitHub:

1.  Delete the existing language rows for the repository.
2.  Insert the newly supplied language names.

The method is called as part of the `syncOne` transaction.

### 12.7 Removing stale access links

`removeLinksExcept(...)` deletes access links for the current user when
the associated GitHub repository ID is not in the complete snapshot.

If the snapshot is empty, it deletes all repository access links for
that user.

This removes the user's access relationship; it does not imply that the
globally stored repository row must be deleted. Other users may still
have access to the same repository.

## 13. HTTP Endpoint Reference

All endpoints below require an authenticated session unless stated
otherwise. The API authentication entry point returns `401` for
unauthenticated `/api/**` requests.

  -----------------------------------------------------------------------------------------------------
  Method                  Endpoint                                              Purpose
  ----------------------- ----------------------------------------------------- -----------------------
  `GET`                   `/api/me`                                             Return the signed-in
                                                                                GitHub profile.

  `GET`                   `/api/repos`                                          List all repositories
                                                                                accessible to the user.

  `GET`                   `/api/repos?owner={login}`                            Filter accessible
                                                                                repositories by owner
                                                                                login.

  `GET`                   `/api/orgs`                                           List the user's
                                                                                organizations.

  `GET`                   `/api/repos/{owner}/{repo}`                           Fetch repository
                                                                                details and language
                                                                                byte counts.

  `GET`                   `/api/repos/{owner}/{repo}/branches`                  Fetch a page of
                                                                                branches.

  `GET`                   `/api/repos/{owner}/{repo}/branch?name={branch}`      Fetch branch details
                                                                                and recent commits.

  `GET`                   `/api/repos/{owner}/{repo}/commits?branch={branch}`   Fetch a page of commits
                                                                                for a branch.

  `GET`                   `/api/repos/{owner}/{repo}/commits/{sha}`             Fetch one commit,
                                                                                including change
                                                                                statistics.

  `POST`                  `/api/repos/sync`                                     Synchronize all
                                                                                accessible repositories
                                                                                into the local catalog.

  `POST`                  `/api/repos/{owner}/{repo}/sync`                      Synchronize one
                                                                                repository and its
                                                                                languages.
  -----------------------------------------------------------------------------------------------------

Spring Security also provides the OAuth authorization initiation
endpoint `/oauth2/authorization/github` and the OAuth callback flow. The
logout endpoint is provided by Spring Security's logout support.

## 14. Configuration Reference

The relevant settings are defined in
`src/main/resources/application.properties`.

  -----------------------------------------------------------------------
  Property / Environment variable     Purpose
  ----------------------------------- -----------------------------------
  `GITHUB_CLIENT_ID`                  GitHub OAuth application client ID.

  `GITHUB_CLIENT_SECRET`              GitHub OAuth application client
                                      secret.

  `GITHUB_OAUTH_SCOPE`                Optional override for the OAuth
                                      scopes; default is
                                      `read:user,read:org,repo`.

  `github.api.max-pages`              Maximum pages fetched for bounded
                                      GitHub pagination; default `50`.

  `github.api.base-url`               Optional GitHub API base URL
                                      override; default
                                      `https://api.github.com`.

  `TRACE_TOKEN_ENCRYPTION_KEY`        Required Base64-encoded 32-byte AES
                                      key for encrypting stored GitHub
                                      tokens.

  `FRONTEND_URL`                      Frontend URL used for login success
                                      and logout redirects; default
                                      `http://localhost:5173`.

  `CORS_ALLOWED_ORIGINS`              Comma-separated allowed frontend
                                      origins; defaults to
                                      `FRONTEND_URL`.

  `CSRF_COOKIE_DOMAIN`                Optional cookie domain for
                                      sibling-subdomain deployments.

  `DB_URL`                            PostgreSQL JDBC URL.

  `DB_USERNAME`                       PostgreSQL username.

  `DB_PASSWORD`                       PostgreSQL password.
  -----------------------------------------------------------------------

### Example local environment template

The following is a template only. Supply real values through your local
environment or secret manager; do not commit credentials.

``` dotenv
GITHUB_CLIENT_ID=
GITHUB_CLIENT_SECRET=
GITHUB_OAUTH_SCOPE=read:user,read:org,repo
TRACE_TOKEN_ENCRYPTION_KEY=
FRONTEND_URL=http://localhost:5173
CORS_ALLOWED_ORIGINS=http://localhost:5173
CSRF_COOKIE_DOMAIN=
DB_URL=jdbc:postgresql://localhost:5433/trace_db
DB_USERNAME=
DB_PASSWORD=
```

Generate a suitable encryption key using a cryptographically secure
random source. For example:

``` bash
openssl rand -base64 32
```

Keep the encryption key stable for as long as encrypted credential rows
need to remain readable. Rotating it without a migration/re-encryption
plan makes existing stored tokens undecryptable.

## 15. Testing

The supplied backend project contains focused tests for the
authentication, GitHub, synchronization, and integration behavior.

### Authentication and security tests

-   `AuthControllerTest`
-   `SecurityConfigTest`
-   `CorsConfigTest`
-   `TokenCipherTest`

These cover the authenticated-user API, security behavior, CORS
configuration, and token encryption/decryption behavior.

### GitHub integration tests

-   `GithubControllerTest`
-   `GithubServiceTest`
-   `GithubExceptionHandlerTest`
-   `GithubExceptionHandlerCleanupTest`
-   `AuthorizedClientCleanupIntegrationTest`
-   `GithubOAuthScopeTest`

These cover controller/service behavior, GitHub response handling, safe
error mapping, unauthorized-client cleanup, and OAuth scope
configuration.

### Catalog synchronization tests

-   `RepositorySyncServiceTest`

This covers the synchronization service's database-facing orchestration
behavior.

### Broader integration tests

-   `WorkflowIntegrationTest`
-   Database migration and schema integration tests

These exercise broader application workflows and database behavior.

### Runtime checks completed during development

The development session included live checks against the running backend
and GitHub:

-   `GET /api/me` returned `200` for an authenticated session and `401`
    without authentication.
-   `GET /api/repos` successfully returned the authenticated user's
    accessible repositories, including private repositories covered by
    the OAuth grant.
-   Owner filtering was exercised.
-   Organization listing, branch listing, branch details, commit
    listing, and individual commit retrieval were exercised.
-   A real individual repository synchronization request succeeded and
    returned the internal repository ID, full repository name, and
    language list; the repository was confirmed persisted in PostgreSQL.
-   The all-repositories synchronization endpoint was also exercised
    successfully.
-   The GitHub API read timeout was increased to 30 seconds after a
    commit-list request timed out with the earlier setting.

The project history also recorded a successful Maven build with tests
passing. Test-report files included in a ZIP can contain stale reports
from earlier package layouts, so use a fresh `./mvnw test` run when
reporting the current test count.

## 16. Important Design Decisions and Guarantees

1.  **Stable external identity:** GitHub's numeric user ID identifies a
    user across username changes.
2.  **Server-side session:** Browser authentication uses Spring Security
    session-cookie authentication rather than exposing GitHub access
    tokens to the frontend.
3.  **Encrypted token persistence:** Tokens needed for background
    processing are encrypted at rest using AES-256-GCM.
4.  **No raw token API responses:** Stored credentials are only used
    server-side and are not returned by the API.
5.  **Complete repository snapshots:** Full synchronization cannot prune
    user links using a partial repository list.
6.  **Explicit persistence boundary:** Browsing GitHub does not
    automatically mutate the local repository catalog.
7.  **Transactional synchronization:** Repository metadata, user access
    links, and language replacement are coordinated by the application
    service transaction.
8.  **Per-user access cleanup:** A revoked token triggers cleanup for
    the current user's GitHub authorized client and stored credentials,
    not all users' credentials.
9.  **Safe upstream errors:** GitHub response bodies and exception
    messages are not exposed in API responses.
10. **Bounded pagination:** GitHub listing operations have a
    configurable upper bound to prevent unbounded requests.
11. **Input validation:** Owner, repository, branch, SHA, page, and
    page-size inputs are validated before URL construction.
12. **Layered package organization:** Each feature owns its API,
    application, domain, and infrastructure responsibilities.

## 17. Current Limitations and Follow-up Considerations

These are boundaries of the current implementation, not claims that the
completed functionality is broken:

-   **Token refresh:** `CredentialsService` detects expired stored
    credentials but does not implement refresh-token rotation.
-   **OAuth scope changes:** Existing users may need to reauthorize
    after changing the configured GitHub scopes.
-   **Full-sync language data:** `syncAll` does not fetch per-repository
    language breakdowns; language rows are populated by the
    individual-repository synchronization path.
-   **Pagination ceiling:** Accounts exceeding the configured page limit
    receive a controlled error instead of a partial list.
-   **Rate limits:** The handler reports rate limiting and a retry delay
    when GitHub supplies enough information; it does not implement an
    automatic retry scheduler.
-   **Repository retention:** Full sync removes stale user-to-repository
    links, not necessarily repository records that may still be linked
    to other users.
-   **Encryption-key rotation:** Key rotation requires an explicit
    strategy for decrypting and re-encrypting existing credential rows.

## 18. Useful Development Commands

Run the backend test suite:

``` bash
./mvnw test
```

Package the application:

``` bash
./mvnw clean package
```

Run the Spring Boot application:

``` bash
./mvnw spring-boot:run
```

Inspect the working tree before committing:

``` bash
git status --short
```

------------------------------------------------------------------------

**End of document.**
