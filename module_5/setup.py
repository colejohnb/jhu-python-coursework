"""Install the existing flat source layout for editable coursework development."""

from pathlib import Path

from setuptools import setup


ROOT = Path(__file__).resolve().parent
RUNTIME_REQUIREMENTS = (
    (ROOT / "requirements.txt").read_text(encoding="utf-8").split("# Tests", 1)[0]
)
setup(
    name="jhu-gradcafe-module5",
    version="0.1.0",
    description="GradCafe analytics coursework: software assurance and secure SQL",
    python_requires=">=3.14",
    package_dir={"": "src"},
    py_modules=[
        "app", "clean", "database", "load_data", "models",
        "orm_queries", "query_data", "query_limits", "scrape",
    ],
    install_requires=[
        line.strip() for line in RUNTIME_REQUIREMENTS.splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ],
)
