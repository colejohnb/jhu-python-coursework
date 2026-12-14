# Module 2 - Web Scraping

## Student Information

**Name:** John Cole

## Module Information

**Course:** EN.605.256.82.FA26 - Modern Software Concepts
**Module:** Module 2
**Assignment:** Web Scraping
**Due Date:** Sunday at 11:59 PM

---

## Overview

This project collects publicly available graduate admissions results from
The GradCafe and stores the results as structured JSON data.

The project contains two main stages:

1. Scrape and parse at least 30,000 GradCafe applicant records.
2. Standardize program and university names using the instructor-provided
   local TinyLlama cleaning utility.

The final raw/parsed dataset is stored in:

`applicant_data.json`

The final LLM-extended dataset is stored in:

`llm_extend_applicant_data.json`

The original scraped values are preserved for traceability and
reproducibility.

---

## Project Structure

```text
module_2/
├── README.md
├── requirements.txt
├── scrape.py
├── clean.py
├── applicant_data.json
├── llm_extend_applicant_data.json
├── screenshot.jpg
├── raw_html/
└── llm_hosting/
    ├── app.py
    ├── canon_programs.txt
    ├── canon_universities.txt
    ├── requirements.txt
    ├── README.md
    └── sample_data.json
## Score extraction revision

Some saved rows use a single badge such as `GRE 170`, others separate the
label and number. The original exact-string parser found 13 GPAs and one
of each GRE field in 30,000 rows. Re-reading only the first supplemental
detail row in both JSON exports gives 18,108 GPAs, 2,392 GRE, 2,006 GRE V
and 1,887 GRE AW values. The remaining fields stay null. These are reported
values, with no assumptions about score scales. Comments are excluded.
From the repository root run `python -m unittest discover -s module_2`.
Later modules retain their original input snapshots.
