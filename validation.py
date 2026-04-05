"""
Validation logic for extracted transcription data (consistency and format checks).
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import List, Optional, Tuple

from langchain_core.tools import tool

from schema import TranscriptionSchema


def validate_transcription(data: TranscriptionSchema) -> Tuple[bool, List[str]]:
    """
    Check extracted data for consistency.

    Returns:
        (ok, errors) — ok is True only if there are no blocking issues.
    """
    errors: List[str] = []

    if data.name is None or not str(data.name).strip():
        errors.append("Name is missing or empty.")

    if data.date is None or not str(data.date).strip():
        errors.append("Date is missing or empty.")
    else:
        raw = str(data.date).strip()
        try:
            datetime.strptime(raw, "%Y-%m-%d")
        except ValueError:
            errors.append(
                f"Date must be YYYY-MM-DD; got {raw!r}."
            )

    if data.amount is None:
        errors.append("Amount is missing.")
    else:
        try:
            val = float(data.amount)
            if val < 0:
                errors.append("Amount must be non-negative.")
        except (TypeError, ValueError):
            errors.append(f"Amount must be a numeric value; got {data.amount!r}.")

    if data.invoice_number is None or not str(data.invoice_number).strip():
        errors.append("Invoice number is missing or empty.")
    else:
        inv = str(data.invoice_number).strip()
        if len(inv) > 200:
            errors.append("Invoice number is unexpectedly long.")

    return (len(errors) == 0, errors)


def normalize_invoice_number(value: str) -> str:
    """Light cleanup for sheet storage."""
    return re.sub(r"\s+", " ", value.strip())


@tool
def validate_transcription_tool(
    name: Optional[str] = None,
    date: Optional[str] = None,
    amount: Optional[float] = None,
    invoice_number: Optional[str] = None,
) -> str:
    """
    Validate extracted invoice fields. Returns 'VALID' or a semicolon-separated list of issues.
    Use after the extraction model proposes structured values.
    """
    data = TranscriptionSchema(
        name=name,
        date=date,
        amount=amount,
        invoice_number=invoice_number,
    )
    ok, errs = validate_transcription(data)
    return "VALID" if ok else "; ".join(errs)
