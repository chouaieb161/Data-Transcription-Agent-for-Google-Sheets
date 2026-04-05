"""
POC: Extract structured fields from OCR/document text with LangChain + Pydantic,
validate, then append to Google Sheets.

Default LLM is Google Gemini (free-tier API key via Google AI Studio); set
LLM_PROVIDER=openai for OpenAI instead.
"""

from __future__ import annotations

import os
import sys
from typing import Any, Dict, Optional

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnablePassthrough

from schema import TranscriptionSchema
from sheets_service import append_transcription_row, build_client, ensure_header_row
from validation import normalize_invoice_number, validate_transcription

load_dotenv()

HEADERS = ("Name", "Date", "Amount", "Invoice Number")


def load_input_text(path: str) -> str:
    """
    Load plain text from a .txt/.md file, or extract text from a digital PDF.

    Scanned PDFs (images only) usually yield no text; use OCR first, then pass a .txt file.
    """
    lower = path.lower()
    if lower.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(path)
        chunks: list[str] = []
        for page in reader.pages:
            chunks.append(page.extract_text() or "")
        text = "\n".join(chunks).strip()
        if not text:
            raise ValueError(
                "No text extracted from PDF. If it is a scan, run OCR first and pass the .txt output."
            )
        return text

    with open(path, encoding="utf-8") as f:
        return f.read()


def _get_structured_llm():
    # Default: Google Gemini (free tier API key from https://aistudio.google.com/apikey)
    provider = (os.environ.get("LLM_PROVIDER") or "google").strip().lower()

    if provider == "google":
        from langchain_google_genai import ChatGoogleGenerativeAI

        # gemini-1.5-* IDs often 404 on current AI Studio API; use a current stable ID.
        model = os.environ.get("GOOGLE_GENAI_MODEL", "gemini-2.5-flash")
        if not os.environ.get("GOOGLE_API_KEY"):
            raise ValueError("GOOGLE_API_KEY is required when LLM_PROVIDER=google.")
        llm = ChatGoogleGenerativeAI(model=model, temperature=0)
        return llm.with_structured_output(TranscriptionSchema)

    from langchain_openai import ChatOpenAI

    model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
    if not os.environ.get("OPENAI_API_KEY"):
        raise ValueError("OPENAI_API_KEY is required when LLM_PROVIDER=openai.")
    llm = ChatOpenAI(model=model, temperature=0)
    return llm.with_structured_output(TranscriptionSchema)


EXTRACTION_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You extract structured invoice/receipt fields from raw OCR or document text. "
            "Use only information present in the text. If a field is not present, use null. "
            "Normalize dates to YYYY-MM-DD when you can infer the date. "
            "Amount must be a number only (no currency symbols). "
            "Respond with structured data matching the schema.",
        ),
        (
            "human",
            "Document text:\n\n{ocr_text}",
        ),
    ]
)


def _invoke_extraction(ocr_text: str) -> TranscriptionSchema:
    structured = _get_structured_llm()
    chain = EXTRACTION_PROMPT | structured
    return chain.invoke({"ocr_text": ocr_text})


def _safe_extract(ocr_text: str) -> Dict[str, Any]:
    """Run extraction with error handling for API/parse failures."""
    if not ocr_text or not str(ocr_text).strip():
        return {
            "ok": False,
            "stage": "input",
            "error": "OCR/document text is empty.",
            "data": None,
        }
    try:
        data = _invoke_extraction(ocr_text)
    except Exception as exc:  # noqa: BLE001 — POC: surface any LLM/transport failure
        return {
            "ok": False,
            "stage": "extraction",
            "error": str(exc),
            "data": None,
        }

    if data is None:
        return {
            "ok": False,
            "stage": "extraction",
            "error": "Model returned no structured output.",
            "data": None,
        }

    # Heuristic: model returned an empty object-equivalent
    if not any(
        [
            data.name,
            data.date,
            data.amount is not None,
            data.invoice_number,
        ]
    ):
        return {
            "ok": False,
            "stage": "extraction",
            "error": "Extraction produced no usable fields.",
            "data": data,
        }

    return {"ok": True, "stage": "extraction", "error": None, "data": data}


