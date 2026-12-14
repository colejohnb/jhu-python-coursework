"""Module 6 dependency/package metadata; Docker remains the supported runtime."""
from pathlib import Path
from setuptools import setup

ROOT = Path(__file__).resolve().parent
runtime = (ROOT / "requirements.txt").read_text().split("# Tests", 1)[0]
setup(
    name="jhu-gradcafe-module6", version="0.1.0", python_requires=">=3.14",
    description="GradCafe Flask/RabbitMQ/PostgreSQL microservices",
    package_dir={"": "src"}, packages=["web", "worker", "db"],
    package_data={"web": ["templates/*.html", "static/*"]},
    install_requires=[line.strip() for line in runtime.splitlines()
                      if line.strip() and not line.lstrip().startswith("#")],
)
