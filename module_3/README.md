# Module 3: Database Queries, SQLAlchemy, and Dynamic Webpages

This project builds on the GradCafe data collected and cleaned in Module 2. The cleaned applicant data is loaded into PostgreSQL and analyzed using both raw SQL and the SQLAlchemy ORM. A Flask application provides a dynamic webpage for viewing the analysis and retrieving newly available GradCafe records.

## Database

The project uses PostgreSQL with a single `applicants` table. Database connection information is read from environment variables rather than storing credentials in the repository.

The initial dataset contains 30,000 GradCafe applicant records. `load_data.py` creates the table when necessary and loads the cleaned JSON data. Applicant URLs are unique, and `ON CONFLICT (url) DO NOTHING` prevents duplicate records when the loader is run more than once.

Run the loader with:

    python module_3/load_data.py

## Raw SQL Analysis

`query_data.py` contains the eleven analyses required for the assignment. The calculations are performed in SQL and executed against PostgreSQL using psycopg.

Run the raw SQL analysis with:

    python module_3/query_data.py

## SQLAlchemy ORM Analysis

`models.py` maps the existing PostgreSQL `applicants` table to the SQLAlchemy `Applicant` model. It does not create a separate database or table.

`orm_queries.py` performs the required ORM analyses using SQLAlchemy expressions rather than raw SQL.

Run the ORM analysis with:

    python module_3/orm_queries.py

The ORM results were checked against the raw SQL results for the equivalent questions.

## Raw SQL vs. SQLAlchemy Example

Question 1 asks how many applicant records are for the Fall 2026 term.

The raw SQL version is:

    SELECT COUNT(*)
    FROM applicants
    WHERE LOWER(term) = 'fall 2026';

The corresponding SQLAlchemy query is:

    stmt = (
        select(func.count())
        .select_from(Applicant)
        .where(func.lower(func.trim(Applicant.term)) == "fall 2026")
    )

Both approaches produce the same result: 29,582 Fall 2026 records. Raw SQL has the advantage of expressing a database query directly and concisely, which makes many analytical queries easy to read and test in PostgreSQL. SQLAlchemy requires more Python syntax, but it integrates queries with Python models and application code without manually constructing SQL strings. This is useful in the Flask application because the same `Applicant` model can be reused throughout the application. Neither approach is inherently better for every task; the appropriate choice depends on whether direct database analysis or integration with application code is more important.

## Flask Application

`app.py` provides a dynamic Flask webpage that retrieves the analysis results from PostgreSQL using the SQLAlchemy `Applicant` model.

Start the application with:

    python module_3/app.py

Then open the local address displayed by Flask in a web browser.

The **Update Analysis** button requeries PostgreSQL and refreshes the displayed analysis without scraping GradCafe.

The **Pull Data** button runs the GradCafe scraper and attempts to add newly available applicant records to PostgreSQL. Duplicate URLs are skipped. Only one retrieval job can run at a time, and the webpage displays the current retrieval status.

## Project Files

- `load_data.py` — creates and loads the PostgreSQL applicants table.
- `query_data.py` — executes the eleven required raw SQL analyses.
- `models.py` — defines the SQLAlchemy `Applicant` ORM model and database session.
- `orm_queries.py` — performs analyses using SQLAlchemy ORM.
- `app.py` — runs the Flask analysis webpage and data-refresh workflow.
- `templates/` — contains the Flask HTML template.
- `static/` — contains the webpage CSS.
- `scrape.py` — GradCafe scraping code used by Pull Data.
- `llm_extend_applicant_data.json` — cleaned Module 2 applicant dataset.
- `query_results.pdf` — documents the SQL questions, queries, results, and explanations.
- `limitations.pdf` — discusses limitations of the GradCafe dataset and analysis.
- `requirements.txt` — Python package requirements.
- `github.txt` — contains the SSH URL for the GitHub repository.

## Security

Database credentials and other secrets should be supplied outside the repository through environment variables. Passwords, API keys, `.env` files, virtual environments, database dumps containing credentials, and other secrets should not be committed to GitHub.
