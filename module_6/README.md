# Module 6: Deploy Anywhere

Four services run this GradCafe application: Flask web, a Python worker,
PostgreSQL 16, and RabbitMQ 4 with its management UI. Web requests enqueue
work; the worker changes data. The existing applicants schema and eleven
analysis questions are preserved.

## Clean setup

Install Docker Desktop/Engine with the Compose plugin. Verify `docker version`
and `docker compose version`. Run these commands from `module_6/`:

The commands below build from local source. To use the published `v1` images
instead, configure `.env` as described below and follow the registry startup
instructions in the final section rather than running `up --build`.

```sh
cp .env.example .env
# Edit .env: replace all placeholder credentials and keep the URL credentials
# consistent with DB_USER/DB_PASSWORD and RABBITMQ_USER/RABBITMQ_PASSWORD.
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs worker
```

Use service names `db` and `rabbitmq` inside the URLs. Percent-encode reserved
characters in URL usernames/passwords. Never commit `.env`. `DATABASE_URL`
connects the applications to PostgreSQL; DB_NAME/DB_USER/DB_PASSWORD initialize
the official PostgreSQL image. `RABBITMQ_URL` connects both applications to the
broker; RABBITMQ_USER/RABBITMQ_PASSWORD initialize its account.

Visit http://localhost:8080/analysis and http://localhost:15672. Log into
RabbitMQ with your configured account. PostgreSQL and AMQP are not published to
the host. Compose provides a private bridge with outbound access for scraping.
Web and worker run as non-root users; debug mode is disabled.

The worker runs `src/db/load_data.py` before consuming tasks. On a fresh named
PostgreSQL volume it loads 30,000 records from `src/data/applicant_data.json`.
The data mount is read-only. Startup health checks gate web until the database,
broker and consumer are ready. Reinitialization ignores existing URLs and
preserves the watermark. The actual ID sequence is `public.applicants_p_id_seq`.

## Task buttons and message flow

Both form actions return HTTP 202 JSON on broker-confirmed enqueueing, or HTTP
503 when publishing fails. Reload `/analysis` after processing to see results.
The page displays queued status; it does not poll for completion.

- Pull Data publishes `scrape_new_data` with max_pages=3 and delay=5.
- Update Analysis publishes `recompute_analytics` with an empty payload. The
  worker computes the eleven analyses and atomically stores `analytics_summary`.
  Web displays that summary, falling back to its original ORM queries before
  the first recomputation. Inserting applicants invalidates the old summary.

The durable direct exchange is `tasks`; routing key `tasks` binds durable queue
`tasks_q`. Messages are persistent JSON with `kind`, UTC ISO `ts`, and `payload`.
Publisher confirms are enabled. The consumer uses manual ACKs and prefetch=1.
Every valid message runs inside a DB transaction; ACK follows commit. Errors
roll back and NACK without requeue. Malformed/unknown tasks are rejected without
an infinite loop. Transport failures retry every three seconds. Failed tasks
are discarded and need resubmission; no dead-letter infrastructure is added.

The single-row `scrape_watermark.last_seen_url` initially points to
https://www.thegradcafe.com/result/1020482. Pulls start at the newest page and
stop before the old marker. Inserts and safe marker advancement share a
transaction. URL uniqueness remains a second deduplication safeguard. A pull
that reaches max_pages before the old marker inserts its bounded batch but
retains the marker. Repeated three-page pulls may revisit the same pages; use
a larger supported max_pages (up to 100) if a backlog requires it. A missing
marker also remains unchanged. Do not advance across unvisited records.

Live scraping needs outbound GradCafe access. Verification/error pages fail
rather than being treated as successful empty pulls. Chromium runs headlessly
without terminal prompts. Deterministic test results are not proof that live
GradCafe accepts this browser. No verification bypass is implemented.

## Build local images

From `module_6/`:

