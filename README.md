# Document transcription POC

Small Python proof-of-concept that reads **invoice-style text** (from a `.txt` file or **text-based PDF**), uses an LLM with **structured output** (Pydantic) to extract fields, **validates** them, and **optionally appends one row** to **Google Sheets**.

## What it extracts

| Field           | Notes                                      |
|-----------------|--------------------------------------------|
| Name            | Customer / payee / company on the document |
| Date            | Normalized to `YYYY-MM-DD` when possible   |
| Amount          | Numeric total (no currency symbols)        |
| Invoice number  | Invoice or reference number                |

## Requirements

- **Python 3.10+**
- An **LLM API key**: [Google AI Studio](https://aistudio.google.com/apikey) (Gemini, default) or OpenAI
- For Sheets export: Google **service account** JSON and a spreadsheet shared with that account

## Setup

```powershell
cd document-transcription-poc
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Create a **`.env`** file in this folder (do not commit it). See **`setup.md`** for step-by-step Google Cloud and Sheets sharing.

### Environment variables (summary)

| Variable | Purpose |
|----------|---------|
| `LLM_PROVIDER` | `google` (default) or `openai` |
| `GOOGLE_API_KEY` | Gemini API key (when using Google) |
| `GOOGLE_GENAI_MODEL` | Optional; default `gemini-2.5-flash` |
| `OPENAI_API_KEY` | When `LLM_PROVIDER=openai` |
| `OPENAI_MODEL` | Optional; default `gpt-4o-mini` |
| `GOOGLE_SERVICE_ACCOUNT_JSON` | Path to service account JSON (for Sheets) |
| `GOOGLE_SHEET_ID` | Spreadsheet ID from the URL |
| `GOOGLE_WORKSHEET_NAME` | Tab title (**must match exactly**, e.g. `Feuille 1` vs `Sheet1`) |
| `APPEND_TO_SHEET` | `1` / `true` / `yes` to write a row; omit otherwise |

## Usage

**Built-in sample invoice (no file):**

```powershell
python main.py
```

**Text file:**

```powershell
python main.py path\to\invoice.txt
```

**PDF** (digital PDF with selectable text; paths with spaces need quotes):

```powershell
python main.py "path\to\invoice.pdf"
```

**Scanned PDFs** (image-only) usually produce no extractable text with `pypdf`. Run OCR elsewhere, save as `.txt`, then pass that file to `main.py`.

## Programmatic use

```python
from main import process_document

result = process_document(ocr_text, append_to_sheet=False)
if result["success"]:
    data = result["data"]
    # data.name, data.date, data.amount, data.invoice_number
```

## Project layout

| File | Role |
|------|------|
| `main.py` | CLI, LangChain chain, PDF/text loading, `process_document` |
| `schema.py` | Pydantic `TranscriptionSchema` |
| `validation.py` | Business rules after extraction |
| `sheets_service.py` | gspread + service account |
| `setup.md` | Detailed Google Sheets and env setup |
| `requirements.txt` | Dependencies |

## Limitations

- Tuned for **invoices/receipts**, not arbitrary documents (e.g. a CV will fail validation).
- **Gemini model IDs** change over time; if you see `404 NOT_FOUND` for a model, set `GOOGLE_GENAI_MODEL` to a current ID from the [Gemini models](https://ai.google.dev/gemini-api/docs/models) documentation.

## License

Use and modify as needed for your POC; add a license file if you open-source the repo.
