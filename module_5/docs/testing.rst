Testing guide
=============

Command and coverage
--------------------

Activate the Module 5 virtual environment and run from ``module_5/``:

.. code-block:: console

   DATABASE_URL='postgresql:///module5_pytest' pytest -c pytest.ini
   DATABASE_URL='postgresql:///module5_pytest' pytest -c pytest.ini -m "web or buttons or analysis or db or integration"
   pylint src --fail-under=10

The configured ``--cov=src`` path is relative to ``module_5/``. The configuration
requests a terminal report with missing lines and ``--cov-fail-under=100``.
This is statement coverage, not branch coverage. Every source module, including
scraping utilities and CLI entry points, is included without source exclusions.
Pylint requires a score of 10.00 and must report no messages.

Markers
-------

.. list-table:: Required markers
   :header-rows: 1

   * - Marker
     - Scope
   * - ``web``
     - Page routes, required content, and stable controls.
   * - ``buttons``
     - Pull/update behavior, busy gating, and failure cleanup.
   * - ``analysis``
     - Percentage rounding, missing values, and answer formatting.
   * - ``db``
     - PostgreSQL schema, inserts, queries, configuration, and loader utilities.
   * - ``integration``
     - Full controlled data flows and offline scraping workflows.

Every test has at least one of these markers. The collection hook rejects
unmarked tests. Running a subset may legitimately fail the global 100% threshold;
use the complete marked suite for assignment evidence.

Files and test doubles
----------------------

The five required files are ``test_flask_page.py``, ``test_buttons.py``,
``test_analysis_format.py``, ``test_db_insert.py``, and
``test_integration_end_to_end.py``. Focused coverage tests live in
``test_scrape.py`` and ``test_source_utilities.py``; database configuration and
SQL security are covered by ``test_database_config.py`` and
``test_sql_security.py``. Shared fixtures are in
``tests/conftest.py``.

``records`` supplies a small known dataset. ``fake_sessions`` returns controlled
query results; ``make_app`` supplies safe default dependencies. Button tests
use either a synchronous task runner or a list of queued callbacks. Scraper
tests use synthetic HTML, temporary files, a fake browser, mocked terminal
input, and a mocked delay function. No arbitrary sleeps are used.

The autouse ``offline`` fixture blocks Python socket connection entry points
and real Selenium Chrome startup. PostgreSQL uses psycopg/libpq connections,
which still reach the configured test database. This fixture is a guard against
accidental external calls, not an operating-system network sandbox. Tests do
not make live GradCafe requests or launch a browser.

Stable selectors
----------------

Use ``button[data-testid="pull-data-btn"]`` and
``button[data-testid="update-analysis-btn"]``. These attributes identify the
controls independently of styling. Page and formatting tests require exactly
11 analysis cards and exactly one ``Answer:`` label in each card. They also
check sublabels and disabled states while a queued pull is active. Endpoint
tests directly assert HTTP 202 with ``{"ok": true}`` on acceptance and HTTP 409
with ``{"busy": true}`` while busy.

PostgreSQL isolation
--------------------

Tests require PostgreSQL, not SQLite. The ``db_url`` fixture refuses a database
name that does not end in ``_test`` or ``_pytest``. It creates a unique
``pytest_<uuid>`` schema, sets its connection ``search_path``, creates the
applicants table there, and drops only that schema afterward. Each database
test therefore starts empty. The ``sessions`` fixture disposes its engine after
use. The test role needs schema creation/deletion privileges.

The integration test uses the real loader and ORM queries with a fake scraper:
pull, check busy rejection, execute the queued task, update analysis, then GET
the page. Repeated and overlapping records are checked for URL uniqueness.
Another route test deliberately fails a later insert and verifies that no
partial batch remains.

CI and evidence
---------------

``.github/workflows/ci.yml`` runs on push and pull request using Ubuntu 24.04,
Python 3.14, and a health-checked PostgreSQL 16 service. The disposable
``module5_pytest`` database is reached at loopback port 5432. CI runs from
``module_5/`` and discovers ``pytest.ini``. Production still uses
``DB_*``; only test fixtures consume and explicitly inject ``DATABASE_URL``.

Independent jobs enforce the complete marked pytest suite and 100%
coverage, ``pylint src --fail-under=10``, Graphviz/pydeps SVG regeneration and
validation, and Snyk requirements scanning. The repository Actions secret
``SNYK_TOKEN`` authenticates the scan; it is unavailable to fork pull requests,
which fail the required scan. Four independent Module 5 jobs report their results.

For local scanning, install the Snyk CLI with ``npm install --global snyk``,
authenticate through ``snyk auth`` without exposing a token, then run:

.. code-block:: console

   snyk test --file=requirements.txt --package-manager=pip --command=.venv/bin/python

``module_5/coverage_summary.txt``, ``module_5/snyk-analysis.png``, and
``module_5/actions-success.png`` record verified runs. They are snapshots, not
refreshed by documentation builds. Rerun checks and refresh the corresponding
evidence after relevant changes. ``module_5/dependency.svg`` records the internal
graph; the README documents its complete pydeps command.
