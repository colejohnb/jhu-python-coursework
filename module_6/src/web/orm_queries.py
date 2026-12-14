"""
SQLAlchemy ORM queries for the Module 3 GradCafe analysis.

This module repeats selected analyses from query_data.py using SQLAlchemy
2.x ORM expressions rather than raw SQL or psycopg cursors. All queries
operate on the existing PostgreSQL applicants table through the Applicant
model defined in models.py. Each analysis bounds returned rows to 1–100;
limits do not truncate the input rows used by aggregates.
"""

from sqlalchemy import case, func, or_, select

from database import create_session_factory
from query_limits import DEFAULT_LIMIT, clamp_limit
from models import Applicant


def question_1(session, limit=DEFAULT_LIMIT):
    """Return the number of applicant records for the Fall 2026 term."""

    stmt = (
        # SQLAlchemy generates callable SQL functions through the func proxy.
        select(func.count())  # pylint: disable=not-callable
        .select_from(Applicant)
        .where(func.lower(func.trim(Applicant.term)) == "fall 2026")
    )

    return session.scalar(stmt.limit(clamp_limit(limit)))


def question_4(session, limit=DEFAULT_LIMIT):
    """Return the average GPA of American Fall 2026 applicants."""

    # SQL AVG ignores NULL values, so applicants without a GPA do not
    # contribute to the calculation.
    stmt = select(func.avg(Applicant.gpa)).where(
        func.lower(func.trim(Applicant.term)) == "fall 2026",
        func.lower(func.trim(Applicant.us_or_international)) == "american",
        Applicant.gpa.is_not(None),
    )

    return session.scalar(stmt.limit(clamp_limit(limit)))


def question_5(session, limit=DEFAULT_LIMIT):
    """Return the percentage of Fall 2025 entries that were accepted."""

    # CASE converts each accepted record to 1 and all other statuses to 0.
    # Averaging those values and multiplying by 100 produces a percentage.
    accepted_value = case(
        (func.lower(Applicant.status).like("accepted%"), 1.0),
        else_=0.0,
    )

    stmt = select(100.0 * func.avg(accepted_value)).where(
        func.lower(func.trim(Applicant.term)) == "fall 2025"
    )

    return session.scalar(stmt.limit(clamp_limit(limit)))


def original_university_condition():
    """
    Return ORM conditions matching the four universities required by Q8.

    The original GradCafe data contains several university-name variants
    and misspellings, so the matching rules intentionally recognize those
    variants while remaining limited to the four requested universities.
    """

    program = func.lower(Applicant.program)

    return or_(
        program.like("%georgetown%"),
        program.like("%georgtown%"),
        program.like("%massachusetts institute of technology%"),
        program.like("%massachussets institute of technology%"),
        Applicant.program.op("~*")(
            r"(^|[^[:alnum:]])MIT([^[:alnum:]]|$)"
        ),
        program.like("%stanford%"),
        program.like("%stanf%"),
        program.like("%carnegie mellon%"),
        program.like("%cmu%"),
    )


def question_8(session, limit=DEFAULT_LIMIT):
    """
    Count accepted Fall 2026 Computer Science PhD entries at the four
    specified universities using the original downloaded program field.
    """

    stmt = (
        # SQLAlchemy generates callable SQL functions through the func proxy.
        select(func.count())  # pylint: disable=not-callable
        .select_from(Applicant)
        .where(
            func.lower(func.trim(Applicant.term)) == "fall 2026",
            func.lower(Applicant.status).like("accepted%"),
            func.lower(func.trim(Applicant.degree)) == "phd",
            func.lower(Applicant.program).like("%computer science%"),
            original_university_condition(),
        )
    )

    return session.scalar(stmt.limit(clamp_limit(limit)))


def llm_university_condition():
    """Return ORM conditions matching the four universities in LLM data."""

    university = func.lower(Applicant.llm_generated_university)

    return or_(
        university.like("%georgetown%"),
        university.like("%massachusetts institute of technology%"),
        university == "mit",
        university.like("%stanford%"),
        university.like("%carnegie mellon%"),
    )


def question_9(session, limit=DEFAULT_LIMIT):
    """
    Repeat Q8 using the LLM-generated program and university fields.

    Term, admission status, and degree continue to come from the original
    downloaded data, as required by the assignment.
    """

    stmt = (
        # SQLAlchemy generates callable SQL functions through the func proxy.
        select(func.count())  # pylint: disable=not-callable
        .select_from(Applicant)
        .where(
            func.lower(func.trim(Applicant.term)) == "fall 2026",
            func.lower(Applicant.status).like("accepted%"),
            func.lower(func.trim(Applicant.degree)) == "phd",
            func.lower(Applicant.llm_generated_program).like(
                "%computer science%"
            ),
            llm_university_condition(),
        )
    )

    return session.scalar(stmt.limit(clamp_limit(limit)))


