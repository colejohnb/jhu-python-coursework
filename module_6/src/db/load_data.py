"""Initialize the preserved applicants schema and seed data for Module 6.

The initial load uses the cleaned Module 2 JSON data. The module also
provides an insertion function for worker refreshes, avoiding duplicate URLs.
Run with the worker helpers available on PYTHONPATH.
"""

import json
import sys
from pathlib import Path
from urllib.parse import urlparse

import psycopg


from clean import original_program, parse_date
from database import get_connection


DATA_FILE = Path(__file__).resolve().parents[1] / "data" / "applicant_data.json"


def create_table(conn):
    """Create the applicants and single-row watermark tables if absent."""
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
        cur.execute("""
            CREATE TABLE IF NOT EXISTS scrape_watermark (
                singleton BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK (singleton),
                last_seen_url TEXT NOT NULL
            );
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS analytics_summary (
                singleton BOOLEAN PRIMARY KEY DEFAULT TRUE CHECK (singleton),
                results JSONB NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
            );
        """)
    conn.commit()


def load_records(conn):
    """Load the cleaned JSON file through the transactional insertion path."""
    with DATA_FILE.open("r", encoding="utf-8") as source:
        records = json.load(source)
    with conn.transaction():
        inserted = _insert_records(conn, records)
        initialize_watermark(conn, records)
    print(f"Source records: {len(records):,}")
    print(f"New records inserted: {inserted:,}")
    return inserted


def initialize_watermark(conn, records):
    """Seed the newest known URL without overwriting an existing marker.

    The historical JSON preserves newest-first survey order, as does the
    scraper. Its first usable URL is the last-seen boundary for future pulls.
    Applicant primary keys are insertion IDs, not GradCafe result IDs.
    """
    newest_url = next((record.get("url") for record in records if record.get("url")), None)
    if newest_url is not None:
        with conn.cursor() as cursor:
            cursor.execute("""
                INSERT INTO scrape_watermark (singleton, last_seen_url)
                VALUES (TRUE, %s)
                ON CONFLICT (singleton) DO NOTHING
            """, (newest_url,))


def insert_records(records, database_url=None):
    """Insert a whole batch atomically, skipping missing or duplicate URLs."""
    with get_connection(database_url) as connection:
        return _insert_records(connection, records)


def read_watermark(connection=None):
    """Read last-seen, using the caller's transaction when provided."""
    if connection is None:
        with get_connection() as owned:
            return read_watermark(owned)
    row = connection.execute(
            "SELECT last_seen_url FROM scrape_watermark WHERE singleton = TRUE"
    ).fetchone()
    if row is None:
        raise RuntimeError("Scrape watermark has not been initialized.")
    return row[0]


def insert_incremental(records, expected_watermark, watermark_reached, connection=None):
    """Insert and advance together, using the caller's per-message transaction."""
    if connection is None:
        with get_connection() as owned:
            with owned.transaction():
                return insert_incremental(records, expected_watermark, watermark_reached, owned)
    row = connection.execute(
        "SELECT last_seen_url FROM scrape_watermark WHERE singleton = TRUE FOR UPDATE"
    ).fetchone()
    if row is None or row[0] != expected_watermark:
        raise RuntimeError("Scrape watermark changed; resubmit the task.")
    inserted = _insert_records(connection, records)
    if watermark_reached and records:
        newest = max(records, key=lambda record:
                     int(urlparse(record["url"]).path.rstrip("/").rsplit("/", 1)[1]))
        connection.execute(
            "UPDATE scrape_watermark SET last_seen_url = %s WHERE singleton = TRUE",
            (newest["url"],),
        )
    if inserted:
        connection.execute("DELETE FROM analytics_summary WHERE singleton = TRUE")
    return inserted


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
        sys.exit(1)


if __name__ == "__main__":
    main()
