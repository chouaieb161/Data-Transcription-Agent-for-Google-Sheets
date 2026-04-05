"""
Google Sheets integration via gspread and a service account.
"""

from __future__ import annotations

import os
from typing import Any, List, Sequence

import gspread
from google.oauth2.service_account import Credentials

DEFAULT_SCOPES: List[str] = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def _open_worksheet(
    client: gspread.Client,
    spreadsheet_id: str,
    worksheet_name: str,
) -> gspread.Worksheet:
    """Open a tab by title, or raise ValueError with available tab names (gspread's error is only the title)."""
    spreadsheet = client.open_by_key(spreadsheet_id)
    try:
        return spreadsheet.worksheet(worksheet_name)
    except gspread.WorksheetNotFound as exc:
        try:
            titles = [ws.title for ws in spreadsheet.worksheets()]
        except Exception:
            titles = []
        raise ValueError(
            f"Worksheet {worksheet_name!r} not found. "
            f"Available tabs: {titles}. "
            f"Set GOOGLE_WORKSHEET_NAME in .env to match one of these (default is Sheet1)."
        ) from exc


def build_client(
    credentials_path: str | None = None,
    scopes: Sequence[str] | None = None,
) -> gspread.Client:
    """
    Authorize gspread using a service account JSON key file.

    credentials_path defaults to GOOGLE_SERVICE_ACCOUNT_JSON env var.
    """
    path = credentials_path or os.environ.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    if not path:
        raise ValueError(
            "Set GOOGLE_SERVICE_ACCOUNT_JSON to the path of your service account JSON file."
        )
    if not os.path.isfile(path):
        raise FileNotFoundError(f"Service account file not found: {path}")

    creds = Credentials.from_service_account_file(
        path,
        scopes=list(scopes) if scopes else DEFAULT_SCOPES,
    )
    return gspread.authorize(creds)


def append_transcription_row(
    client: gspread.Client,
    spreadsheet_id: str,
    worksheet_name: str,
    row: Sequence[Any],
    *,
    value_input_option: str = "USER_ENTERED",
) -> None:
    """
    Append one validated row to the worksheet.

    Row order should match your header row (e.g. Name, Date, Amount, Invoice Number).
    """
    worksheet = _open_worksheet(client, spreadsheet_id, worksheet_name)
    worksheet.append_row(list(row), value_input_option=value_input_option)


def ensure_header_row(
    client: gspread.Client,
    spreadsheet_id: str,
    worksheet_name: str,
    headers: Sequence[str],
) -> None:
    """If the sheet is empty, write a header row (idempotent for non-empty first row)."""
    worksheet = _open_worksheet(client, spreadsheet_id, worksheet_name)
    existing = worksheet.row_values(1)
    if not existing or all(not str(c).strip() for c in existing):
        worksheet.update(
            [list(headers)],
            range_name="A1",
            value_input_option="USER_ENTERED",
        )
