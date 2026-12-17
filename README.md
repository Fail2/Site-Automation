# Property Search Automation

A browser automation project for [Simply Travel Guide](https://simplytravelguide.org/) that validates the property search journey using Python, Django and Playwright. Individual assertion results are stored in PostgreSQL and exposed through Django Admin for review and export.

The project tests an existing website; it does not implement a property booking platform. The assignment covers the home banner search, refine-page filter parity, property tiles and details, result persistence, and administrative reporting.

## Technology Stack

| Technology | Purpose |
| --- | --- |
| Python 3.12+ | Automation and application logic |
| Django 5.2 | Management command, ORM and admin interface |
| Playwright (async API) | Browser interactions and UI validation |
| PostgreSQL 17 | Persistent assertion results |
| Docker Compose | Local PostgreSQL infrastructure |
| uv | Dependency and virtual environment management |
| openpyxl | Excel export |
| Black, isort, Ruff | Formatting, import sorting and linting |

## Getting Started

### 1. Prerequisites

Install Python 3.12 (development baseline), [uv](https://docs.astral.sh/uv/), Git, Docker and Docker Compose v2. Docker must be running. Internet access is required to install dependencies and Chromium, and to access the target website.

Clone the repository or open an existing checkout. Run the following commands from the repository root (the directory containing `manage.py`).

### 2. Install dependencies

```bash
uv sync --locked
uv run python --version
uv run playwright install chromium
```

Dependencies are defined in `pyproject.toml` and resolved in `uv.lock`. The `uv` environment does not need to be activated manually. Playwright's browser binaries must be installed separately.

On Linux, if Chromium reports missing system libraries, install the required browser dependencies:

```bash
uv run playwright install-deps chromium
```

### 3. Configure environment variables

Copy the example environment file if it is present:

```bash
cp .env.example .env
```

Otherwise, create `.env` in the repository root. Configure the following values, replacing the example password with your own local development password:

```dotenv
DB_NAME=site_automation
DB_USER=automation_user
DB_PASSWORD=change_me_locally
DB_HOST=127.0.0.1
DB_PORT=5432
```

Django and Playwright run on the host, while PostgreSQL runs inside Docker. Django connects to the published database port on `127.0.0.1`, not to the Compose service name `db`.

Never commit `.env` or real credentials. Only a placeholder `.env.example` should be tracked.

Configure uv to load `.env` for all subsequent `uv run` commands in the current terminal session:

```bash
export UV_ENV_FILE=.env
```

Run this once from the repository root whenever you open a new terminal. The following commands assume this variable has been set. Docker Compose reads the project `.env` separately for its configuration.

### 4. Start PostgreSQL

```bash
docker compose up -d
docker compose ps
```

Ensure the `db` service is healthy before continuing. If the database fails to start, inspect its logs:

```bash
docker compose logs db
```

The named `postgres_data` volume is intended to preserve data across container restarts and recreation. If port 5432 is occupied, change `DB_PORT` in `.env` to an available host port.

### 5. Apply database migrations

```bash
uv run python manage.py migrate
uv run python manage.py check
```

To verify an actual database connection:

```bash
uv run python manage.py shell -c "from django.db import connection; connection.ensure_connection(); print(connection.vendor)"
```

The expected output includes `postgresql`.

## Run the Automation

With PostgreSQL running and Chromium installed, run the suite from a graphical desktop session (the browser opens in headed mode):

```bash
uv run python manage.py home_page --test_name site_test.py
```

The command currently accepts only `site_test.py`. The SRS example uses `example_test.py`, which this version does not accept. If you have not exported `UV_ENV_FILE=.env`, use `uv run --env-file .env python manage.py home_page --test_name site_test.py`.

The management command runs the named asynchronous automation suite. Playwright opens the target website, performs the implemented checks and records each executed assertion in PostgreSQL. A Django development server is not required for the automation command.

To inspect the command options:

```bash
uv run python manage.py home_page --help
```

## View and Export Test Results

### 1. Create an administrator

```bash
uv run python manage.py createsuperuser
```

### 2. Start Django Admin

```bash
uv run python manage.py runserver
```

Open [http://127.0.0.1:8000/admin/](http://127.0.0.1:8000/admin/), log in and select **Test results**.

### 3. Review results and export

The admin implementation provided for this project supports:

- Viewing ID, site name, URL, pass/fail status, comment and creation time.
- Filtering by site name, pass/fail status and creation date.
- Searching by site name, URL or comment, sorting columns and pagination.
- Exporting selected records as CSV or Excel (`.xlsx`) using custom Django admin actions.

To export, apply any required filters, select the desired records, choose **Export selected results as CSV** or **Export selected results as Excel** from the action dropdown, and click **Go**. To export all matching records across pages, use Django Admin's select-all-matching-results option when available.

Exports are generated on demand by the administrator, not automatically by the automation suite.

## Architecture

```text
Django management command (home_page)
    └── Async automation suite (site_test.py)
        ├── Playwright browser session
        │   └── Page objects → Simply Travel Guide
        └── Validator → Result service → Django async ORM
                                              │
                                              ▼
                                      PostgreSQL (Docker)
                                              ▲
                                              │
                                      Django Admin → CSV / XLSX
```

The files involved in a run are organized as follows:

```text
site-automation/
├── manage.py
├── pyproject.toml
├── uv.lock
├── compose.yml
├── .env.example
├── config/                         # Django settings and URLs
└── automation/
    ├── models.py                   # TestResult model
    ├── admin.py                    # Admin configuration and export actions
    ├── migrations/
    ├── management/commands/
    │   └── home_page.py            # CLI entry point
    ├── tests/
    │   └── site_test.py            # Async automation suite
    ├── pages/
    │   ├── home_page.py            # Location, dates and guests
    │   ├── refine_page.py          # Filters, property cards and slider images
    │   └── property_details_page.py # Details title, rating and nightly price
    └── services/
        ├── browser.py              # Browser lifecycle and cleanup
        ├── validators.py           # Assertion and failure handling
        └── result_service.py       # Immediate result persistence
```

### Result Model

| Field | Purpose |
| --- | --- |
| `id` | Django-generated primary key |
| `site_name` | Logical site or suite name |
| `url` | Page or resource under test |
| `passed` | Boolean assertion outcome |
| `comment` | Expected versus actual outcome and relevant context |
| `created_at` | Timestamp of the recorded assertion |

The four required SRS fields are retained. ID and timestamp support record identification, sorting and reporting.

### Assertion and Failure Handling

The validator awaits a PostgreSQL insert for each executed check. Its comment records the expected and observed values.

A failed prerequisite (such as a date mismatch or fewer than three property tiles) stops the run with a non-zero exit status. A database write error also stops the run. Independent failures, such as an image returning a non-200 status, a missing ALT, or a price mismatch, are recorded without stopping the remaining checks.

A successful command exit means the run completed, **not** that every assertion passed. In Django Admin, filter Test results by failed status and inspect the comments. A `Well Done` row does not override individual failures.

## Stop the Local Environment

Stop the Django development server with `Ctrl+C`. Stop the database container when no longer needed:

```bash
docker compose down
```

This preserves the named PostgreSQL volume. Do not use `docker compose down -v` unless intentionally deleting the database and all stored test evidence.
