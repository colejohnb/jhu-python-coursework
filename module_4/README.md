# Module 4: GradCafe, Pytest, and Sphinx

This project extends the Module 3 GradCafe application with automated testing, improved application testability, continuous integration, and Sphinx documentation.

The application uses Flask to display eleven analyses of GradCafe graduate admissions data stored in PostgreSQL. It can also retrieve new GradCafe records and insert them into the database while preventing duplicate URLs.

## Project Structure

Application code is located in `module_4/src/` and automated tests are located in `module_4/tests/`.

Key components include:

- `src/app.py` — Flask application factory, routes, busy-state handling, and refresh workflow.
- `src/scrape.py` — retrieves GradCafe applicant records.
- `src/clean.py` — cleans and normalizes scraped fields.
- `src/load_data.py` — creates and loads the PostgreSQL applicants table.
- `src/query_data.py` — performs the required raw SQL analyses.
- `src/models.py` — defines the SQLAlchemy Applicant model.
- `src/orm_queries.py` — performs analyses using SQLAlchemy.
- `tests/` — Pytest unit, database, Flask, and integration tests.
- `docs/` — Sphinx source files and generated HTML documentation.
- `pytest.ini` — Pytest markers and coverage requirements.
- `coverage_summary.txt` — saved test coverage results.

## Environment Setup

Create and activate a Python virtual environment from the repository root:

    python3 -m venv .venv
    source .venv/bin/activate

Install the Module 4 dependencies:

    pip install -r module_4/requirements.txt

The application reads its PostgreSQL connection from the `DATABASE_URL` environment variable.

For example:

    export DATABASE_URL="postgresql:///module4_pytest"

## PostgreSQL

Create a PostgreSQL database before running the application or tests. For the test configuration used in this project:

    createdb module4_pytest

The `applicants` table preserves the Module 3 schema. Applicant URLs are unique, and duplicate inserts are prevented with `ON CONFLICT (url) DO NOTHING`.

## Run the Flask Application

From the repository root:

    python module_4/src/app.py

Then open the local address displayed by Flask in a web browser.

The **Pull Data** action retrieves recent GradCafe records and inserts new unique records into PostgreSQL. A successful request is accepted with HTTP 202.

The **Update Analysis** action requeries PostgreSQL without scraping GradCafe.

While a Pull Data operation is active, another Pull Data request or an Update Analysis request is rejected with HTTP 409. This prevents overlapping refresh operations.

## Run the Tests

The test suite uses Pytest and includes Flask page tests, button behavior tests, analysis-format tests, database tests, and end-to-end integration tests.

Run all assignment test categories with:

    pytest -m "web or buttons or analysis or db or integration"

Coverage is configured in `pytest.ini`. The project requires 100% coverage of the application code under `module_4/src`.

Tests use controlled test doubles and fixtures rather than making live GradCafe network requests.

## GitHub Actions

The repository contains `.github/workflows/tests.yml`.

GitHub Actions starts PostgreSQL, installs the required Python packages, and runs the complete marked Pytest suite with the required coverage threshold. `module_4/actions_success.png` records a successful workflow run.

## Sphinx Documentation

The Sphinx documentation includes:

- Overview and setup
- Architecture
- API reference
- Testing guide
- Operational notes and troubleshooting

Published documentation:

https://colejohnb-jhu-software-concepts.readthedocs.io/en/latest/index.html

To build the documentation locally:

    python -m sphinx -E -a -b html -W --keep-going module_4/docs module_4/docs/_build/html

The generated documentation can then be opened from:

    module_4/docs/_build/html/index.html

## Database and Application Behavior

Database configuration is supplied through `DATABASE_URL` rather than hard-coded credentials.

The application uses a per-application busy state to prevent overlapping data-refresh operations. Database inserts are transactional, and the unique URL constraint makes repeated or overlapping pulls idempotent with respect to applicant URLs.

More detail is available in the published operational documentation.

## Security

Passwords, API keys, `.env` files, virtual environments, and other secrets should not be committed to the repository. Database configuration should be provided through environment variables.
