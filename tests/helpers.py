"""Helpers shared by tests (fixtures live in conftest.py)."""


def flat(output):
    """Collapse whitespace so assertions survive terminal line wrapping."""
    return " ".join(output.split())
