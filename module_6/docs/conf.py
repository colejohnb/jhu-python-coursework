"""Sphinx configuration for the Module 6 source tree."""

import sys
from pathlib import Path

# Resolve imports from this file so builds do not depend on the working directory.
for directory in ("db", "worker", "web"):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / directory))

project = "Module 6: Deploy Anywhere"
author = "John Cole"
extensions = ["sphinx.ext.autodoc", "sphinx.ext.viewcode"]
root_doc = "index"
exclude_patterns = ["_build", ".DS_Store"]
html_theme = "alabaster"
autodoc_member_order = "bysource"
autodoc_typehints = "none"
