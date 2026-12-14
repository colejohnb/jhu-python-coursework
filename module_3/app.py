"""
Flask application for the Module 3 GradCafe analysis.

The webpage retrieves analysis results dynamically from PostgreSQL using
the SQLAlchemy Applicant model and ORM query functions. The Pull Data
workflow uses the Module 2 scraper and adds newly available records to
PostgreSQL without duplicating existing URLs.
"""

from threading import Lock, Thread

from sqlalchemy.exc import SQLAlchemyError
from flask import Flask, redirect, render_template, url_for

from display import decimal
from load_data import insert_records
from models import Session
from orm_queries import (
    question_1,
    question_2,
    question_3,
    question_4,
    question_5,
    question_6,
    question_7,
    question_8,
    question_9,
    question_10,
    question_11,
)
from scrape import refresh_pages


app = Flask(__name__)

# Only one data-retrieval job may run at a time.
refresh_lock = Lock()

# The status dictionary lets the webpage tell the user what the
# background retrieval process is currently doing.
refresh_status = {
    "running": False,
    "message": "No data retrieval is currently running.",
}


def get_analysis_results():
    """Query PostgreSQL and return all eleven analysis results."""

    with Session() as session:
        q1 = question_1(session)
        q2 = question_2(session)
        q3 = question_3(session)
        q4 = question_4(session)
        q5 = question_5(session)
        q6 = question_6(session)
        q7 = question_7(session)
        q8 = question_8(session)
        q9 = question_9(session)
        q10 = question_10(session)
        q11 = question_11(session)

    gpa, gre_q, gre_v, gre_aw = q3
    q11_values = {
        outcome: average
        for outcome, average in q11
    }

    return {
        "q1": f"{q1:,}",
        "q2": decimal(q2, '%'),
        "q3_gpa": decimal(gpa),
        "q3_gre_q": decimal(gre_q),
        "q3_gre_v": decimal(gre_v),
        "q3_gre_aw": decimal(gre_aw),
        "q4": decimal(q4),
        "q5": decimal(q5, '%'),
        "q6": decimal(q6),
        "q7": f"{q7:,}",
        "q8": f"{q8:,}",
        "q9": f"{q9:,}",
        "q9_difference": f"{q9 - q8:+,}",
        "q10": decimal(q10, '%'),
        "q11_accepted": decimal(q11_values.get('Accepted')),
        "q11_rejected": decimal(q11_values.get('Rejected')),
    }


def run_data_refresh():
    """
    Retrieve the newest GradCafe pages and add unseen records.

    This function runs in a background thread so the Flask application
    remains available while Selenium is retrieving data.
    """

    try:
        refresh_status["message"] = (
            "Data retrieval is active. Complete any GradCafe "
            "verification in the Chrome window if requested."
        )

        records = refresh_pages(
            max_pages=3,
            delay=5,
        )

        inserted = insert_records(records)

        refresh_status["message"] = (
            f"Data retrieval complete. {len(records)} records were "
            f"retrieved and {inserted} new records were added."
        )

    except Exception:
        app.logger.exception("Data retrieval failed")
        refresh_status["message"] = "Data retrieval failed. Check the connection and retry."

    finally:
        refresh_status["running"] = False
        refresh_lock.release()


@app.route("/")
def index():
    """Display the current GradCafe analysis."""

    try:
        results = get_analysis_results()
    except SQLAlchemyError:
        app.logger.exception("Analysis unavailable")
        return ("Analysis unavailable. Check that PostgreSQL is running and "
                "the applicants table is loaded, then <a href='/'>retry</a>.", 503)

    return render_template(
        "index.html",
        results=results,
        refresh_status=refresh_status,
    )


@app.route("/pull-data", methods=["POST"])
def pull_data():
    """
    Start retrieval of newly available GradCafe records.

    A lock prevents a second scrape from starting while another
    retrieval process is already active.
    """

    if not refresh_lock.acquire(blocking=False):
        refresh_status["message"] = (
            "Data retrieval is already active. "
            "A second retrieval was not started."
        )
        return redirect(url_for("index"))

    refresh_status["running"] = True
    refresh_status["message"] = (
        "Starting GradCafe data retrieval..."
    )

    worker = Thread(
        target=run_data_refresh,
        daemon=True,
    )
    worker.start()

    return redirect(url_for("index"))


@app.route("/update-analysis", methods=["POST"])
def update_analysis():
    """
    Requery PostgreSQL without starting a new scrape.

    This remains available while Pull Data is running.
    """

    if refresh_status["running"]:
        refresh_status["message"] = (
            "Analysis updated from the current database. "
            "Data retrieval is still active."
        )
    else:
        refresh_status["message"] = (
            "Analysis updated from PostgreSQL."
        )

    return redirect(url_for("index"))


if __name__ == "__main__":
    # Disabling the reloader prevents Flask from creating a second
    # process that could interfere with background retrieval state.
    app.run(
        debug=True,
        use_reloader=False,
    )