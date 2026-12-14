Overview and setup
==================

Prerequisites and installation
------------------------------

Use Python 3.14 and PostgreSQL (version 16 is used in CI). Chrome is needed only
for interactive Pull Data operations; tests and documentation need no browser.
Graphviz's ``dot`` executable is required for dependency graph rendering.
Run these commands from ``module_5/``:

.. code-block:: console

   python3.14 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   python -m pip install -e .
   python -m pip check

Alternatively, with uv installed, use ``uv venv --python 3.14 .venv``, activate
it, then run ``uv pip install -r requirements.txt``, ``uv pip install -e .``,
and ``uv pip check``. Use one installation method. The README contains both
complete fresh-install paths. Keep the checkout for the editable installation.

Production database configuration
---------------------------------

Export all five variables privately in the shell that starts Flask:

* ``DB_HOST``: PostgreSQL host.
* ``DB_PORT``: integer port from 1 to 65535.
* ``DB_NAME``: application database, such as ``module5``.
* ``DB_USER``: least-privilege application role, such as ``module5_app``.
* ``DB_PASSWORD``: that role's password.

``.env.example`` contains placeholders, not credentials. The application does
not automatically load a .env file. Never commit real credentials. URL
construction preserves special characters in passwords without manual encoding.
Production ignores the ``DATABASE_URL`` environment variable.

An administrator provisions the ``applicants`` table and grants the application
role database CONNECT, schema USAGE, table SELECT/INSERT, and ID-sequence
USAGE/SELECT. Do not grant the application role ownership, DROP, ALTER, or
schema creation privileges. The loader's table-creation CLI is an administrative
setup path; normal Flask startup uses the provisioned table. The historical
dataset is ``module_5/llm_extend_applicant_data.json``; repeated loads skip
existing URLs. The app factory does not create tables.

Run the application
-------------------

After setting the five ``DB_*`` variables, from ``module_5/`` run:

.. code-block:: console

   python -m flask --app app:create_app run

Visit ``http://127.0.0.1:5000/analysis``; ``/`` is also supported. Keep the
development server local. Pull Data starts a background thread and may require
manual Chrome verification and a terminal Enter keypress. Acceptance returns
HTTP 202 JSON. Reload the analysis page to see status, then use Update Analysis
to requery the database. There is no automatic navigation or polling.

Test database configuration
---------------------------

Have a test role provision a dedicated database once. With local PostgreSQL
configured to use your operating-system role, run:

.. code-block:: console

   createdb module5_pytest
   DATABASE_URL='postgresql:///module5_pytest' pytest -c pytest.ini

For other PostgreSQL installations, use the test role's connection settings.
Keep credentials private. Fixtures read ``DATABASE_URL`` and explicitly inject
URLs for unique temporary schemas; this variable does not configure production.
The test role needs permission to create and drop those schemas, independently
of the production application role. Never load application data into this test
database. See :doc:`testing` for coverage and isolation details.
