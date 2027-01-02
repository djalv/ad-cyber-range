"""Whom an AI client works for."""

from enum import StrEnum


class Role(StrEnum):
    """The identities of the assistant, which whoever starts the server chooses."""

    OPERATOR = "operator"
    STUDENT = "student"
