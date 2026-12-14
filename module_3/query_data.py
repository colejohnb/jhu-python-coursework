"""Run the raw SQL analyses required for the Module 3 assignment.

This module connects to the PostgreSQL applicants database using psycopg
and answers the required admissions-analysis questions with SQL queries.
"""

from display import decimal
import os

import psycopg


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


def question_1(conn):
    """Count applicant entries for the Fall 2026 term."""
    sql = """
        SELECT COUNT(*)
        FROM applicants
        WHERE LOWER(term) = 'fall 2026';
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]


def question_2(conn):
    """Calculate the percentage of classified applicants who are international."""
    sql = """
        SELECT
            100.0 * COUNT(*) FILTER (
                WHERE LOWER(TRIM(us_or_international)) = 'international'
            )
            / NULLIF(
                COUNT(*) FILTER (
                    WHERE us_or_international IS NOT NULL
                      AND TRIM(us_or_international) <> ''
                ),
                0
            )
        FROM applicants;
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]


def question_3(conn):
    """Calculate average GPA and each available GRE score independently."""
    sql = """
        SELECT
            AVG(gpa),
            AVG(gre),
            AVG(gre_v),
            AVG(gre_aw)
        FROM applicants;
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()


def question_4(conn):
    """Calculate average GPA for American Fall 2026 applicants."""
    sql = """
        SELECT AVG(gpa)
        FROM applicants
        WHERE LOWER(term) = 'fall 2026'
          AND LOWER(TRIM(us_or_international)) = 'american'
          AND gpa IS NOT NULL;
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]


def question_5(conn):
    """Calculate the acceptance percentage for Fall 2025 entries."""
    sql = """
        SELECT
            100.0 * COUNT(*) FILTER (
                WHERE LOWER(status) LIKE 'accepted%'
            )
            / NULLIF(COUNT(*), 0)
        FROM applicants
        WHERE LOWER(term) = 'fall 2025';
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]


def question_6(conn):
    """Calculate average GPA for accepted Fall 2026 applicants."""
    sql = """
        SELECT AVG(gpa)
        FROM applicants
        WHERE LOWER(term) = 'fall 2026'
          AND LOWER(status) LIKE 'accepted%'
          AND gpa IS NOT NULL;
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]

def question_7(conn):
    """Count JHU master's Computer Science applicants using original fields."""
    sql = """
        SELECT COUNT(*)
        FROM applicants
        WHERE LOWER(degree) = 'masters'
          AND LOWER(program) LIKE '%computer science%'
          AND (
                LOWER(program) LIKE '%johns hopkins%'
             OR LOWER(program) LIKE '%john hopkins%'
             OR LOWER(program) LIKE '%jhu%'
          );
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]


def question_8(conn):
    """Count accepted Fall 2026 CS PhD applicants at the four schools using original fields."""
    sql = """
        SELECT COUNT(*)
        FROM applicants
        WHERE LOWER(term) = 'fall 2026'
          AND LOWER(status) LIKE 'accepted%'
          AND LOWER(degree) = 'phd'
          AND LOWER(program) LIKE '%computer science%'
          AND (
                LOWER(program) LIKE '%georgetown%'
             OR LOWER(program) LIKE '%georgtown%'
             OR LOWER(program) LIKE '%massachusetts institute of technology%'
             OR LOWER(program) LIKE '%massachussets institute of technology%'
             OR program ~* '(^|[^[:alnum:]])MIT([^[:alnum:]]|$)'
             OR LOWER(program) LIKE '%stanford%'
             OR LOWER(program) LIKE '%stanf%'
             OR LOWER(program) LIKE '%carnegie mellon%'
             OR LOWER(program) LIKE '%cmu%'
          );
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]


