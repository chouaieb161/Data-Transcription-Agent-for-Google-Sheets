"""Pydantic models for structured document transcription."""

from typing import Optional

from pydantic import BaseModel, Field


class TranscriptionSchema(BaseModel):
    """
    Fields extracted from invoice/receipt-style document text (OCR or plain text).
    All fields optional at extraction time; validation enforces required business rules.
    """

    name: Optional[str] = Field(
        default=None,
        description="Customer or payee name, or company name on the document.",
    )
    date: Optional[str] = Field(
        default=None,
        description="Document or transaction date as YYYY-MM-DD.",
    )
    amount: Optional[float] = Field(
        default=None,
        description="Total monetary amount as a number (no currency symbols).",
    )
    invoice_number: Optional[str] = Field(
        default=None,
        description="Invoice, receipt, or reference number.",
    )

    model_config = {"extra": "ignore"}
