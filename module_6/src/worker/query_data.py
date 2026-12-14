"""Run the raw SQL analyses required for the Module 3 assignment.

This module connects to the PostgreSQL applicants database using psycopg
and answers the required admissions-analysis questions with SQL queries.
Identifiers and filters are fixed, never supplied by callers. Only the result
limit varies: it is clamped to 1–100 and bound separately from the SQL.
Limits apply after aggregation so analysis of the complete dataset is preserved.
Doubled percent signs preserve literal LIKE patterns during parameter binding.
"""

import psycopg
from psycopg import sql


from database import get_connection
from query_limits import DEFAULT_LIMIT, clamp_limit


def question_1(conn, limit=DEFAULT_LIMIT):
    """Count applicant entries for the Fall 2026 term."""
    stmt = sql.SQL("""
        SELECT COUNT(*)
        FROM applicants
        WHERE LOWER(term) = 'fall 2026'
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchone()[0]


def question_2(conn, limit=DEFAULT_LIMIT):
    """Calculate the percentage of classified applicants who are international."""
    stmt = sql.SQL("""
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
        FROM applicants
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchone()[0]


def question_3(conn, limit=DEFAULT_LIMIT):
    """Calculate average GPA and each available GRE score independently."""
    stmt = sql.SQL("""
        SELECT
            AVG(gpa),
            AVG(gre),
            AVG(gre_v),
            AVG(gre_aw)
        FROM applicants
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchone()


def question_4(conn, limit=DEFAULT_LIMIT):
    """Calculate average GPA for American Fall 2026 applicants."""
    stmt = sql.SQL("""
        SELECT AVG(gpa)
        FROM applicants
        WHERE LOWER(term) = 'fall 2026'
          AND LOWER(TRIM(us_or_international)) = 'american'
          AND gpa IS NOT NULL
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchone()[0]


def question_5(conn, limit=DEFAULT_LIMIT):
    """Calculate the acceptance percentage for Fall 2025 entries."""
    stmt = sql.SQL("""
        SELECT
            100.0 * COUNT(*) FILTER (
                WHERE LOWER(status) LIKE 'accepted%%'
            )
            / NULLIF(COUNT(*), 0)
        FROM applicants
        WHERE LOWER(term) = 'fall 2025'
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchone()[0]


def question_6(conn, limit=DEFAULT_LIMIT):
    """Calculate average GPA for accepted Fall 2026 applicants."""
    stmt = sql.SQL("""
        SELECT AVG(gpa)
        FROM applicants
        WHERE LOWER(term) = 'fall 2026'
          AND LOWER(status) LIKE 'accepted%%'
          AND gpa IS NOT NULL
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchone()[0]

def question_7(conn, limit=DEFAULT_LIMIT):
    """Count JHU master's Computer Science applicants using original fields."""
    stmt = sql.SQL("""
        SELECT COUNT(*)
        FROM applicants
        WHERE LOWER(degree) = 'masters'
          AND LOWER(program) LIKE '%%computer science%%'
          AND (
                LOWER(program) LIKE '%%johns hopkins%%'
             OR LOWER(program) LIKE '%%john hopkins%%'
             OR LOWER(program) LIKE '%%jhu%%'
          )
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchone()[0]


def question_8(conn, limit=DEFAULT_LIMIT):
    """Count accepted Fall 2026 CS PhD applicants at the four schools using original fields."""
    stmt = sql.SQL("""
        SELECT COUNT(*)
        FROM applicants
        WHERE LOWER(term) = 'fall 2026'
          AND LOWER(status) LIKE 'accepted%%'
          AND LOWER(degree) = 'phd'
          AND LOWER(program) LIKE '%%computer science%%'
          AND (
                LOWER(program) LIKE '%%georgetown%%'
             OR LOWER(program) LIKE '%%georgtown%%'
             OR LOWER(program) LIKE '%%massachusetts institute of technology%%'
             OR LOWER(program) LIKE '%%massachussets institute of technology%%'
             OR program ~* '(^|[^[:alnum:]])MIT([^[:alnum:]]|$)'
             OR LOWER(program) LIKE '%%stanford%%'
             OR LOWER(program) LIKE '%%stanf%%'
             OR LOWER(program) LIKE '%%carnegie mellon%%'
             OR LOWER(program) LIKE '%%cmu%%'
          )
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchone()[0]


def question_9(conn, limit=DEFAULT_LIMIT):
    """Repeat Q8 using LLM-generated university and program fields."""
    stmt = sql.SQL("""
        SELECT COUNT(*)
        FROM applicants
        WHERE LOWER(term) = 'fall 2026'
          AND LOWER(status) LIKE 'accepted%%'
          AND LOWER(degree) = 'phd'
          AND LOWER(llm_generated_program) LIKE '%%computer science%%'
          AND (
                LOWER(llm_generated_university) LIKE '%%georgetown%%'
             OR LOWER(llm_generated_university) LIKE '%%massachusetts institute of technology%%'
             OR LOWER(llm_generated_university) = 'mit'
             OR LOWER(llm_generated_university) LIKE '%%stanford%%'
             OR LOWER(llm_generated_university) LIKE '%%carnegie mellon%%'
          )
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchone()[0]



def question_10(conn, limit=DEFAULT_LIMIT):
    """Calculate the percentage of Fall 2026 applicants applying to PhD programs."""
    stmt = sql.SQL("""
        SELECT
            100.0 * COUNT(*) FILTER (
                WHERE LOWER(TRIM(degree)) = 'phd'
            )
            / NULLIF(COUNT(*), 0)
        FROM applicants
        WHERE LOWER(TRIM(term)) = 'fall 2026'
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchone()[0]


def question_11(conn, limit=DEFAULT_LIMIT):
    """Compare average GPA for accepted and rejected Fall 2026 applicants."""
    stmt = sql.SQL("""
        SELECT
            CASE
                WHEN LOWER(status) LIKE 'accepted%%' THEN 'Accepted'
                WHEN LOWER(status) LIKE 'rejected%%' THEN 'Rejected'
            END AS admission_outcome,
            AVG(gpa) AS average_gpa
        FROM applicants
        WHERE LOWER(TRIM(term)) = 'fall 2026'
          AND gpa IS NOT NULL
          AND (
                LOWER(status) LIKE 'accepted%%'
             OR LOWER(status) LIKE 'rejected%%'
          )
        GROUP BY admission_outcome
        ORDER BY admission_outcome
        LIMIT %s;
    """)
    with conn.cursor() as cur:
        cur.execute(stmt, (clamp_limit(limit),))
        return cur.fetchall()


def main():
    """Run and print the original raw SQL analyses."""
    try:
        with get_connection() as conn:
            fall_2026_count = question_1(conn)
            percent_international = question_2(conn)
            academic_averages = question_3(conn)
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
            print(f"Percent international: {percent_international:.2f}%")

            print("\nQUESTION 3")
            print(f"Average GPA: {academic_averages[0]:.2f}")
            print(f"Average GRE Quantitative: {academic_averages[1]:.2f}")
            print(f"Average GRE Verbal: {academic_averages[2]:.2f}")
            print(f"Average GRE Analytical Writing: {academic_averages[3]:.2f}")

            print("\nQUESTION 4")
            print(
                "Average GPA of American Fall 2026 applicants: "
                f"{american_fall_2026_gpa:.2f}"
            )

            print("\nQUESTION 5")
            print(
                "Fall 2025 acceptance percentage: "
                f"{fall_2025_acceptance:.2f}%"
            )

            print("\nQUESTION 6")
            print(
                "Average GPA of accepted Fall 2026 applicants: "
                f"{accepted_fall_2026_gpa:.2f}"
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
            print(f"Difference: {llm_cs_phd - original_cs_phd:+,}")

            print("\nQUESTION 10")
            print(
                "Percentage of Fall 2026 applicants applying to PhD programs: "
                f"{fall_2026_phd_percent:.2f}%"
            )

            print("\nQUESTION 11")
            print("Average Fall 2026 GPA by admission outcome:")
            for outcome, average_gpa in gpa_by_outcome:
                print(f"{outcome}: {average_gpa:.2f}")

    except psycopg.Error as exc:
        print(f"Database error: {exc}")


if __name__ == "__main__":
    main()
