Architecture
============

Layers
------

.. list-table:: Responsibilities
   :header-rows: 1
   :widths: 20 30 50

   * - Layer
     - Files
     - Responsibility
   * - Web
     - ``app.py``, ``templates/index.html``, ``static/style.css``
     - Register routes, enforce busy state, format answers, and render HTML.
   * - Extract and transform
     - ``scrape.py``, ``clean.py``
     - Parse GradCafe HTML; normalize date and original program fields.
   * - Load
     - ``load_data.py``
     - Create the preserved table and insert batches atomically by URL.
   * - Database
     - ``database.py``, ``models.py``
     - Build production URLs from ``DB_*`` or explicit test overrides; map the table.
   * - Analysis
     - ``orm_queries.py``, ``query_data.py``
     - Implement the eleven analysis questions using ORM expressions or raw SQL.

Data flow
---------

.. code-block:: text

   POST /pull-data -> busy gate -> background scraper -> parsed records
                                       |
                               clean fields in loader
                                       |
                          PostgreSQL batch transaction
                                       |
                            completion / clear busy
                                       |
   POST /update-analysis -> idle gate -> ORM queries -> formatted HTML
   GET /analysis or / ----------------> ORM queries -> formatted HTML

The web layer uses the ORM functions. The raw SQL functions remain available
as a command-line analysis implementation. Each call to
:func:`app.get_analysis_results` opens its own session; a session is never shared
between request and scraper threads. Rendering queries committed database data
and does not use an analysis cache.

The loader maps ``applicant_type`` to ``us_or_international`` and maps the
hyphenated LLM keys in the historical JSON to underscore-named database columns.
Freshly scraped records have no LLM enrichment, so those columns remain NULL.
``clean.py`` owns the existing date parsing and original university/program
combination helpers; it does not add a second cleaning pipeline.

Database model
--------------

The ``applicants`` table retains the Module 3 schema:

* ``p_id``: serial primary key.
* ``url``: nullable text with a unique constraint; loader batches skip missing URLs.
* ``date_added``: date.
* ``gpa``, ``gre``, ``gre_v``, ``gre_aw``: double precision.
* ``program``, ``comments``, ``status``, ``term``, ``us_or_international``,
  ``degree``, ``llm_generated_program``, ``llm_generated_university``: text.

The ORM maps this table; importing the model does not create or migrate it.

Dependency injection
--------------------

:func:`app.create_app` accepts configuration plus four optional dependencies:

* ``scraper(max_pages=3, delay=5)`` returns a list of record dictionaries.
* ``loader(records)`` writes the batch and returns the number inserted.
* ``task_runner(task)`` accepts a zero-argument callable. Production starts a
  daemon thread; a test may run it immediately or append it to a list. A
  synchronous runner returns the callback's boolean result: ``False`` lets the
  route return HTTP 500 for a failure already known before responding.
* ``session_factory()`` returns a context-managed database session. Tests may
  supply either a fake or a factory bound to an isolated PostgreSQL schema.

Each app owns its lock and refresh status. Tests can queue a task, assert both
busy responses, invoke the queued callback, and assert recovery without any
sleep or timing assumption. ``app.extensions['refresh_status']`` exposes the
status, and ``app.extensions['session_factory']`` exposes the session factory.

SQL security
------------

SQL values are parameterized. ``query_limits.py`` bounds query limits to 1–100;
invalid inputs use the default. Production configuration requires all five
``DB_*`` variables, while fixtures explicitly inject isolated test URLs.
The production application role has only the required data-access privileges;
temporary schema creation and deletion belong to the separate test role.
