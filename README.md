# GitHub Analyzer API

A production-style **FastAPI** service that fetches a GitHub user's public profile
and repositories, computes aggregated analytics, and returns a normalised JSON
response. No raw GitHub data is forwarded to callers.

---

## Features

| Feature | Detail |
| --- | --- |
| **Analytics computation** | Stars, language, account age, repo count |
| **Fork filtering** | Forked repos excluded by default (configurable) |
| **Pagination** | Fetches all repos even for users with > 100 |
| **Rate-limit handling** | Returns structured 429 with explanation |
| **Timeout handling** | Returns structured 504 on upstream timeout |
| **Dependency injection** | HTTP client injected per-request (test-friendly) |
| **Pydantic v2 models** | Typed request/response, OpenAPI schema generated automatically |
| **Structured logging** | Consistent `timestamp \| level \| module \| message` format |
| **Swagger / ReDoc** | Auto-generated at `/docs` and `/redoc` |

---

## Project Structure

```text
github_analyzer/
├── app/
│   ├── main.py                        # FastAPI app factory, health endpoint
│   ├── api/
│   │   └── routes/
│   │       └── user_analysis.py       # GET /user/{username}/analysis
│   ├── core/
│   │   ├── config.py                  # Pydantic BaseSettings (env-based config)
│   │   └── logging_config.py          # Root logger setup
│   ├── schemas/
│   │   ├── common.py                  # Generic APIResponse envelope + ErrorDetail
│   │   └── analysis.py                # UserAnalysisData payload model
│   ├── services/
│   │   └── github_service.py          # GitHub API client + analytics orchestration
│   ├── exceptions/
│   │   ├── custom_exceptions.py       # Typed domain exceptions
│   │   └── handlers.py                # Centralised FastAPI exception handlers
│   └── utils/
│       └── helpers.py                 # Pure analytics helpers (age, language, stars)
├── tests/
│   ├── test_helpers.py                # Unit tests for pure analytics helpers
│   ├── test_github_service.py         # Service-layer tests with mocked HTTP
│   └── test_routes.py                 # Integration tests for the HTTP endpoint
├── .env.example                       # Example environment variable file
├── requirements.txt
└── README.md
```

---

## Quick Start

### 1. Clone / navigate to the project

```bash
cd github_analyzer
```

### 2. Create and activate a virtual environment

```bash
python -m venv .venv

# Linux / macOS
source .venv/bin/activate

# Windows (PowerShell)
.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

```bash
cp .env.example .env
# Edit .env – optionally add your GITHUB_TOKEN
```

### 5. Start the server

```bash
uvicorn app.main:app --reload
```

The API is now available at `http://localhost:8000`.

---

## Interactive Docs

| UI | URL |
| --- | --- |
| Swagger UI | `http://localhost:8000/docs` |
| ReDoc | `http://localhost:8000/redoc` |
| OpenAPI JSON | `http://localhost:8000/openapi.json` |

---

## Endpoints

### `GET /` – Health check

```bash
curl http://localhost:8000/
```

Response 200:

```json
{
  "success": true,
  "data": { "service": "GitHub Analyzer API", "version": "1.0.0" },
  "message": "Service is running.",
  "errors": null
}
```

---

### `GET /user/{username}/analysis` – User analytics

Fetches the GitHub profile and all public repositories for `username`, filters
out forked repos (configurable), and returns computed analytics.

Path parameter:

| Name | Type | Constraints | Description |
| --- | --- | --- | --- |
| `username` | string | 1–39 chars | GitHub username |

#### Example – success

```bash
curl http://localhost:8000/user/torvalds/analysis
```

```json
{
  "success": true,
  "data": {
    "username": "torvalds",
    "total_repositories": 6,
    "total_stars": 14823,
    "most_used_language": "C",
    "account_age_years": 14
  },
  "message": "User analysis retrieved successfully.",
  "errors": null
}
```

#### Example – user not found (404)

```bash
curl http://localhost:8000/user/this-user-definitely-does-not-exist-xyz/analysis
```

```json
{
  "success": false,
  "data": null,
  "message": "Request failed",
  "errors": [
    {
      "code": "USER_NOT_FOUND",
      "message": "GitHub user 'this-user-definitely-does-not-exist-xyz' was not found."
    }
  ]
}
```

#### Example – rate limit (429)

```json
{
  "success": false,
  "data": null,
  "message": "Request failed",
  "errors": [
    {
      "code": "RATE_LIMIT_EXCEEDED",
      "message": "GitHub API rate limit exceeded. Provide a GITHUB_TOKEN to increase the limit to 5 000 req/hour."
    }
  ]
}
```

