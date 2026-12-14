"""Serve the GradCafe prediction page from a Flask application factory."""

import argparse
from pathlib import Path
from threading import Lock

from flask import Flask, redirect, render_template, request, url_for

from preprocessing import CHOICES, FIELDS, REQUIRED, normalize

MODEL_DIRECTORY = Path(__file__).resolve().parent / "training_run" / "saved_model"


def create_app(config=None, *, predictor=None):
    """Allow tests to inject a predictor and cache the local model per process."""
    app = Flask(__name__)
    app.config.from_mapping(MODEL_DIR=MODEL_DIRECTORY, MAX_CONTENT_LENGTH=16 * 1024)
    app.config.update(config or {})
    load_lock = Lock()

    def get_predictor():
        nonlocal predictor
        with load_lock:
            if predictor is None:
                from inference import Predictor

                predictor = Predictor(Path(app.config["MODEL_DIR"]))
            return predictor

    @app.get("/")
    def index():
        return redirect(url_for("will_you_get_in"))

    @app.route("/will-you-get-in", methods=["GET", "POST"])
    def will_you_get_in():
        values, errors, prediction = {}, {}, None
        status = 200
        if request.method == "POST":
            values = {key: request.form.get(key, "") for key in (*FIELDS, "statement")}
            features, errors = normalize(values, strict=True)
            if errors:
                status = 400
            else:
                try:
                    prediction = get_predictor().predict(features)
                except (OSError, ValueError, RuntimeError):
                    app.logger.exception("Local model prediction failed.")
                    errors["model"] = "The prediction model is temporarily unavailable."
                    status = 503
        return render_template(
            "predict.html", fields=FIELDS, choices=CHOICES, required=REQUIRED,
            values=values, errors=errors, prediction=prediction
        ), status

    @app.errorhandler(413)
    def request_too_large(_error):
        return render_template(
            "predict.html", fields=FIELDS, choices=CHOICES, required=REQUIRED,
            values={}, errors={"model": "The form is too large. Shorten the text and try again."},
            prediction=None
        ), 413

    return app


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--model", type=Path, default=MODEL_DIRECTORY)
    args = parser.parse_args()
    create_app({"MODEL_DIR": args.model}).run(host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
