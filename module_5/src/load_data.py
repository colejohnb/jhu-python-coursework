"""Create and populate the PostgreSQL applicants table for Module 3.

The initial load uses the cleaned Module 2 JSON data. The module also
provides an insertion function used by the Flask application's Pull Data
workflow to add newly scraped records while avoiding duplicate URLs.
"""

import json
from pathlib import Path

import psycopg


from clean import original_program, parse_date
from database import get_connection


DATA_FILE = Path(__file__).resolve().parents[1] / "llm_extend_applicant_data.json"


def create_table(conn):
    """Create the applicants table if it does not already exist."""
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS applicants (
                p_id SERIAL PRIMARY KEY,
                program TEXT,
                comments TEXT,
                date_added DATE,
                url TEXT UNIQUE,
                status TEXT,
                term TEXT,
                us_or_international TEXT,
                gpa DOUBLE PRECISION,
                gre DOUBLE PRECISION,
                gre_v DOUBLE PRECISION,
                gre_aw DOUBLE PRECISION,
                degree TEXT,
                llm_generated_program TEXT,
                llm_generated_university TEXT
            );
        """)
    conn.commit()


def load_records(conn):
    """Load the cleaned JSON file through the transactional insertion path."""
    with DATA_FILE.open("r", encoding="utf-8") as source:
        records = json.load(source)
    inserted = _insert_records(conn, records)
    print(f"Source records: {len(records):,}")
    print(f"New records inserted: {inserted:,}")
    return inserted


def insert_records(records, database_url=None):
    """Insert a whole batch atomically, skipping missing or duplicate URLs."""
    with get_connection(database_url) as connection:
        return _insert_records(connection, records)


def _insert_records(connection, records):
    """Use a transaction (or savepoint) so a failed batch leaves no partial rows."""
    insert_sql = """
        INSERT INTO applicants (
            program,
            comments,
            date_added,
            url,
            status,
            term,
            us_or_international,
            gpa,
            gre,
            gre_v,
            gre_aw,
            degree,
            llm_generated_program,
            llm_generated_university
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s
        )
        ON CONFLICT (url) DO NOTHING
    """

    inserted = 0

    with connection.transaction():
        with connection.cursor() as cursor:

            for record in records:
                url = record.get("url")

                # A URL is required for reliable duplicate detection.
                if not url:
                    continue

                cursor.execute(
                    insert_sql,
                    (
                        original_program(record),
                        record.get("comments"),
                        parse_date(record.get("date_added")),
                        url,
                        record.get("status"),
                        record.get("term"),
                        record.get("applicant_type"),
                        record.get("gpa"),
                        record.get("gre"),
                        record.get("gre_v"),
                        record.get("gre_aw"),
                        record.get("degree"),
                        record.get("llm-generated-program"),
                        record.get("llm-generated-university"),
                    ),
                )

                # rowcount is 1 for an insertion and 0 when
                # ON CONFLICT skips an existing URL.
                inserted += cursor.rowcount


    return inserted

def main():
    """Create the table, load the source data, and report the final row count."""

    try:
        with get_connection() as conn:
            create_table(conn)
            load_records(conn)

            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM applicants LIMIT 1;")
                total = cur.fetchone()[0]

            print(f"Total records in applicants table: {total:,}")

    except psycopg.Error as exc:
        print(f"Database error: {exc}")


if __name__ == "__main__":
    main()