#### Example – upstream timeout (504)

```json
{
  "success": false,
  "data": null,
  "message": "Request failed",
  "errors": [
    {
      "code": "UPSTREAM_TIMEOUT",
      "message": "The request to the GitHub API timed out. Please try again later."
    }
  ]
}
```

---

## HTTP Status Codes

| Code | When |
| --- | --- |
| `200 OK` | Analytics computed successfully |
| `404 Not Found` | GitHub username does not exist |
| `429 Too Many Requests` | GitHub API rate limit exhausted |
| `500 Internal Server Error` | Unexpected application error |
| `502 Bad Gateway` | GitHub returned an unexpected non-2xx response |
| `504 Gateway Timeout` | HTTP request to GitHub timed out |

**Why 429 for rate limits?**
Returning `429` (rather than `403`) signals to API gateways, load balancers,
and retry middleware that the failure is transient and rate-driven, enabling
automatic back-off without special-casing `403`.

**Why 504 for timeouts?**
This service acts as a gateway to GitHub. `504 Gateway Timeout` is the
semantically correct code when the upstream dependency (GitHub) fails to
respond in time, distinguishing it from a client-request issue (`408`).

---

## GitHub API Rate Limits

| Scenario | Limit |
| --- | --- |
| Unauthenticated (no token) | **60 requests / hour** per IP |
| Authenticated (`GITHUB_TOKEN` set) | **5 000 requests / hour** per token |

Each call to `/user/{username}/analysis` makes **2 + N** requests to GitHub
(1 profile + N paginated repo pages). For most users N = 1, so the total is 3.

To avoid hitting the unauthenticated limit quickly, set `GITHUB_TOKEN` in `.env`.
Generate a **fine-grained** or **classic** token at
[github.com/settings/tokens](https://github.com/settings/tokens) – no scopes
are needed for public data.

---

## Pagination

GitHub limits repository responses to 100 per page (`per_page=100`).
The service automatically fetches subsequent pages until it receives an empty
or partial page, ensuring users with large numbers of repositories (e.g. 300+)
are fully captured.

---

## Running Tests

```bash
pytest -v
```

The test suite uses `respx` to mock `httpx` calls so no real network requests
are made.

```bash
pytest tests/test_helpers.py          # Pure unit tests (no I/O)
pytest tests/test_github_service.py   # Service layer with mocked HTTP
pytest tests/test_routes.py           # Full HTTP stack via FastAPI TestClient
```

---

## Configuration Reference

All settings are read from environment variables (or `.env`).

| Variable | Default | Description |
| --- | --- | --- |
| `APP_NAME` | `"GitHub Analyzer API"` | Shown in OpenAPI metadata |
| `APP_VERSION` | `"1.0.0"` | Shown in OpenAPI metadata |
| `LOG_LEVEL` | `INFO` | Python logging level |
| `GITHUB_TOKEN` | *(empty)* | Optional PAT for higher rate limits |
| `GITHUB_BASE_URL` | `https://api.github.com` | Override for tests / proxies |
| `GITHUB_REPOS_PER_PAGE` | `100` | Items per page (max 100) |
| `HTTP_TIMEOUT` | `10.0` | Seconds before upstream timeout |
| `IGNORE_FORKED_REPOS` | `true` | Exclude forks from analytics |

---

## Architectural Decisions

### Generic response envelope (`APIResponse[T]`)

Every endpoint returns the same `{ success, data, message, errors }` shape.
Callers never need to inspect the HTTP status code to determine success; they
can check `success` instead. The generic type parameter allows FastAPI to
generate accurate per-endpoint OpenAPI schemas.

### Dependency injection for the HTTP client

The `httpx.AsyncClient` is created inside an async context manager and yielded
via `Depends()`. This guarantees the connection pool is released after each
request and makes it trivial to substitute a mock client in tests.

### Pure helper functions

Analytics computation (`compute_account_age_years`, `compute_most_used_language`,
`compute_total_stars`) lives in `utils/helpers.py` as stateless functions.
They can be unit-tested without any HTTP mocking.

### Typed domain exceptions

Each failure mode (`UserNotFoundException`, `GitHubRateLimitException`, …) is
a distinct class carrying its own `status_code`. The centralised handler in
`exceptions/handlers.py` converts them to the standard error envelope without
scattering `JSONResponse` calls across the codebase.

### Pagination as a reusable loop

`_fetch_all_repositories` implements a page-until-empty loop. The per-page
limit is configurable via `GITHUB_REPOS_PER_PAGE`, making it easy to test with
smaller page sizes.
