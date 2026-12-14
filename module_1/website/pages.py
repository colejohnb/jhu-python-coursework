"""Routes for the personal developer website."""

from flask import Blueprint, current_app, render_template


# Group the website's page routes into a Flask Blueprint.
bp = Blueprint("pages", __name__)


@bp.route("/")
def home():
    """Render the website home page."""
    return render_template("home.html")


@bp.route("/contact")
def contact():
    """Render the contact information page."""
    return render_template("contact.html")


@bp.route("/projects_publications")
@bp.route("/projects")
def projects_publications():
    """Render the projects and publications page."""
    with current_app.open_resource("projects.json") as source:
        projects = current_app.json.load(source)
    return render_template("projects_publications.html", projects=projects)
