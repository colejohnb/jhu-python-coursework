Module 5: GradCafe Software Assurance and Secure SQL
====================================================

This application displays eleven analyses of graduate admissions reports from
GradCafe. Flask renders results from PostgreSQL, and a background scraper can
retrieve recent reports and insert new URLs. The project preserves the Module 3
applicants schema and analysis questions while adding an application factory,
deterministic tests, and documentation.

Start with :doc:`setup` for local commands. See :doc:`architecture` for the data
flow and :doc:`operations` for busy-state and transaction rules.

.. toctree::
   :maxdepth: 2
   :caption: Contents

   setup
   architecture
   api
   testing
   operations

Documentation build
-----------------------

From the repository root, with the Module 5 virtual environment activated:

.. code-block:: console

   python -m sphinx -b html -W --keep-going module_5/docs module_5/docs/_build/html

Open ``module_5/docs/_build/html/index.html`` in a browser. The build imports
application modules for autodoc, but does not create an app, connect to
PostgreSQL, scrape pages, or start a browser. No database configuration or authentication is needed to
build the documentation. Generated files are ignored by Git.

This configuration uses Sphinx's built-in Alabaster theme, autodoc, and viewcode.
See the `official autodoc guide
<https://www.sphinx-doc.org/en/master/usage/extensions/autodoc.html>`_ for how
module docstrings become API reference pages.

Indices
-----------

* :ref:`genindex`
* :ref:`modindex`
* :ref:`search`
