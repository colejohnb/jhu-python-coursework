# Module 5: GradCafe Software Assurance and Secure SQL

The Flask application displays eleven analyses of PostgreSQL admissions data.
Pull Data scrapes and loads records transactionally, skipping duplicate URLs.
Update Analysis reads the database without scraping. Successful pulls return
HTTP 202 with {"ok": true}; busy pull/update requests return HTTP 409.

## Fresh Install

Use Python 3.14 and run all commands below from `module_5/`:

```bash
cd module_5
```

PostgreSQL must be available separately. Graphviz's `dot` executable is also
required to render the dependency graph; on macOS it can be installed with
`brew install graphviz`. Graphviz is not a Python requirement.

### A. pip + venv

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install -e .
python -m pip check
```

### B. uv

Install the standalone uv tool if it is not already available, for example
with `brew install uv` on macOS. Then:

```bash
uv venv --python 3.14 .venv
source .venv/bin/activate
uv pip install -r requirements.txt
uv pip install -e .
uv pip check
```

Use either fresh-install path, not both on the same environment.
The uv install commands resolve the listed requirements and their transitive
dependencies, then add this project in editable mode.

Direct dependencies are pinned to the verified versions in requirements.txt.
Transitive dependencies are resolved by the installer, so this is not a
complete cross-platform lockfile.

## Packaging

`setup.py` installs the nine top-level Python modules from `src/` without
reorganizing their existing imports. It declares Python 3.14 or newer and
reads the runtime section of requirements.txt; test/documentation/lint tools
are installed separately through the full requirements file.

The supported application installation is editable from this checkout.
It keeps Flask's `src/templates/` and `src/static/` alongside app.py and
retains the loader's checkout-relative dataset path. Do not move or delete
the checkout while using the editable environment. A standalone wheel with
bundled web assets and historical data is not provided by this package.

## Database configuration

Normal application startup requires all five environment variables:

- `DB_HOST`: PostgreSQL host
- `DB_PORT`: integer port from 1 to 65535
- `DB_NAME`: application database
- `DB_USER`: least-privilege application role
- `DB_PASSWORD`: that role's password

`.env.example` contains placeholders only. Export real values privately in
your shell or configure them through your environment; the application does
not automatically load a .env file. Never commit real secrets. .env is ignored
by Git, and URL construction safely handles special characters in passwords.

The existing local application database is module5, with module5_app as the
application role. Its owner/admin provisions the applicants table. The app
role uses SELECT/INSERT on applicants, USAGE/SELECT on its ID sequence, schema
USAGE, and database CONNECT. Do not grant ownership, DROP, or ALTER permissions
to make the app run. The loader's table-creation CLI is an administrative
setup path, not required for normal Flask startup against the provisioned table.

Production ignores the DATABASE_URL environment variable. Explicit URL objects
or strings remain available for internal/test dependency injection.

## Run Flask

After configuring DB_*:

```bash
python -m flask --app app:create_app run
```

Open http://127.0.0.1:5000/analysis (`/` also works). Live Pull Data requires
Chrome/Selenium and may request manual verification in the terminal/browser.
Automated tests never perform those live operations.

## Tests and Pylint

Create a dedicated PostgreSQL test database once with `createdb module5_pytest`
(or have its administrator provision it), then run:

```bash
DATABASE_URL="postgresql:///module5_pytest" pytest
DATABASE_URL="postgresql:///module5_pytest" pytest -m "web or buttons or analysis or db or integration"
pylint src --fail-under=10
```

The five markers cover pages, buttons, formatting, database behavior, and
integration. Fixtures explicitly inject URLs for temporary isolated schemas;
they do not use the application database or change production configuration.
The test role needs permission to create and remove its temporary schemas.
Do not grant those test privileges to the production application role.

pytest.ini enforces 100% source coverage. Pylint must report 10.00/10 without
messages. SQL values remain parameterized, query limits are bounded, and
repeated URLs remain unique.

## Dependency graph

From module_5, with Graphviz installed:

```bash
.venv/bin/pydeps src/app.py --no-config --noshow -T svg -o dependency.svg --max-bacon=0 --reverse --rankdir=LR --only app clean database load_data models orm_queries query_limits scrape
```

dependency.svg shows the Flask entry point's internal imports, with arrows
from importers to dependencies. The standalone query_data.py CLI is outside
that reachable graph.

## Snyk dependency scanning

Install the Snyk CLI separately with Node.js/npm available:

```bash
npm install --global snyk
snyk auth
snyk test --file=requirements.txt --package-manager=pip --command=.venv/bin/python
```

Authenticate locally through `snyk auth` and its browser flow. Do not paste a
token into documentation, command history, screenshots, or tracked files.
The scan uses the installed dependencies in the Module 5 virtual environment.
A nonzero exit status means vulnerabilities were found or the scan failed;
resolve the findings rather than bypassing the check.

## GitHub Actions CI

The repository-root `.github/workflows/ci.yml` runs on both `push` and
`pull_request`, using Ubuntu 24.04 and Python 3.14. Configure a repository
Actions secret named `SNYK_TOKEN` with an appropriate Snyk authentication token;
the workflow supplies it only to the scan step. No credentials belong in YAML.
Fork pull requests do not receive this secret and the required scan fails
when the token is unavailable.

The workflow installs `requirements.txt` and the editable project, checks
installed dependencies, and starts a health-checked PostgreSQL 16 service.
Its disposable `module5_pytest` database is exposed only on runner loopback;
the privileged test role creates and drops isolated schemas and must never
be used as the production application role. Four independent Module 5 jobs run:

- The complete marked pytest suite with `pytest.ini` and 100% source coverage.
- `pylint src --fail-under=10`.
- Graphviz/pydeps graph regeneration, rejecting missing, empty, or invalid SVG.
- Authenticated Snyk scanning of `requirements.txt`.

Any test, coverage, lint, graph, or scan failure fails CI. The separate Module 6 job remains enabled.

## Project layout and evidence

Application modules, templates, and styles are under `src/`; tests are under
`tests/`. `docs/` contains Module 5 Sphinx setup, API, testing, and operational
documentation. Build it from `module_5/` with the environment activated:

```bash
python -m sphinx -b html -W --keep-going docs docs/_build/html
```

`coverage_summary.txt` records the Module 5 pytest run. `dependency.svg` shows
internal imports; `snyk-analysis.png` and `actions-success.png` record successful
security scanning and Module 5 CI. These evidence files are snapshots and must
be refreshed after relevant changes. The final report filename is
`module_5_report.pdf`.

## Provision a fresh application database

From module_5 with the environment active, use a local administrator for
initial setup. Set DB_PASSWORD privately to that account's password first.
The loader creates applicants and loads the JSON before privileges are granted.

```sh
export DB_HOST=127.0.0.1 DB_PORT=5432 DB_NAME=module5 DB_USER=postgres
createdb -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" module5
python src/load_data.py
createuser -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" --login --pwprompt module5_app
psql -h "$DB_HOST" -p "$DB_PORT" -U "$DB_USER" -d module5 -v ON_ERROR_STOP=1 -f grants.sql
export DB_USER=module5_app
unset DB_PASSWORD
```

Set DB_PASSWORD privately to the new login's password before running
`python src/app.py`. The role can read and insert rows and use
`public.applicants_p_id_seq`. Keep schema creation and tests separate.
The eleven raw analyses compose the fixed applicants table with
`sql.Identifier` and bind filter values and bounded limits through psycopg.
