"""Normalize scraped fields for the preserved PostgreSQL applicants schema.

These helpers perform only the deterministic cleaning used by the loader.
Historical LLM-generated fields come from the supplied JSON dataset; pulling
new pages does not run LLM enrichment.
"""

from datetime import datetime


def parse_date(value):
    """Convert a date such as 'Sep 12, 2026' to a Python date."""
    if not value:
        return None

    try:
        return datetime.strptime(value, "%b %d, %Y").date()
    except ValueError:
        return None


def original_program(record):
    """
    Preserve the original university and program information in the
    assignment's program field.
    """
    university = record.get("university")
    program = record.get("program")

    if university and program:
        return f"{university} {program}"
    return university or program
