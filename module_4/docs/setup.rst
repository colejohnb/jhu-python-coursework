Overview and setup
======================

Prerequisites
-----------------

Use Python 3.14 and a running PostgreSQL server (version 16 is used in CI).
PostgreSQL command-line tools such as ``createdb`` and ``psql`` must be on your
PATH for the setup commands below. The example Unix commands assume your local
PostgreSQL role matches your operating-system account and can create databases.
If your installation requires a different role, host, or password, use its
connection settings instead.

Run commands from the repository root, not from ``module_4``:

.. code-block:: console

   python3.14 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r module_4/requirements.txt

If the root ``.venv`` already exists, activate it instead of recreating it.
Dependencies include Flask, SQLAlchemy, psycopg, Beautiful Soup, Selenium,
pytest, pytest-cov, and Sphinx. Chrome is needed only for an actual interactive
Pull Data operation; tests and documentation builds need no browser.

Database setup
------------------

Create a separate application database once, preserving the existing Module 3
database and its data:

.. code-block:: console

   createdb module4
   export DATABASE_URL='postgresql:///module4'
   python module_4/src/load_data.py

The loader creates ``applicants`` if necessary and reads the historical dataset
at ``module_4/llm_extend_applicant_data.json``. Running it again skips existing
URLs. A newly created empty database needs table initialization before page
requests; the app factory does not create tables.

``DATABASE_URL`` is the single database configuration mechanism. Both
``postgresql://`` and ``postgresql+psycopg://`` forms are accepted; SQLAlchemy and
psycopg use the same resolved database. For a server requiring authentication,
the shape is ``postgresql://USER:PASSWORD@HOST:5432/DATABASE``. Substitute actual
values outside the repository and URL-encode reserved characters in credentials.
Legacy ``DB_NAME``, ``DB_USER``, ``DB_HOST``, and ``DB_PORT`` variables are not used.

Tests or other callers can override the environment when constructing an app:

.. code-block:: python

   from app import create_app  # module_4/src must be on the import path

   application = create_app({"DATABASE_URL": "postgresql:///module4_pytest"})

The URL is resolved when the app is created. Changing the environment afterward
does not retarget that existing app.

Run the application
-----------------------

.. code-block:: console

   export DATABASE_URL='postgresql:///module4'
   python module_4/src/app.py

Visit ``http://127.0.0.1:5000/analysis``; ``/`` is also supported. The development
entry point enables debug mode with the reloader disabled. Keep it local.

**Pull Data** starts a background thread. The real scraper opens Chrome and may
require manual site verification and an Enter keypress in the terminal. The
POST response is HTTP 202 with ``{"ok": true}``, which the browser displays as
JSON. Open ``http://127.0.0.1:5000/analysis`` again to see the current status.
After the operation finishes, reload that page, then use **Update Analysis**
to requery and render the database results. There is no automatic browser
navigation or polling.

Run the full test suite
---------------------------

Create the dedicated test database once:

.. code-block:: console

   createdb module4_pytest
   export DATABASE_URL='postgresql:///module4_pytest'
   export PYTEST_ADDOPTS='-c module_4/pytest.ini'
   pytest -m "web or buttons or analysis or db or integration"

The test role must be able to create and drop schemas in that database. Fixtures
create the table in a separate schema for every database test; do not load the
historical dataset into the test database. Restore the application
``DATABASE_URL`` before starting Flask again. See :doc:`testing` for isolation
and coverage details.
