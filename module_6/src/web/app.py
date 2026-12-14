"""Render admissions analyses for the independently containerized web service."""

from threading import Lock

from flask import Flask, redirect, render_template, request, url_for
from sqlalchemy import text

from database import create_session_factory, database_url
from publisher import PublishError, publish_task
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


PAGE_CHOICES = {str(i) for i in range(1, 101)}


def format_average(value):
    """Display missing averages distinctly from a measured zero."""
    return "N/A" if value is None else f"{value:.2f}"


def get_analysis_results(session_factory):
    """Query PostgreSQL and return all eleven analysis results."""

    with session_factory() as session:
        cached = session.execute(text(
            "SELECT results FROM analytics_summary WHERE singleton = TRUE"
        )).scalar()
        if cached is not None:
            return format_analysis_results(cached)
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

    return format_analysis_results(results)


def format_analysis_results(results):
    """Format either freshly queried or worker-computed analysis values."""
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


def create_app(config=None, *, session_factory=None):
    """Build the web app with optional database configuration and sessions.

    Each analysis call opens its own session. Data refresh execution belongs
    to the worker and is requested through RabbitMQ.
    """
    app = Flask(__name__)
    app.config.from_mapping(config or {})
    url = database_url(app.config.pop("DATABASE_URL", None))
    session_factory = (
        session_factory if session_factory is not None else create_session_factory(url)
    )
    lock = Lock()
    status = {"running": False, "message": "No data retrieval is currently running."}
    app.extensions["refresh_status"] = status
    app.extensions["session_factory"] = session_factory

    def render_analysis():
        """Render fresh query results and a consistent status snapshot."""
        results = get_analysis_results(session_factory)
        with lock:
            snapshot = status.copy()
        return render_template("index.html", results=results, refresh_status=snapshot)

    def queued_response():
        """Return browser forms to the dashboard while preserving API acceptance."""
        if request.accept_mimetypes.best_match(["application/json", "text/html"]) == "text/html":
            return redirect(url_for("index"), code=303)
        return {"ok": True, "message": "Request queued."}, 202

    @app.route("/")
    @app.route("/analysis")
    def index():
        """Display all eleven analyses at either supported page URL."""
        return render_analysis()

    @app.post("/pull-data")
    def pull_data():
        """Enqueue retrieval work after RabbitMQ confirms publication."""
        if request.is_json:
            data = request.get_json(silent=True)
            pages = data.get("max_pages", 3) if isinstance(data, dict) else None
        else:
            values = request.form.getlist("max_pages") or ["3"]
            value = values[0]
            pages = int(value) if len(values) == 1 and value in PAGE_CHOICES else None
        if isinstance(pages, bool) or not isinstance(pages, int) or not 1 <= pages <= 100:
            return {"error": "Choose a whole number of pages from 1 to 100."}, 400
        try:
            publish_task("scrape_new_data", {"max_pages": pages, "delay": 5})
        except PublishError:
            return {"error": "Unable to queue data retrieval."}, 503
        with lock:
            status["message"] = "Request queued. Data retrieval will run in the background."
        return queued_response()

    @app.post("/update-analysis")
    def update_analysis():
        """Queue summary recomputation instead of doing it in the request."""
        try:
            publish_task("recompute_analytics")
        except PublishError:
            return {"error": "Unable to queue analysis update."}, 503
        with lock:
            status["message"] = "Request queued. Reload after the worker updates the analysis."
        return queued_response()

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=8080, debug=False, use_reloader=False)
