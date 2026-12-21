"""Availability and error contracts for explicit-input execution."""
from typing import Literal, NotRequired, TypedDict

Availability = Literal['AVAILABLE', 'INCOMPLETE', 'INVALID', 'NOT_CONFIGURED',
                       'UNAVAILABLE', 'PARTIAL', 'NOT_REQUESTED']


class StageError(TypedDict):
    stage: str
    code: str
    type: NotRequired[str]
    message: NotRequired[str]
