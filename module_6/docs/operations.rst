Operations
==========

Compose waits for healthy DB/broker services, then worker readiness, then web.
Worker startup seeds idempotently. Each valid task uses one PostgreSQL transaction.
Scraping, cleaning or insertion errors roll back and NACK without requeue; failed
tasks are discarded and need resubmission. Malformed tasks are rejected safely.
Broker interruptions reconnect after three seconds. Browser work runs off the
AMQP thread while it services heartbeats.

The worker reads the marker before scraping and stops before reinserting it.
If max_pages is reached first, partial records can commit but the marker stays
unchanged to prevent skipped results. A missing marker remains unchanged too.
Blocked/verification pages fail; no verification bypass is implemented.

``docker compose down`` retains volumes; ``down --volumes`` deletes them and is
appropriate only for disposable verification data. Web recovers stale database
pool connections using pre-ping. Both containers log to standard output.

The course uses a bootstrap administrator role and Chromium's container
``--no-sandbox`` option. Additional production security/operational infrastructure
is not part of this coursework implementation.