```sh
docker build -t module6-web:local src/web
docker build -f src/worker/Dockerfile -t module6-worker:local .
```

The worker build context includes DB/data assets; web uses only web assets.
Individual containers require reachable PostgreSQL and RabbitMQ configured
through their environment. The supported full startup is Compose.

For local source builds with Compose, leave `WEB_IMAGE` and `WORKER_IMAGE`
unset in `.env`, or set them to `module6-web:local` and `module6-worker:local`.
Then `docker compose up --build -d` builds and runs the local images.

## Tests, lint and documentation

Create a fresh Python 3.14 environment and install the complete developer
requirements. Run against a dedicated PostgreSQL database whose name ends in
`_test` or `_pytest` (not the application database). Fixtures create/drop only
unique temporary schemas; automated tests block external Python network and
browser startup and use local HTML/fake browser fixtures.

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip install -e .
DATABASE_URL=postgresql:///module6_pytest .venv/bin/python -m pytest
PYTHONPATH=src/web .venv/bin/python -m pylint src/web --fail-under=10
PYTHONPATH=src/worker:src/db .venv/bin/python -m pylint src/worker src/db --fail-under=10
.venv/bin/python -m sphinx -b html -W --keep-going docs docs/_build/html
```

On Windows set PYTHONPATH with the platform path separator. Pytest enforces
100% statement coverage over all source files. Each independently deployed
service is linted with its own module search path. Repository-level
`.github/workflows/ci.yml` runs Module 6 pytest/lint; existing Module 5 security
and graph checks remain separate. See `docs/testing.rst` for details.

## Persistence and shutdown

```sh
docker compose down
# Only for disposable test data: deletes the named data volumes.
docker compose down --volumes
```

Normal `down` retains PostgreSQL and RabbitMQ state. Image tags pin major base
versions and direct Python dependencies; this is not a full transitive lockfile.
The course bootstrap uses the configured PostgreSQL administrator account;
separate production-role provisioning is outside this assignment setup.

## Published Docker Hub images and submission

GitHub: https://github.com/colejohnb/jhu-python-coursework (private, as supplied).

Both Module 6 service images are published in public Docker Hub repositories:

| Service | Published image | Docker Hub repository |
|---|---|---|
| Web | `colejohnb/module_6-web:v1` | [colejohnb/module_6-web](https://hub.docker.com/r/colejohnb/module_6-web) |
| Worker | `colejohnb/module_6-worker:v1` | [colejohnb/module_6-worker](https://hub.docker.com/r/colejohnb/module_6-worker) |

Pull the published images without building them locally:

```sh
docker pull colejohnb/module_6-web:v1
docker pull colejohnb/module_6-worker:v1
```

To run the published images together with PostgreSQL and RabbitMQ, use the
`module_6/` checkout for its Compose configuration and read-only DB/data mounts.
Prepare `.env` using the clean setup instructions, replace its credential
placeholders, and set these image references in `.env`:

```dotenv
WEB_IMAGE=colejohnb/module_6-web:v1
WORKER_IMAGE=colejohnb/module_6-worker:v1
```

From `module_6/`, validate, pull, and start the stack using those images:

```sh
docker compose config --quiet
docker compose pull web worker db rabbitmq
docker compose up --no-build -d
docker compose ps
docker compose logs worker
```

Visit http://localhost:8080/analysis and http://localhost:15672. The existing
initialization and health checks still apply. `--no-build` runs the pulled
`v1` images; it does not rebuild them from source. To switch back to local
development, restore the local image settings described above and use
`docker compose up --build -d`.

## Revised Pull Data control

Build from source for this revision. The previously published v1 images predate
the page field. Choose 1–100 pages in the form (default 3). A form POST to
`/pull-data` sends `max_pages`. Invalid or repeated values return 400 before
publication. The publisher and worker validate the integer independently.
The worker can stop earlier at the last recorded URL. Update Analysis only
queues recomputation.
