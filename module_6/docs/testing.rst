Testing and assurance
=====================

Install ``requirements.txt`` in a fresh Python 3.14 environment. Set
``DATABASE_URL`` to a dedicated database ending in ``_test`` or ``_pytest``.
Run ``python -m pytest`` from ``module_6/``. Unique temporary schemas isolate
DB tests. Fixtures block live Python network/browser operations. Local HTML
covers parser ordering, duplicate URLs, boundary stopping, rollback and capped
pulls. Messaging tests verify topology, envelope, both handlers, ACK/NACK,
readiness and transport reconnection. They do not claim live GradCafe access.

The five existing markers remain web, buttons, analysis, db and integration.
``pytest.ini`` enforces 100% source statement coverage. Lint each service with
its own source path and ``--fail-under=10`` as documented in the README.
Repository CI runs Module 6 pytest and both lint checks with isolated PostgreSQL.

Build documentation with ``python -m sphinx -b html -W --keep-going docs
docs/_build/html``. Current coverage and lint evidence is recorded during final
verification; old Module 5 evidence is historical and does not validate Module 6.
