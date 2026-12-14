"""Shared formatting for SQL aggregates."""


def decimal(value, suffix=""):
    """Only add units when the aggregate has a denominator."""
    return "N/A" if value is None else f"{value:.2f}{suffix}"
