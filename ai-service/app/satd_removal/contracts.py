"""Past-only text contract ported from td360_aux/contracts.py.

Source hashes/mapping: documentations/ai-service/RISK_SOURCE_MAPPING.md.
"""
from dataclasses import dataclass
import hashlib
import math
import re
import unicodedata


def normalized_text(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 4*1024**2:
        raise ValueError('Nonempty bounded text required')
    return ' '.join(unicodedata.normalize('NFC', value).casefold().split())


def text_group(text):
    return hashlib.sha256(normalized_text(text).encode()).hexdigest()


@dataclass(frozen=True)
class TextRequest:
    """No outcome, removal date, generating partition or model score is accepted."""
    row_id: str
    text: str

    def __post_init__(self):
        if not isinstance(self.row_id, str) or not re.fullmatch('[0-9a-f]{64}', self.row_id):
            raise ValueError('Immutable row digest required')
        normalized_text(self.text)

    @classmethod
    def from_dict(cls, obj):
        if not isinstance(obj, dict) or set(obj) != {'row_id', 'text'}:
            raise ValueError('Prediction accepts text and identity only')
        return cls(**obj)


def auxiliary_output(task, request, values, unit):
    if task != 'comment_removal_risk':
        raise ValueError('Unregistered auxiliary task')
    if any(type(x) not in (int, float) or not math.isfinite(x) for x in values):
        raise ValueError('Finite output required')
    return dict(task=task, row_id=request.row_id, values=values, unit=unit,
                native_debt_minutes=False, adaptive_persistence_admitted=False,
                status='AUXILIARY_EXPLORATORY_NOT_DEPLOYED')
