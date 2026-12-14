"""Create and populate the PostgreSQL applicants table for Module 3.

The initial load uses the cleaned Module 2 JSON data. The module also
provides an insertion function used by the Flask application's Pull Data
workflow to add newly scraped records while avoiding duplicate URLs.
"""

import json
import os
from datetime import datetime
from pathlib import Path

import psycopg


DATA_FILE = Path(__file__).parent / "llm_extend_applicant_data.json"

DB_NAME = os.getenv("DB_NAME", "module3")
DB_USER = os.getenv("DB_USER", os.getenv("USER"))
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")


def get_connection():
    """Return a connection to the PostgreSQL database."""
    return psycopg.connect(
        dbname=DB_NAME,
        user=DB_USER,
        host=DB_HOST,
        port=DB_PORT,
    )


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


def parse_date(value):
    """Convert a date such as 'Sep 12, 2026' to a Python date."""
    if not value:
        return None

    try:
        return datetime.strptime(value, "%b %d, %Y").date()
    except ValueError:
        return None


def original_program(record):
    """
    Preserve the original university and program information in the
    assignment's program field.
    """
    university = record.get("university")
    program = record.get("program")

    if university and program:
        return f"{university} {program}"
    return university or program


def load_records(conn):
    """Load applicant records from the cleaned Module 2 JSON file."""
    with DATA_FILE.open("r", encoding="utf-8") as f:
        records = json.load(f)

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
        ON CONFLICT (url) DO NOTHING;
    """

    inserted = 0

    with conn.cursor() as cur:
        for record in records:
            cur.execute(
                insert_sql,
                (
                    original_program(record),
                    record.get("comments"),
                    parse_date(record.get("date_added")),
                    record.get("url"),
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

            if cur.rowcount == 1:
                inserted += 1

    conn.commit()

    print(f"Source records: {len(records):,}")
    print(f"New records inserted: {inserted:,}")

def insert_records(records):
    """
    Insert parsed GradCafe records into PostgreSQL.

    Records whose URLs already exist in the applicants table are skipped.
    Newly scraped records do not yet have LLM-generated fields, so those
    database columns remain NULL until separate LLM enrichment occurs.

    Returns the number of newly inserted records.
    """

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

    with get_connection() as connection:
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

        connection.commit()

    return inserted

def main():
    """Create the table, load the source data, and report the final row count."""

    try:
        with get_connection() as conn:
            create_table(conn)
            load_records(conn)

            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM applicants;")
                total = cur.fetchone()[0]

            print(f"Total records in applicants table: {total:,}")

    except psycopg.Error as exc:
        raise SystemExit(f"Database error: {exc}") from exc


if __name__ == "__main__":
    main()
