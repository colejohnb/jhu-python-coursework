Architecture
============

Web publishes both button tasks and reads PostgreSQL. It never scrapes or writes
applicants. Worker consumes the durable direct exchange ``tasks``, queue
``tasks_q``, binding key ``tasks``. Prefetch is one and ACK follows transaction
commit. PostgreSQL and RabbitMQ use official images and persistent named volumes.

The applicant schema is unchanged. ``scrape_watermark`` is the equivalent
last-seen table permitted by the rubric; its single URL row is initialized from
the newest seeded result. ``analytics_summary`` holds the eleven worker-computed
UI analyses. Web falls back to ORM queries before a summary exists. Scraping
invalidates a summary when it inserts data. The worker mounts DB/data source
read-only; its image also includes those files for independent execution.

A bounded scrape keeps the old watermark unless it reaches it. Inserts and safe
advancement are atomic. A concurrent marker change rejects stale progress. A
larger page bound may be needed to process a backlog; no cursor system is added.