def question_9(conn):
    """Repeat Q8 using LLM-generated university and program fields."""
    sql = """
        SELECT COUNT(*)
        FROM applicants
        WHERE LOWER(term) = 'fall 2026'
          AND LOWER(status) LIKE 'accepted%'
          AND LOWER(degree) = 'phd'
          AND LOWER(llm_generated_program) LIKE '%computer science%'
          AND (
                LOWER(llm_generated_university) LIKE '%georgetown%'
             OR LOWER(llm_generated_university) LIKE '%massachusetts institute of technology%'
             OR LOWER(llm_generated_university) = 'mit'
             OR LOWER(llm_generated_university) LIKE '%stanford%'
             OR LOWER(llm_generated_university) LIKE '%carnegie mellon%'
          );
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]



def question_10(conn):
    """Calculate the percentage of Fall 2026 applicants applying to PhD programs."""
    sql = """
        SELECT
            100.0 * COUNT(*) FILTER (
                WHERE LOWER(TRIM(degree)) = 'phd'
            )
            / NULLIF(COUNT(*), 0)
        FROM applicants
        WHERE LOWER(TRIM(term)) = 'fall 2026';
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchone()[0]


def question_11(conn):
    """Compare average GPA for accepted and rejected Fall 2026 applicants."""
    sql = """
        SELECT
            CASE
                WHEN LOWER(status) LIKE 'accepted%' THEN 'Accepted'
                WHEN LOWER(status) LIKE 'rejected%' THEN 'Rejected'
            END AS admission_outcome,
            AVG(gpa) AS average_gpa
        FROM applicants
        WHERE LOWER(TRIM(term)) = 'fall 2026'
          AND gpa IS NOT NULL
          AND (
                LOWER(status) LIKE 'accepted%'
             OR LOWER(status) LIKE 'rejected%'
          )
        GROUP BY admission_outcome
        ORDER BY admission_outcome;
    """
    with conn.cursor() as cur:
        cur.execute(sql)
        return cur.fetchall()


def main():
    try:
        with get_connection() as conn:
            fall_2026_count = question_1(conn)
            percent_international = question_2(conn)
            avg_gpa, avg_gre, avg_gre_v, avg_gre_aw = question_3(conn)
            american_fall_2026_gpa = question_4(conn)
            fall_2025_acceptance = question_5(conn)
            accepted_fall_2026_gpa = question_6(conn)
            jhu_cs_masters = question_7(conn)
            original_cs_phd = question_8(conn)
            llm_cs_phd = question_9(conn)
            fall_2026_phd_percent = question_10(conn)
            gpa_by_outcome = question_11(conn)

            print("QUESTION 1")
            print(f"Fall 2026 applicant count: {fall_2026_count:,}")

            print("\nQUESTION 2")
            print(f"Percent international: {decimal(percent_international, '%')}")

            print("\nQUESTION 3")
            print(f"Average GPA: {decimal(avg_gpa)}")
            print(f"Average GRE Quantitative: {decimal(avg_gre)}")
            print(f"Average GRE Verbal: {decimal(avg_gre_v)}")
            print(f"Average GRE Analytical Writing: {decimal(avg_gre_aw)}")

            print("\nQUESTION 4")
            print(
                "Average GPA of American Fall 2026 applicants: "
                f"{decimal(american_fall_2026_gpa)}"
            )

            print("\nQUESTION 5")
            print(
                "Fall 2025 acceptance percentage: "
                f"{decimal(fall_2025_acceptance, '%')}"
            )

            print("\nQUESTION 6")
            print(
                "Average GPA of accepted Fall 2026 applicants: "
                f"{decimal(accepted_fall_2026_gpa)}"
            )

            print("\nQUESTION 7")
            print(
                "JHU master's Computer Science applicant count: "
                f"{jhu_cs_masters:,}"
            )

            print("\nQUESTION 8")
            print(f"Original-field count: {original_cs_phd:,}")

            print("\nQUESTION 9")
            print(f"Original-field count: {original_cs_phd:,}")
            print(f"LLM-field count: {llm_cs_phd:,}")
            difference = llm_cs_phd - original_cs_phd
            print(f"Difference: {difference:+,}")

            print("\nQUESTION 10")
            print(
                "Percentage of Fall 2026 applicants applying to PhD programs: "
                f"{decimal(fall_2026_phd_percent, '%')}"
            )

            print("\nQUESTION 11")
            print("Average Fall 2026 GPA by admission outcome:")
            for outcome, average_gpa in gpa_by_outcome or [("No outcomes", None)]:
                print(f"{outcome}: {decimal(average_gpa)}")

    except psycopg.Error as exc:
        print(f"Database error: {exc}")


if __name__ == "__main__":
    main()
