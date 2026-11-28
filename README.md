# Adrobot Keitaro Wrapper

[![CI](https://github.com/prsvt420/adrobot-keitaro-wrapper/actions/workflows/ci.yaml/badge.svg?branch=main)](https://github.com/prsvt420/adrobot-keitaro-wrapper/actions/workflows/ci.yaml)
[![Python 3.15](https://img.shields.io/badge/Python-3.15-green)](https://docs.python.org/3.15/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green)](LICENSE)

## About

A [FastAPI](https://fastapi.tiangolo.com/) backend and [Angular](https://angular.dev/) SPA for creating [Keitaro](https://docs.keitaro.io/) campaigns and editing
their stream offers. [Keitaro](https://docs.keitaro.io/) stores campaigns, streams, and traffic shares.
[PostgreSQL](https://www.postgresql.org/docs/18/) stores editor flags for pinned and removed offers.

## Features

- Create a campaign from a name, a country code, and an offer ID.
- Add the configured test prefix to campaign names automatically.
- Create a country-filtered redirect stream and a default offer stream.
- Browse campaigns and inspect their streams and assigned offers.
- Add, remove, and restore offers; redistribute unpinned shares automatically.
- Save pins and removed-offer history across page reloads.
- Inspect the API through [Swagger UI](https://swagger.io/open-source/swagger-ui/) and trace requests with JSON logs and request IDs.

## Technology Stack

- [Python 3.15](https://docs.python.org/3.15/)
- [python-json-logger](https://nhairs.github.io/python-json-logger/latest/)
- [AnyIO](https://anyio.readthedocs.io/en/stable/)
- [FastAPI](https://fastapi.tiangolo.com/)
- [Uvicorn](https://www.uvicorn.org/)
- [Pydantic](https://docs.pydantic.dev/latest/)
- [Pydantic Settings](https://docs.pydantic.dev/latest/concepts/pydantic_settings/)
- [PostgreSQL 18](https://www.postgresql.org/docs/18/)
- [SQLAlchemy 2](https://docs.sqlalchemy.org/en/21/)
- [asyncpg](https://magicstack.github.io/asyncpg/current/)
- [aiosqlite](https://aiosqlite.omnilib.dev/en/stable/)
- [Alembic](https://alembic.sqlalchemy.org/en/latest/)
- [Angular 22](https://angular.dev/)
- [TypeScript](https://www.typescriptlang.org/docs/)
- [RxJS](https://rxjs.dev/)
- [Sass (SCSS)](https://sass-lang.com/documentation/)
- [Node.js 26](https://nodejs.org/docs/latest-v26.x/api/)
- [npm](https://docs.npmjs.com/)
- [pytest](https://docs.pytest.org/en/stable/)
- [pytest-cov](https://pytest-cov.readthedocs.io/en/latest/)
- [HTTPX](https://www.python-httpx.org/)
- [Vitest](https://vitest.dev/guide/)
- [Prettier](https://prettier.io/docs/)
- [mypy](https://mypy.readthedocs.io/en/stable/)
- [Black](https://black.readthedocs.io/en/stable/)
- [isort](https://pycqa.github.io/isort/)
- [Flake8](https://flake8.pycqa.org/en/latest/)
- [pre-commit](https://pre-commit.com/)
- [uv](https://docs.astral.sh/uv/)
- [git-cliff](https://git-cliff.org/docs/)
- [Docker](https://docs.docker.com/)
- [Docker Compose](https://docs.docker.com/compose/)
- [Nginx](https://nginx.org/en/docs/)
- [GitHub Actions](https://docs.github.com/en/actions)

## Quick Start

Prerequisites: [Git](https://git-scm.com/doc), [Docker](https://docs.docker.com/),
and [Docker Compose](https://docs.docker.com/compose/).

1. Clone the repository and enter its directory:

   ```bash
   git clone https://github.com/prsvt420/adrobot-keitaro-wrapper.git
   cd adrobot-keitaro-wrapper
   ```

2. Create the environment file:

   ```bash
   cp .env.template .env
   ```

   Set `KEITARO_API_KEY` and check the [Keitaro](https://docs.keitaro.io/)
   API address and default domain, group, and traffic source IDs for your
   account. Keep a `test_<surname>_` campaign prefix when using the test instance.

3. Build and start the application:

   ```bash
   docker compose up -d --build --wait
   ```

[Compose](https://docs.docker.com/compose/) starts [PostgreSQL](https://www.postgresql.org/docs/18/), applies [Alembic](https://alembic.sqlalchemy.org/en/latest/) migrations, starts the API, and
then starts the frontend. The `migrate` container exits with code `0` after
applying migrations; the API and database keep running.

| Resource                                                    | URL                              |
|-------------------------------------------------------------|----------------------------------|
| Application                                                 | <http://127.0.0.1/campaigns>     |
| Campaign creation                                           | <http://127.0.0.1/campaigns/new> |
| [Swagger UI](https://swagger.io/open-source/swagger-ui/)    | <http://127.0.0.1/docs>          |
| [OpenAPI](https://spec.openapis.org/oas/latest.html) schema | <http://127.0.0.1/openapi.json>  |

[Nginx](https://nginx.org/en/docs/) exposes port `80` and forwards API requests to the backend. Backend
port `8000` and [PostgreSQL](https://www.postgresql.org/docs/18/) port `5432` are internal to [Compose](https://docs.docker.com/compose/) by default.
The healthcheck calls `/livez` inside the backend container.
Database files are stored in the `database_data` volume.

```sh
docker compose ps --all
docker compose logs -f app
docker compose down
```

`docker compose down` keeps the database volume.

## Configuration

Settings are loaded from environment variables and `.env`. Environment
variables take precedence. Start with [.env.template](.env.template).

| Variable                            | Default                                               | Description                                                                                                                        |
|-------------------------------------|-------------------------------------------------------|------------------------------------------------------------------------------------------------------------------------------------|
| `APP_DEBUG`                         | `false`                                               | [FastAPI](https://fastapi.tiangolo.com/) debug mode.                                                                               |
| `APP_TITLE`                         | `adrobot-keitaro-wrapper`                             | API documentation title.                                                                                                           |
| `APP_VERSION`                       | `0.1.0`                                               | API version metadata.                                                                                                              |
| `APP_DESCRIPTION`                   | `Keitaro API wrapper`                                 | API documentation description.                                                                                                     |
| `LOG_LEVEL`                         | `INFO`                                                | `DEBUG`, `INFO`, `WARNING`, `ERROR`, or `CRITICAL`.                                                                                |
| `DATABASE_HOST`                     | `localhost`                                           | [PostgreSQL](https://www.postgresql.org/docs/18/) host; [Compose](https://docs.docker.com/compose/) overrides it with `database`.  |
| `DATABASE_PORT`                     | `5432`                                                | [PostgreSQL](https://www.postgresql.org/docs/18/) connection port; keep `5432` inside [Compose](https://docs.docker.com/compose/). |
| `DATABASE_NAME`                     | `adrobot`                                             | Database name.                                                                                                                     |
| `DATABASE_USER`                     | `adrobot`                                             | Database user.                                                                                                                     |
| `DATABASE_PASSWORD`                 | `adrobot`                                             | Database password.                                                                                                                 |
| `KEITARO_API_BASE_URL`              | `https://keitaro-for-tests.etolegko.com/admin_api/v1` | [Keitaro](https://docs.keitaro.io/) Admin API base URL.                                                                            |
| `KEITARO_API_KEY`                   | Required                                              | Key sent to [Keitaro](https://docs.keitaro.io/) in the `Api-Key` header.                                                           |
| `KEITARO_CAMPAIGN_PREFIX`           | `test_tokarev_campaign_`                              | Prefix added when missing from the campaign name.                                                                                  |
| `KEITARO_DEFAULT_DOMAIN_ID`         | `1813`                                                | Domain assigned to new campaigns.                                                                                                  |
| `KEITARO_DEFAULT_GROUP_ID`          | `10332`                                               | Group assigned to new campaigns.                                                                                                   |
| `KEITARO_DEFAULT_TRAFFIC_SOURCE_ID` | `836`                                                 | Traffic source assigned to new campaigns.                                                                                          |
| `KEITARO_GEO_REDIRECT_URL`          | `https://google.com`                                  | Redirect target for the country-filtered stream.                                                                                   |

`Settings.database_url` builds a `postgresql+asyncpg` URL from the individual
database settings. There is no `DATABASE_URL` environment variable.
The API key and database password stay in the backend configuration.

## Usage

### Create a campaign

Open Campaigns → Create campaign, enter a name and a two-letter country
code, select an offer, and submit the form. The interface is in Russian.

The backend checks the offer and creates:

1. An active regular stream with a country filter and an HTTP redirect to
   `KEITARO_GEO_REDIRECT_URL`.
2. An active default stream with the selected offer at a share of `100`.

If stream creation fails, the service attempts to delete the incomplete
campaign.

### Edit stream offers

Open a campaign and choose Редактировать офферы on an offer stream.
Use Закрепить to keep a share during redistribution, Удалить to
exclude an offer, and Вернуть to restore it. Save with
Сохранить офферы.

Adding, removing, or restoring an offer redistributes the remaining traffic
among unpinned offers. Removed offers remain in the editor at `0%`.
Pins and removal history are saved when the form is saved; cancelling
restores the confirmed draft. Обновить поток reloads data from the server
and asks for confirmation before discarding unsaved changes.

The `stream_offer_states` table stores `campaign_id`, `stream_id`, `offer_id`,
`pinned`, and `removed`. The three IDs form the primary key. The backend
combines these flags with current [Keitaro](https://docs.keitaro.io/) assignments on each details request.

## API

Use [Swagger UI](http://127.0.0.1/docs) for the full request and response schemas.

| Method | Path                                                         | Purpose                                                       |
|--------|--------------------------------------------------------------|---------------------------------------------------------------|
| `GET`  | `/livez`                                                     | Internal backend probe; returns `{"status": "alive"}`.                                 |
| `GET`  | `/api/v1/offers`                                             | List offers available in [Keitaro](https://docs.keitaro.io/). |
| `GET`  | `/api/v1/campaigns`                                          | List campaigns; optional `offset >= 0` and `limit > 0`.       |
| `POST` | `/api/v1/campaigns`                                          | Create a campaign and its two streams.                        |
| `GET`  | `/api/v1/campaigns/{campaign_id}`                            | Read streams, assignments, and saved editor flags.            |
| `PUT`  | `/api/v1/campaigns/{campaign_id}/streams/{stream_id}/offers` | Replace assignments and save editor flags.                    |

Example campaign creation body:

```json
{
  "campaign_name": "campaign1",
  "geo_country": "RU",
  "offer_id": 123
}
```

Example stream update body:

```json
{
  "offers": [{ "offer_id": 123, "share": 100 }],
  "offer_states": [
    { "offer_id": 123, "pinned": true, "removed": false },
    { "offer_id": 456, "pinned": false, "removed": true }
  ]
}
```

Replace example IDs with actual IDs from your [Keitaro](https://docs.keitaro.io/) instance.
`offers` is the complete replacement list; `[]` removes all assignments.
`offer_states` is optional. When omitted, saved pins are retained and
removed-offer history is updated from the resulting assignments.

Offer IDs must be unique. Shares are nonnegative integers; the API does not
require a total of `100` or impose a maximum share of `100`. Updates are
supported for streams using the `landings` schema.

Errors use `404` for missing entities, `422` for invalid input or unsupported
streams, `502` for [Keitaro](https://docs.keitaro.io/) failures, and `503` for unavailable editor storage.
[Keitaro](https://docs.keitaro.io/) updates and database commits are separate operations: after a `503`
on save, refresh the stream before retrying because [Keitaro](https://docs.keitaro.io/) may already have
accepted the assignments.

## Migrations

[Compose](https://docs.docker.com/compose/) applies migrations automatically before starting the API. To run
commands manually against the [Compose](https://docs.docker.com/compose/) database:

```sh
docker compose run --rm app alembic current
docker compose run --rm app alembic upgrade head
docker compose run --rm app alembic check
```

To create a migration, import the model's module in `alembic/env.py`, then run:

```sh
docker compose run --rm --build --volume ./alembic:/app/alembic app alembic revision --autogenerate -m "describe schema change"
```

The volume mount writes the revision to the host's `alembic/versions`
directory. Review the generated migration before applying it. To roll back
the last revision:

```sh
docker compose run --rm app alembic downgrade -1
```

Downgrading the initial revision drops the table containing saved editor state.

## Local Development

Prerequisites: [Git](https://git-scm.com/doc),
[Python 3.15](https://docs.python.org/3.15/), [uv](https://docs.astral.sh/uv/),
[Node.js 26](https://nodejs.org/docs/latest-v26.x/api/),
[npm 11](https://docs.npmjs.com/), and a running
[PostgreSQL 18](https://www.postgresql.org/docs/18/) instance with an existing
user and database accessible from your host.

The current [Compose](https://docs.docker.com/compose/) configuration does not
publish the [PostgreSQL](https://www.postgresql.org/docs/18/) port to the host.
For a native backend, configure a host-accessible database.

Follow these steps to run the application locally:

1. Clone the repository and enter its directory:

   ```bash
   git clone https://github.com/prsvt420/adrobot-keitaro-wrapper.git
   cd adrobot-keitaro-wrapper
   ```

2. Create the environment file if you have not already done so:

   ```bash
   cp .env.template .env
   ```

3. Set `KEITARO_API_KEY` and update the database settings in `.env` to match
   your local [PostgreSQL](https://www.postgresql.org/docs/18/) instance:

   ```dotenv
   DATABASE_HOST=localhost
   DATABASE_PORT=5432
   DATABASE_NAME=adrobot
   DATABASE_USER=adrobot
   DATABASE_PASSWORD=adrobot
   ```

   Local runs use these settings directly.
   [Docker Compose](https://docs.docker.com/compose/) overrides `DATABASE_HOST`
   with `database` for containers.

4. Install the application and development dependencies:

   ```bash
   uv sync --locked
   ```

5. Apply database migrations:

   ```bash
   uv run alembic upgrade head
   ```

6. Start the development server:

   ```bash
   uv run uvicorn src.main:app --host 127.0.0.1 --port 8000 --reload
   ```

7. Open another terminal and start the frontend:

   ```bash
   cd frontend
   npm ci
   npm start
   ```

The frontend will be available at <http://localhost:4200>. The
[Angular](https://angular.dev/) development server proxies `/api`, `/docs`, and
`/openapi.json` to `127.0.0.1:8000`. The local backend's
[API documentation](http://127.0.0.1:8000/docs) is also available directly.

## Code Quality

Code quality is maintained through:

- [Black](https://black.readthedocs.io/en/stable/) and [isort](https://pycqa.github.io/isort/) for code formatting
- [Flake8](https://flake8.pycqa.org/en/latest/) and its plugins for linting and security checks
- [mypy](https://mypy.readthedocs.io/en/stable/) in strict mode for static type checking
- [pytest](https://docs.pytest.org/en/stable/) and [pytest-cov](https://pytest-cov.readthedocs.io/en/latest/) with a 100% coverage requirement
- [Prettier](https://prettier.io/docs/) for frontend formatting
- [pre-commit](https://pre-commit.com/) hooks for automated backend checks before commits
- [GitHub Actions](https://docs.github.com/en/actions) for automated checks on pull requests and pushes to `main`

After installing the development dependencies, install the
[pre-commit](https://pre-commit.com/) hooks:

```bash
uv run pre-commit install
```

Run all [pre-commit](https://pre-commit.com/) checks manually:

```bash
uv run pre-commit run --all-files
```

The hooks run backend formatting, linting, type checking, and the full
[pytest](https://docs.pytest.org/en/stable/) suite.

Check frontend formatting from the `frontend` directory:

```bash
npm run format:check
```

[GitHub Actions](https://docs.github.com/en/actions) also applies migrations to
an isolated [PostgreSQL](https://www.postgresql.org/docs/18/) service and runs
`alembic check`. A separate job checks formatting, runs tests, and builds
the frontend.

## Testing

### Backend

Backend tests use [pytest](https://docs.pytest.org/en/stable/). Install the
development dependencies and run the suite from the repository root:

```bash
uv sync --locked
uv run pytest
```

By default, [pytest](https://docs.pytest.org/en/stable/) runs all backend tests
with coverage. Tests mock [Keitaro](https://docs.keitaro.io/) calls and use
isolated [SQLite](https://www.sqlite.org/docs.html) databases for repository
tests. A running [Keitaro](https://docs.keitaro.io/) instance or
[PostgreSQL](https://www.postgresql.org/docs/18/) server is not required.
The same applies to the [pre-commit](https://pre-commit.com/) test hook.

The project enforces 100% test coverage, including branch coverage.

### Frontend

Frontend tests use [Vitest](https://vitest.dev/guide/). Run them from the
`frontend` directory:

```bash
npm ci
npm test -- --watch=false
```

Check the production build with:

```bash
npm run build
```

## Logging

The backend uses [Python logging](https://docs.python.org/3.15/library/logging.html)
and [python-json-logger](https://nhairs.github.io/python-json-logger/latest/)
to write one JSON record per line to standard output. The application factory
configures the root logger and the [Uvicorn](https://www.uvicorn.org/) loggers.
The configuration is defined in [src/core/logging.py](src/core/logging.py).

### Log Levels

Set `LOG_LEVEL` in `.env` to control the minimum logging level:

```dotenv
LOG_LEVEL=INFO
```

Supported values are `DEBUG`, `INFO`, `WARNING`, `ERROR`, and `CRITICAL`.
The default is `INFO`. Lifecycle events and completed HTTP requests use
`INFO`; application failures and unhandled request exceptions use `ERROR`.

A handled HTTP error still produces an `http_request_completed` record at
`INFO` with its actual `status_code`. For example, a handled upstream failure
can produce both an application error record and a completed request record
with status `502`. Use `status_code` as well as `level` when inspecting failures.

### Record Fields

| Field | Description |
| --- | --- |
| `timestamp` | UTC timestamp in `YYYY-MM-DDTHH:MM:SSZ` format. |
| `level` | Logging level. |
| `logger` | Name of the logger that emitted the record. |
| `message` | Human-readable description. |
| `event` | Event name added by application code. Server and library records may omit it. |
| `request_id` | Current HTTP request ID, when a request context is active. |
| `method` | HTTP method in request completion and failure records. |
| `path` | Request path in request completion and failure records. |
| `status_code` | Response status; an unhandled failure before response headers uses `500`. |
| `duration_ms` | Elapsed request time in milliseconds, rounded to three decimal places. |
| `exception_type` | Exception class in an unhandled request failure record. |
| `exc_info` | Traceback included by exception logging. |

Additional fields depend on the event. `app_started` includes `debug`,
`title`, and `version`; `app_stopped` includes `uptime_seconds`.
Lifecycle records normally have no `request_id`.

Example request completion record; the timestamp, duration, and ID are illustrative:

```json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "level": "INFO",
  "logger": "src.api.middlewares.request_logging_middleware",
  "message": "HTTP request completed.",
  "event": "http_request_completed",
  "method": "GET",
  "path": "/docs",
  "status_code": 200,
  "duration_ms": 1.234,
  "request_id": "logging-demo"
}
```

### Request Correlation

The [request ID middleware](src/api/middlewares/request_id_middleware.py)
preserves a non-empty incoming `X-Request-ID` header. If the header is missing
or empty, it generates a UUID4. The ID is returned in the response's
`X-Request-ID` header.

The ID is stored in a [ContextVar](https://docs.python.org/3.15/library/contextvars.html)
for the duration of the request. A logging filter adds it to backend records
emitted in that context. The context is reset when the request finishes,
keeping concurrent requests separate.

For example, send a request with [curl](https://curl.se/docs/manpage.html):

```bash
curl --include --header "X-Request-ID: logging-demo" http://127.0.0.1/docs
```

The response header and the corresponding backend log records will contain
`logging-demo`.

### Application Events

| Event | Meaning |
| --- | --- |
| `app_started` | Application lifespan started. |
| `app_stopped` | Application lifespan is shutting down. |
| `http_request_completed` | Request completed with a response status. |
| `http_request_failed` | An unhandled exception interrupted the request. |
| `offers_retrieval_failed` | Reading the [Keitaro](https://docs.keitaro.io/) offer catalog failed. |
| `campaigns_retrieval_failed` | Reading the [Keitaro](https://docs.keitaro.io/) campaign list failed. |
| `campaign_retrieval_failed` | Reading [Keitaro](https://docs.keitaro.io/) campaign details failed. |
| `campaign_creation_failed` | Creating a [Keitaro](https://docs.keitaro.io/) campaign failed. |
| `stream_offers_update_failed` | Updating assignments in [Keitaro](https://docs.keitaro.io/) failed. |
| `campaign_state_retrieval_failed` | Reading saved editor state failed. |
| `stream_offer_state_update_failed` | Reading or saving state during an offer update failed. |

The [request logging middleware](src/api/middlewares/request_logging_middleware.py)
records the method, path, status, and duration. It does not record request
headers, bodies, or query parameters. Exception records include tracebacks;
there is no general-purpose redaction filter for arbitrary exception text.

### Viewing Logs

Follow backend logs with [Docker Compose](https://docs.docker.com/compose/):

```bash
docker compose logs --follow --no-log-prefix --no-color app
```

Read the last 100 records:

```bash
docker compose logs --tail=100 --no-log-prefix --no-color app
```

The options remove [Compose](https://docs.docker.com/compose/) prefixes and
color codes so JSON records can be consumed directly by a log processor.
For a local backend, records appear in the terminal running the server.

[Uvicorn](https://www.uvicorn.org/) may also emit access records for the same
request. These use the configured formatter but have their own messages and
may omit application-specific fields such as `event` and `duration_ms`.
When using `--reload`, parent reloader messages emitted before the application
loads may use the server's default format. Other containers, including
[Nginx](https://nginx.org/en/docs/), [PostgreSQL](https://www.postgresql.org/docs/18/),
and the [Alembic](https://alembic.sqlalchemy.org/en/latest/) migration command,
use their own logging configuration.

## Project Structure

```text
src/
├── api/                     # Shared HTTP schemas, middleware, and API v1 router
├── core/                    # Settings, logging, and request context
├── database/                # Declarative base, engine, sessions, and provider
├── integrations/keitaro/    # Keitaro client, schemas, and exceptions
├── modules/
│   ├── campaigns/           # Router, schemas, service, repository, and model
│   ├── offers/              # Offer catalog endpoint
│   └── probes/              # Liveness endpoint
└── main.py                  # Application factory and lifespan
frontend/                    # Angular SPA and Nginx configuration
alembic/                     # Migration environment and revisions
tests/unit/                  # Backend tests
```

## Contact

For questions, feedback, or general support, open an [issue](https://github.com/prsvt420/adrobot-keitaro-wrapper/issues) or contact the maintainer [@prsvt420](https://github.com/prsvt420).

## Conventional Commits

The project follows the [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/) specification. [git-cliff](https://git-cliff.org/) uses the structured commit history to generate the changelog.

## Changelog

All notable changes to the project are documented in the [Changelog](https://github.com/prsvt420/adrobot-keitaro-wrapper/blob/main/CHANGELOG.md).

Generate the changelog from the committed [Git](https://git-scm.com/doc) history
with [git-cliff](https://git-cliff.org/docs/):

```bash
uv run git-cliff --config pyproject.toml
```

The configuration in `pyproject.toml` writes the result to `CHANGELOG.md`,
uses [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/),
filters out non-conventional messages, and lists commits oldest first
within each group.

Without release tags, entries appear under Unreleased. Generating the file
does not create [Git](https://git-scm.com/doc) tags or change the project version.

## License

This project is licensed under the terms of the [MIT License](https://github.com/prsvt420/adrobot-keitaro-wrapper/blob/main/LICENSE).