def question_10(session, limit=DEFAULT_LIMIT):
    """Return the percentage of Fall 2026 entries that are PhD applications."""

    # Restrict the denominator to Fall 2026, then encode PhD records as 1
    # and all other degree types as 0 to calculate the percentage.
    phd_value = case(
        (
            func.lower(func.trim(Applicant.degree)) == "phd",
            1.0,
        ),
        else_=0.0,
    )

    stmt = select(100.0 * func.avg(phd_value)).where(
        func.lower(func.trim(Applicant.term)) == "fall 2026"
    )

    return session.scalar(stmt.limit(clamp_limit(limit)))

def question_2(session, limit=DEFAULT_LIMIT):
    """Return the percentage of applicants classified as international."""

    usable = (
        Applicant.us_or_international.is_not(None)
        & (func.trim(Applicant.us_or_international) != "")
    )

    international_value = case(
        (
            func.lower(func.trim(Applicant.us_or_international))
            == "international",
            1.0,
        ),
        else_=0.0,
    )

    stmt = select(100.0 * func.avg(international_value)).where(usable)
    return session.scalar(stmt.limit(clamp_limit(limit)))


def question_3(session, limit=DEFAULT_LIMIT):
    """
    Return average GPA and GRE scores.

    SQL AVG ignores NULL values, so each metric is calculated independently
    from the applicants who supplied that particular value.
    """

    stmt = select(
        func.avg(Applicant.gpa),
        func.avg(Applicant.gre),
        func.avg(Applicant.gre_v),
        func.avg(Applicant.gre_aw),
    )

    return session.execute(stmt.limit(clamp_limit(limit))).one()


def question_6(session, limit=DEFAULT_LIMIT):
    """Return the average GPA of accepted Fall 2026 applicants."""

    stmt = select(func.avg(Applicant.gpa)).where(
        func.lower(func.trim(Applicant.term)) == "fall 2026",
        func.lower(Applicant.status).like("accepted%"),
        Applicant.gpa.is_not(None),
    )

    return session.scalar(stmt.limit(clamp_limit(limit)))


def question_7(session, limit=DEFAULT_LIMIT):
    """
    Count Johns Hopkins master's Computer Science entries using the
    original downloaded program and degree fields.
    """

    program = func.lower(Applicant.program)

    stmt = (
        # SQLAlchemy generates callable SQL functions through the func proxy.
        select(func.count())  # pylint: disable=not-callable
        .select_from(Applicant)
        .where(
            func.lower(func.trim(Applicant.degree)) == "masters",
            program.like("%computer science%"),
            or_(
                program.like("%johns hopkins%"),
                program.like("%john hopkins%"),
                Applicant.program.op("~*")(
                    r"(^|[^[:alnum:]])JHU([^[:alnum:]]|$)"
                ),
            ),
        )
    )

    return session.scalar(stmt.limit(clamp_limit(limit)))


def question_11(session, limit=DEFAULT_LIMIT):
    """
    Return average Fall 2026 GPA grouped by accepted and rejected status.
    """

    outcome = case(
        (
            func.lower(Applicant.status).like("accepted%"),
            "Accepted",
        ),
        (
            func.lower(Applicant.status).like("rejected%"),
            "Rejected",
        ),
    ).label("admission_outcome")

    stmt = (
        select(outcome, func.avg(Applicant.gpa))
        .where(
            func.lower(func.trim(Applicant.term)) == "fall 2026",
            Applicant.gpa.is_not(None),
            or_(
                func.lower(Applicant.status).like("accepted%"),
                func.lower(Applicant.status).like("rejected%"),
            ),
        )
        .group_by(outcome)
        .order_by(outcome)
    )

    return session.execute(stmt.limit(clamp_limit(limit))).all()

def main():
    """Execute and display all ORM analyses required for the assignment."""

    session_factory = create_session_factory()
    with session_factory() as session:
        q1 = question_1(session)
        q4 = question_4(session)
        q5 = question_5(session)
        q8 = question_8(session)
        q9 = question_9(session)
        q10 = question_10(session)

    print("SQLALCHEMY ORM RESULTS")

    print("\nQUESTION 1")
    print(f"Fall 2026 applicant count: {q1:,}")

    print("\nQUESTION 4")
    print(f"Average GPA of American Fall 2026 applicants: {q4:.2f}")

    print("\nQUESTION 5")
    print(f"Fall 2025 acceptance percentage: {q5:.2f}%")

    print("\nQUESTION 8")
    print(f"Original-field count: {q8:,}")

    print("\nQUESTION 9")
    print(f"Original-field count: {q8:,}")
    print(f"LLM-field count: {q9:,}")
    print(f"Difference: {q9 - q8:+,}")

    print("\nQUESTION 10")
    print(
        "Percentage of Fall 2026 applicants applying to PhD programs: "
        f"{q10:.2f}%"
    )


if __name__ == "__main__":
    main()
