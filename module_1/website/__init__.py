"""Application factory for the personal developer website."""

from flask import Flask

from . import pages


def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__)

    # Register the pages Blueprint so its routes are available to the app.
    app.register_blueprint(pages.bp)

    return app