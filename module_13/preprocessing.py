"""Define the pre-decision features shared by training, CLI, and Flask."""

import math
import re
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "cleaned_gradcafe.json"
if not SOURCE.exists():
    SOURCE = HERE.parent / "module_8" / SOURCE.name

LABELS = {"Rejected": 0, "Accepted": 1}
MAX_LENGTH = 256
FIELDS = {
    "Program": "Program", "University": "University", "term": "Term",
    "Degree": "Degree", "US/International": "Citizenship", "GPA": "GPA",
    "GRE": "GRE (as reported)", "GRE V": "GRE V", "GRE AW": "GRE AW",
}
REQUIRED = ("Program", "University", "Degree")
RANGES = {
    "GPA": ((0, 4),), "GRE": ((130, 170), (260, 340)),
    "GRE V": ((130, 170),), "GRE AW": ((0, 6),),
}
CHOICES = {"Degree": ("Master's", "PhD"),
           "US/International": ("American", "International", "Other")}
MISSING = {"", "none", "null", "nan", "unknown", "n/a", "not reported"}
OUTCOME_TEXT = re.compile(
    r"\b(?:accepted|rejected|wait[ -]?listed|interviewed|denied|admitted|offer letter)\b",
    re.I,
)


def text_value(value):
    """Normalize spacing and common missing markers, including pandas nulls."""
    if pd.isna(value):
        return None
    value = " ".join(str(value).split())
    return None if value.casefold() in MISSING else value


def normalize(record, *, strict=False):
    """Validate form fields or replace unsupported historical values with missing."""
    cleaned = {}
    errors = {}
    for field in FIELDS:
        value = text_value(record.get(field))
        if value is not None and field in RANGES:
            try:
                number = float(value)
            except ValueError:
                number = math.nan
            if math.isfinite(number) and any(lo <= number <= hi for lo, hi in RANGES[field]):
                value = number
            else:
                errors[field] = "Enter a score in the supported range or leave this blank."
                value = None
        if value is not None and field in CHOICES:
            value = next((item for item in CHOICES[field] if item.casefold() == value.casefold()), None)
            if value is None:
                errors[field] = "Choose one of the listed options."
        if isinstance(value, str) and field in ("Program", "University", "term"):
            if len(value) > 160 or OUTCOME_TEXT.search(value):
                errors[field] = "Use at most 160 characters and enter only the requested field."
                value = None
        if value is None and field in REQUIRED:
            errors.setdefault(field, "Enter this required field.")
        cleaned[field] = value
    if strict and errors:
        return cleaned, errors
    return cleaned, {field: error for field, error in errors.items() if field in REQUIRED}


def applicant_text(record):
    """Serialize only the allowlisted pre-decision features, in a stable order."""
    parts = []
    for key, label in FIELDS.items():
        value = record[key]
        if pd.isna(value):
            value = "Unknown"
        elif key in RANGES:
            value = f"{value:g}"
        parts.append(f"{label}: {value}")
    return "\n".join(parts)


def load_cohort(path=SOURCE):
    """Filter outcomes and deduplicate by source URL before any split."""
    original = pd.read_json(path)
    original["url"] = original["url"].map(text_value)
    conflicts = original.dropna(subset=["url"]).groupby("url")["outcome"].nunique()
    rows = original.loc[original["outcome"].isin(LABELS) &
                        ~original["url"].isin(conflicts[conflicts > 1].index)]
    rows = rows.loc[rows["url"].isna() | ~rows["url"].duplicated()]
    prepared = []
    for index, record in zip(rows.index, rows.to_dict("records")):
        features, errors = normalize(record)
        if not errors:
            prepared.append(dict(features, source_row=int(index), label=LABELS[record["outcome"]]))
    return len(original), pd.DataFrame(prepared).set_index("source_row")


def partition(cohort):
    """Keep the outer 20% untouched and reserve validation inside the 80%."""
    train, test = train_test_split(
        cohort, test_size=0.2, random_state=42, shuffle=True, stratify=cohort["label"]
    )
    fit, validation = train_test_split(
        train, test_size=0.1, random_state=42, shuffle=True, stratify=train["label"]
    )
    return fit, validation, test


def tokenize(tokenizer, text, **options):
    """Use the same hard truncation limit on both sides of deployment."""
    return tokenizer(text, truncation=True, max_length=MAX_LENGTH, **options)
