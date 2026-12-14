Application API
===============

``GET /`` and ``GET /analysis`` render eleven analyses (200). Percentages use two
decimals, missing percentages use 0.00%, and missing averages use N/A.
``POST /pull-data`` queues ``scrape_new_data`` with max_pages=3 and delay=5.
``POST /update-analysis`` queues ``recompute_analytics``. Both return 202 JSON
on confirmed publication, or 503 with a generic error on publishing failure.
Reload the analysis page after worker processing; 202 is acceptance, not completion.

Messages have ``kind``, UTC ISO ``ts`` and an object ``payload``. Persistent
messages route through exchange ``tasks`` to queue ``tasks_q`` using key ``tasks``.
Headers are optional. Scrape page limits must be integers 1–100 and delay must be
finite, between 0 and 60 seconds. Recompute uses an empty payload.

Web modules
-----------

.. automodule:: app
   :members:

.. automodule:: publisher
   :members:
   :private-members: _open_channel

Worker and database modules
---------------------------

.. automodule:: consumer
   :members:

.. automodule:: scrape
   :members:

.. automodule:: clean
   :members:

.. automodule:: load_data
   :members:

.. automodule:: query_data
   :members:

.. automodule:: orm_queries
   :members:
