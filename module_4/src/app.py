"""Render admissions analyses and run injectable background data refreshes."""

from threading import Lock, Thread

from flask import Flask, render_template

from load_data import insert_records
from database import create_session_factory, database_url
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


def format_average(value):
    """Display missing averages distinctly from a measured zero."""
    return "N/A" if value is None else f"{value:.2f}"


def get_analysis_results(session_factory):
    """Query PostgreSQL and return all eleven analysis results."""

    with session_factory() as session:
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
        "q2": f"{q2 if q2 is not None else 0:.2f}%",
        "q3_gpa": format_average(gpa),
        "q3_gre_q": format_average(gre_q),
        "q3_gre_v": format_average(gre_v),
        "q3_gre_aw": format_average(gre_aw),
        "q4": format_average(q4),
        "q5": f"{q5 if q5 is not None else 0:.2f}%",
        "q6": format_average(q6),
        "q7": f"{q7:,}",
        "q8": f"{q8:,}",
        "q9": f"{q9:,}",
        "q9_difference": f"{q9 - q8:+,}",
        "q10": f"{q10 if q10 is not None else 0:.2f}%",
        "q11_accepted": (
            format_average(q11_values.get("Accepted"))
        ),
        "q11_rejected": (
            format_average(q11_values.get("Rejected"))
        ),
    }


def start_background_task(task):
    """Start the production refresh in a background daemon thread."""
    Thread(target=task, daemon=True).start()


def create_app(config=None, *, scraper=None, loader=None, task_runner=None,
               session_factory=None):
    """Build an independent app with optional test dependencies.

    Config may override DATABASE_URL. A task runner accepts a zero-argument
    callable and either starts it or queues it for explicit execution in tests.
    A synchronous runner returns the callback result so known failures can
    produce an error response before the request completes.
    Each analysis call opens its own session; no session crosses threads.
    """
    app = Flask(__name__)
    app.config.from_mapping(config or {})
    url = database_url(app.config.get("DATABASE_URL"))
    app.config["DATABASE_URL"] = url.render_as_string(hide_password=False)
    sessions = session_factory if session_factory is not None else create_session_factory(url)
    scrape_records = scraper if scraper is not None else refresh_pages
    run_task = task_runner if task_runner is not None else start_background_task

    def default_loader(records):
        """Keep refresh writes on the database selected by this app."""
        return insert_records(records, database_url=url)

    load = loader if loader is not None else default_loader
    lock = Lock()
    status = {"running": False, "message": "No data retrieval is currently running."}
    app.extensions["refresh_status"] = status
    app.extensions["session_factory"] = sessions

    def run_data_refresh():
        """Load scraped records and clear busy state even when retrieval fails."""
        message = "Data retrieval was interrupted before completion."
        try:
            records = scrape_records(max_pages=3, delay=5)
            inserted = load(records)
            message = (
                f"Data retrieval complete. {len(records)} records were "
                f"retrieved and {inserted} new records were added."
            )
            return True
        except Exception as error:
            message = f"Data retrieval failed: {error}"
            return False
        finally:
            with lock:
                status["running"] = False
                status["message"] = message

    def render_analysis():
        """Render fresh query results and a consistent status snapshot."""
        results = get_analysis_results(sessions)
        with lock:
            snapshot = status.copy()
        return render_template("index.html", results=results, refresh_status=snapshot)

    @app.route("/")
    @app.route("/analysis")
    def index():
        """Display all eleven analyses at either supported page URL."""
        return render_analysis()

    @app.post("/pull-data")
    def pull_data():
        """Reserve the refresh before scheduling work, or reject a busy pull."""
        with lock:
            if status["running"]:
                return {"busy": True}, 409
            status.update(running=True, message="Starting GradCafe data retrieval...")
        try:
            if run_task(run_data_refresh) is False:
                return {"error": "Data retrieval failed."}, 500
        except Exception as error:
            with lock:
                status.update(running=False, message=f"Data retrieval failed: {error}")
            return {"error": "Unable to start data retrieval."}, 500
        return {"ok": True}, 202

    @app.post("/update-analysis")
    def update_analysis():
        """Requery only when idle, keeping the check and query synchronized."""
        with lock:
            if status["running"]:
                return {"busy": True}, 409
            # Holding the lock prevents a pull from starting between the gate
            # and the analysis queries. Rejected requests execute no queries.
            results = get_analysis_results(sessions)
            status["message"] = "Analysis updated from PostgreSQL."
            snapshot = status.copy()
        return render_template("index.html", results=results, refresh_status=snapshot)

    return app


if __name__ == "__main__":
    create_app().run(debug=True, use_reloader=False)
