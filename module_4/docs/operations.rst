Operational notes and troubleshooting
=========================================

Busy-state policy
---------------------

A pull reserves the app's busy state before scheduling work. A second pull and
an update during that pull both return HTTP 409 with ``{"busy": true}``.
Rejected updates execute no analysis queries. GET requests can still read the
last committed database state.

The refresh callback clears busy state on success or failure. Ordinary scraper
and loader exceptions are recorded in the page status. Interruptions outside
``Exception`` propagate while cleanup uses a fallback message. A task-runner
startup failure clears busy state and returns HTTP 500. With a synchronous
runner, a known scraper/loader failure also returns HTTP 500. A background
failure after acceptance updates status but cannot change the HTTP 202 already
sent to the caller.

The lock and status are per app and per process. The course application uses a
single process; multiple worker processes would not share this gate. Background
daemon jobs are not durable and can stop when the process exits. The page does
not poll for completion, so reload it to see the current status.

Idempotency and transactions
--------------------------------

``url TEXT UNIQUE`` and ``ON CONFLICT (url) DO NOTHING`` prevent duplicate rows
from repeated or overlapping pulls. Missing URLs are skipped because reliable
deduplication requires a URL. Existing matching rows are not updated.

The loader cleans fields as it inserts a batch in one transaction. A failure
on a later row rolls back earlier inserts in that batch; previously committed
batches remain. When supplied a connection already inside a transaction, the
shared helper uses a savepoint and leaves the enclosing commit to the caller.
Table creation is committed separately from record loading.

Invalid or missing dates become NULL. Missing averages render ``N/A`` and
missing percentages render ``0.00%`` on the web page. The preserved command-line
query scripts expect populated data and may not format empty aggregates safely;
use the web page when exploring empty or sparse data.

Troubleshooting
-------------------

.. list-table:: Common problems
   :header-rows: 1
   :widths: 30 70

   * - Symptom
     - Check
   * - ``Set DATABASE_URL`` or unsupported URL error
     - Export the URL in the terminal starting the app. Use PostgreSQL syntax,
       not SQLite or legacy ``DB_*`` variables.
   * - Connection refused or authentication failure
     - Start PostgreSQL; verify host, port, database, role, and credentials.
       Check connectivity with ``psql "$DATABASE_URL"`` when using the plain
       ``postgresql://`` form.
   * - ``relation applicants does not exist``
     - Run ``python module_4/src/load_data.py`` against the intended application
       database. In tests, let the schema fixture initialize tables.
   * - Tests refuse the database
     - Set ``DATABASE_URL`` to a dedicated database ending in ``_test`` or
       ``_pytest``. Do not point fixtures at ``module3`` or an application DB.
   * - Permission denied creating a schema
     - Use a test role that owns the dedicated test database or has the required
       schema creation privileges.
   * - No coverage collected or incorrect imports
     - Activate the root ``.venv``, install the requirements, run from the
       repository root, and select ``-c module_4/pytest.ini``.
   * - Pull appears stuck
     - Check the terminal and Chrome for the scraper's Enter prompt or manual
       verification. Tests replace both interactions. Reload the page to see
       completion; an already-rendered disabled button will not enable itself.
   * - Scraper reports no results
     - The site may return verification content or its HTML may have changed.
       Capture functions stop on invalid result pages rather than bypassing it.
   * - CI database health check fails
     - Inspect service logs and confirm the PostgreSQL image starts, port 5432
       is available, and service/database names match the workflow URL.
   * - Local tests pass but CI fails
     - Check the selected Python, installed dependency versions, DATABASE_URL,
       and working directory. Requirements currently do not pin exact versions.
   * - Autodoc cannot import modules
     - Build using the same virtual environment with requirements installed.
       ``docs/conf.py`` adds the absolute ``module_4/src`` path to ``sys.path``.
   * - Sphinx warning or broken reference
     - Use the strict build command on the home page. Fix the warning before
       accepting the HTML build; ``-W`` treats warnings as failures.