def _validate_payload(payload: Dict[str, Any]) -> Dict[str, Any]:
    if not payload.get("ok"):
        return payload
    data: TranscriptionSchema = payload["data"]
    valid, errors = validate_transcription(data)
    return {
        **payload,
        "ok": valid,
        "stage": "validation" if not valid else payload["stage"],
        "validation_errors": errors if not valid else [],
    }


def build_document_pipeline():
    """
    LCEL-style pipeline: extract -> validate (RunnableLambda).
    Sheet append is environment-specific; use process_document for end-to-end.
    """
    extract_runnable = RunnableLambda(
        lambda x: _safe_extract(x["ocr_text"] if isinstance(x, dict) else x)
    )
    validate_runnable = RunnableLambda(_validate_payload)

    return RunnablePassthrough.assign(raw=extract_runnable) | RunnableLambda(
        lambda x: _validate_payload(x["raw"])
    )


def transcription_to_row(data: TranscriptionSchema) -> list:
    inv = normalize_invoice_number(str(data.invoice_number or ""))
    return [
        (data.name or "").strip(),
        (data.date or "").strip(),
        data.amount if data.amount is not None else "",
        inv,
    ]


def process_document(
    ocr_text: str,
    *,
    append_to_sheet: bool = True,
    credentials_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Full flow: extract, validate, optionally append to Google Sheet.

    Returns a result dict with keys: success, stage, errors, data (TranscriptionSchema or None).
    """
    pipeline = build_document_pipeline()
    result = pipeline.invoke({"ocr_text": ocr_text})

    if not result.get("ok"):
        err_msg = result.get("error") or "; ".join(result.get("validation_errors") or [])
        return {
            "success": False,
            "stage": result.get("stage", "unknown"),
            "errors": result.get("validation_errors")
            or ([err_msg] if err_msg else ["Unknown error"]),
            "data": result.get("data"),
        }

    data: TranscriptionSchema = result["data"]
    if not append_to_sheet:
        return {
            "success": True,
            "stage": "validation",
            "errors": [],
            "data": data,
        }

    sheet_id = os.environ.get("GOOGLE_SHEET_ID")
    ws_name = os.environ.get("GOOGLE_WORKSHEET_NAME", "Sheet1")
    if not sheet_id:
        return {
            "success": False,
            "stage": "sheets",
            "errors": ["GOOGLE_SHEET_ID is not set."],
            "data": data,
        }

    try:
        client = build_client(credentials_path=credentials_path)
        ensure_header_row(client, sheet_id, ws_name, HEADERS)
        append_transcription_row(
            client,
            sheet_id,
            ws_name,
            transcription_to_row(data),
        )
    except Exception as exc:  # noqa: BLE001
        return {
            "success": False,
            "stage": "sheets",
            "errors": [str(exc)],
            "data": data,
        }

    return {
        "success": True,
        "stage": "sheets",
        "errors": [],
        "data": data,
    }


def main() -> None:
    sample = """
    ACME SUPPLIES INC.
    Invoice # INV-2024-8891
    Bill To: Jane Doe
    Date: March 15, 2024
    Total Due: $1,234.56 USD
    """.strip()

    text = sample
    if len(sys.argv) > 1:
        path = sys.argv[1]
        try:
            text = load_input_text(path)
        except (OSError, UnicodeDecodeError, ValueError) as exc:
            print(str(exc))
            sys.exit(1)

    append = os.environ.get("APPEND_TO_SHEET", "").strip().lower() in (
        "1",
        "true",
        "yes",
    )
    out = process_document(text, append_to_sheet=append)
    if out["success"]:
        d = out["data"]
        if append:
            print("Extraction, validation, and sheet append succeeded.")
        else:
            print(
                "Extraction + validation OK. "
                "Set APPEND_TO_SHEET=1 and Google env vars to write rows."
            )
        print(f"  Name: {d.name}")
        print(f"  Date: {d.date}")
        print(f"  Amount: {d.amount}")
        print(f"  Invoice: {d.invoice_number}")
    else:
        print(f"Failed at stage: {out['stage']}")
        for e in out["errors"]:
            print(f"  - {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
