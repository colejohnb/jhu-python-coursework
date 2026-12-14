Setup
=====

Install Docker with the Compose plugin. From ``module_6/``, copy
``.env.example`` to ``.env`` and replace all placeholders. Configure
``DATABASE_URL`` with host ``db`` and ``RABBITMQ_URL`` with host ``rabbitmq``.
Keep credentials consistent with the DB and RabbitMQ initialization variables.
Percent-encode URL credentials when needed. Never commit ``.env``.

Run ``docker compose config --quiet`` and ``docker compose up --build -d``.
Visit http://localhost:8080/analysis and http://localhost:15672. PostgreSQL and
AMQP remain internal. Both custom containers use Python 3.14 and non-root users.
The worker initializes schema and 30,000 JSON records before consuming messages.
See ``README.md`` for fresh developer installation and individual image builds.
