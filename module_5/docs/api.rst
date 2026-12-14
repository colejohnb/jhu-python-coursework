API reference
=============

The references below are generated from the real modules in ``module_5/src``.
Routes are documented explicitly because their handlers are nested inside the
app factory and are not module-level autodoc members.

Flask application and routes
----------------------------

.. automodule:: app
   :members:

.. list-table:: HTTP interface
   :header-rows: 1
   :widths: 25 35 40

   * - Request
     - Normal response
     - Busy or failure response
   * - ``GET /analysis`` or ``GET /``
     - 200 HTML with fresh analysis results.
     - Reads remain available during a pull.
   * - ``POST /pull-data``
     - 202 JSON ``{"ok": true}`` after accepting the task.
     - 409 JSON ``{"busy": true}`` if a pull is active; 500 JSON
       ``{"error": "Unable to start data retrieval."}`` if scheduling fails.
   * - ``POST /update-analysis``
     - 200 HTML with freshly queried analysis.
     - 409 JSON ``{"busy": true}`` without querying while a pull is active.

A successful pull response acknowledges acceptance, not successful completion.
The browser submits a normal HTML form and displays the JSON response. Open
``/analysis`` again to view status and results; no client-side navigation or
polling is implemented.
A synchronous task runner that reports a scraper/loader failure returns 500
JSON ``{"error": "Data retrieval failed."}``. Background failures occurring
after acceptance cannot change the already-sent 202 response.
Scraper and loader exceptions become a failure status on the page. Both busy
buttons are disabled in rendered HTML, but the server enforces the policy even
for direct POST requests.

``get_analysis_results`` returns template keys ``q1``, ``q2``, ``q3_gpa``,
``q3_gre_q``, ``q3_gre_v``, ``q3_gre_aw``, ``q4``, ``q5``, ``q6``, ``q7``, ``q8``,
``q9``, ``q9_difference``, ``q10``, ``q11_accepted``, and ``q11_rejected``.
Percentage values have two decimals and a percent sign. Missing percentages are
``0.00%``; missing averages are ``N/A``. Each of the eleven analysis cards
contains exactly one ``Answer:`` label. Q3 and Q11 retain metric/outcome
sublabels under their shared answer labels; Q9 groups its count and difference
in one answer area.

Scraping
--------

The parser and file utilities can operate entirely on saved HTML. The capture
functions are interactive Selenium entry points used only for real data pulls.

.. automodule:: scrape
   :members:
   :undoc-members:

Cleaning
--------

The assignment's ``clean.py`` API is provided by the deterministic cleaning
helpers actually used by the Module 5 loader. These functions were extracted
unchanged from ``load_data.py``; importing them from ``load_data`` remains
compatible. Module 2 LLM processing is not a dependency of this application.

.. automodule:: clean
   :members:

Loading
-------

``insert_records`` owns its connection. ``load_records`` accepts a caller-owned
connection. Their shared helper uses a transaction, or a savepoint when the
caller already has a transaction; the caller remains responsible for committing
an enclosing transaction.

.. automodule:: load_data
   :members:

Database configuration
----------------------

Production URLs come from the five ``DB_*`` variables. ``DATABASE_URL`` is
explicitly injected by tests; its environment value is ignored in production.

.. automodule:: database
   :members:

ORM mapping
-----------

.. automodule:: models

.. autoclass:: models.Base

.. autoclass:: models.Applicant

Raw SQL analyses
----------------

.. automodule:: query_data
   :members:

ORM analyses
------------

.. automodule:: orm_queries
   :members:

Query limits
------------

.. automodule:: query_limits
   :members:
