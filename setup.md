# Setup: Google Service Account and environment

## 1. Python environment

Use Python 3.10 or newer.

```bash
cd document-transcription-poc
python -m venv .venv
```

**Windows (PowerShell):**

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**

```bash
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Google Cloud service account (for Sheets)

1. Open [Google Cloud Console](https://console.cloud.google.com/) and select or create a project.
2. Enable **Google Sheets API** and **Google Drive API** for that project (**APIs & Services → Library**).
3. Go to **APIs & Services → Credentials → Create credentials → Service account**.
4. Create the service account, then open it → **Keys → Add key → JSON**. Download the JSON file.
5. Store the file securely, for example:
   - `C:\secrets\transcription-sheets-sa.json` (Windows)
   - `~/secrets/transcription-sheets-sa.json` (macOS/Linux)

### Share the spreadsheet

1. Create or open the target Google Sheet and copy its ID from the URL:
   - URL shape: `https://docs.google.com/spreadsheets/d/<SPREADSHEET_ID>/edit`
2. In the Sheet, click **Share** and add the service account **email** from the JSON (`client_email`) as **Editor**.

Without this step, API calls will fail with permission errors.

## 3. Environment variables

Create a `.env` file in `document-transcription-poc` (do not commit it).

### LLM (choose one provider)

This POC is set up to work well with **Google Gemini** using a key from [Google AI Studio](https://aistudio.google.com/apikey), which includes a **free usage tier** (rate limits apply; see Google’s current terms).

**Google Generative AI (recommended for free tier)**

```env
LLM_PROVIDER=google
GOOGLE_API_KEY=your_ai_studio_key
# optional (use a model your key supports; see https://ai.google.dev/gemini-api/docs/models )
GOOGLE_GENAI_MODEL=gemini-2.5-flash
```

**OpenAI (paid API)**

```env
LLM_PROVIDER=openai
OPENAI_API_KEY=sk-...
# optional
OPENAI_MODEL=gpt-4o-mini
```

### Google Sheets

```env
GOOGLE_SERVICE_ACCOUNT_JSON=C:\path\to\your-service-account.json
GOOGLE_SHEET_ID=your_spreadsheet_id
GOOGLE_WORKSHEET_NAME=Sheet1
```

### Optional: append rows when running the CLI

```env
APPEND_TO_SHEET=1
```

If unset or `0`, `main.py` runs extraction and validation only (no sheet write).

## 4. Run the POC

From `document-transcription-poc`:

```bash
python main.py
```

OCR/text from a file:

```bash
python main.py path\to\ocr_text.txt
```

For **PDFs and images**, run OCR first (e.g. Tesseract, Azure Document Intelligence, or Gemini vision) and pass the resulting text into `process_document()` or a text file as above. This POC expects **text input**; wiring a specific OCR engine is left to your deployment.

## 5. Troubleshooting

| Symptom | Likely cause |
|--------|----------------|
| `403` or `The caller does not have permission` | Sheet not shared with the service account email, or wrong `GOOGLE_SHEET_ID`. |
| `Spreadsheet not found` | Invalid ID or APIs not enabled for the project that owns the service account. |
| `GOOGLE_SERVICE_ACCOUNT_JSON` errors | Path wrong or file missing; use an absolute path on Windows if needed. |
| Sheets error mentioning wrong worksheet / available tabs | The tab title must match `GOOGLE_WORKSHEET_NAME` exactly (default `Sheet1`). In Google Sheets, check the bottom tab label; localized Google accounts may use e.g. `Feuille 1` instead of `Sheet1`. |
| Empty extraction | Model could not find fields; improve OCR quality or prompt; check API key and model name. |
| `404 NOT_FOUND` for `models/gemini-...` | That model ID is not available for your API version or was retired; set `GOOGLE_GENAI_MODEL` to a current ID (e.g. `gemini-2.5-flash`) from the [Gemini models](https://ai.google.dev/gemini-api/docs/models) docs. |
