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
        results = {
            "q1": question_1(session),
            "q2": question_2(session),
            "q3": question_3(session),
            "q4": question_4(session),
            "q5": question_5(session),
            "q6": question_6(session),
            "q7": question_7(session),
            "q8": question_8(session),
            "q9": question_9(session),
            "q10": question_10(session),
            "q11": question_11(session),
        }

    gpa, gre_q, gre_v, gre_aw = results["q3"]
    q11_values = dict(results["q11"])

    return {
        "q1": f"{results['q1']:,}",
        "q2": f"{results['q2'] if results['q2'] is not None else 0:.2f}%",
        "q3_gpa": format_average(gpa),
        "q3_gre_q": format_average(gre_q),
        "q3_gre_v": format_average(gre_v),
        "q3_gre_aw": format_average(gre_aw),
        "q4": format_average(results["q4"]),
        "q5": f"{results['q5'] if results['q5'] is not None else 0:.2f}%",
        "q6": format_average(results["q6"]),
        "q7": f"{results['q7']:,}",
        "q8": f"{results['q8']:,}",
        "q9": f"{results['q9']:,}",
        "q9_difference": f"{results['q9'] - results['q8']:+,}",
        "q10": f"{results['q10'] if results['q10'] is not None else 0:.2f}%",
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
    url = database_url(app.config.pop("DATABASE_URL", None))
    session_factory = (
        session_factory if session_factory is not None else create_session_factory(url)
    )
    scraper = scraper if scraper is not None else refresh_pages
    task_runner = task_runner if task_runner is not None else start_background_task

    def default_loader(records):
        """Keep refresh writes on the database selected by this app."""
        return insert_records(records, database_url=url)

    loader = loader if loader is not None else default_loader
    lock = Lock()
    status = {"running": False, "message": "No data retrieval is currently running."}
    app.extensions["refresh_status"] = status
    app.extensions["session_factory"] = session_factory

    def run_data_refresh():
        """Load scraped records and clear busy state even when retrieval fails."""
        message = "Data retrieval was interrupted before completion."
        try:
            records = scraper(max_pages=3, delay=5)
            inserted = loader(records)
            message = (
                f"Data retrieval complete. {len(records)} records were "
                f"retrieved and {inserted} new records were added."
            )
            return True
        # Injected scraper/loader failures must become status, not escape a worker.
        except Exception as error:  # pylint: disable=broad-exception-caught
            message = f"Data retrieval failed: {error}"
            return False
        finally:
            with lock:
                status["running"] = False
                status["message"] = message

    def render_analysis():
        """Render fresh query results and a consistent status snapshot."""
        results = get_analysis_results(session_factory)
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
            if task_runner(run_data_refresh) is False:
                return {"error": "Data retrieval failed."}, 500
        # Any runner startup failure needs the same gate cleanup and HTTP error.
        except Exception as error:  # pylint: disable=broad-exception-caught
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
            results = get_analysis_results(session_factory)
            status["message"] = "Analysis updated from PostgreSQL."
            snapshot = status.copy()
        return render_template("index.html", results=results, refresh_status=snapshot)

    return app


if __name__ == "__main__":
    create_app().run(debug=False, use_reloader=False)
