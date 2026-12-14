Testing guide
=============

Command and coverage
--------------------

Activate the root virtual environment and run from the repository root:

.. code-block:: console

   export DATABASE_URL='postgresql:///module4_pytest'
   export PYTEST_ADDOPTS='-c module_4/pytest.ini'
   pytest -m "web or buttons or analysis or db or integration"

An equivalent invocation is:

.. code-block:: console

   pytest -c module_4/pytest.ini -m "web or buttons or analysis or db or integration"

The explicit configuration selection matters when running from the repository
root. Its ``--cov=module_4/src`` argument is also relative to that root. The
configuration requests a terminal report with missing lines and
``--cov-fail-under=100``. This is statement coverage, not branch coverage.
Every source module, including scraping utilities and CLI entry points, is
included. Coverage is not manufactured through source exclusions.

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
``test_scrape.py`` and ``test_source_utilities.py``. Shared fixtures are in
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

``.github/workflows/tests.yml`` runs the marked suite on push and pull request
using Ubuntu 24.04, Python 3.14, and a PostgreSQL 16 service with health checks.
The disposable database is named ``module4_pytest`` and is reached at loopback
port 5432. CI selects the same pytest configuration through ``PYTEST_ADDOPTS``.

``module_4/coverage_summary.txt`` and ``module_4/actions_success.png`` record
previous verified runs. They are evidence of those runs, not automatically
refreshed by documentation builds. After source changes, rerun tests and use
fresh evidence when preparing the final submission.
