"""Start the independently containerized Flask web service."""

from app import create_app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=8080, debug=False, use_reloader=False)
