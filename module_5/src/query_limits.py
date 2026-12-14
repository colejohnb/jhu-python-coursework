"""Bound result sizes without changing the rows used in aggregate calculations."""

DEFAULT_LIMIT = 100
MAX_LIMIT = 100


def clamp_limit(value=DEFAULT_LIMIT):
    """Clamp integer limits to 1–100; invalid types/text use the default.

    Only integers and integer strings are accepted. Booleans, floats, and
    SQL-like strings are invalid rather than being silently coerced.
    """
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        return DEFAULT_LIMIT
    try:
        return max(1, min(int(value), MAX_LIMIT))
    except ValueError:
        return DEFAULT_LIMIT
