"""Entry point for the Module 1 personal developer website."""

from website import create_app

# Create the Flask application using the application factory.
app = create_app()


if __name__ == "__main__":
    # Run the local Flask development server on the required port.
    app.run(port=8080, debug=True)