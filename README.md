# Resume ATS Analyzer

A small local web app and CLI to compare a candidate's resume against a job description and produce an ATS-style match score with recommendations.

---

## Quick Start ✅

1. Open a terminal and change to the project directory:

```powershell
cd C:\Users\utkar\Desktop\resume_ats_analyzer
```

2. Install dependencies (use the venv Python directly):

```powershell
C:/Users/utkar/Desktop/resume_ats_analyzer/.venv/Scripts/python.exe -m pip install -r requirements.txt
```

3. Run the web server:

```powershell
C:/Users/utkar/Desktop/resume_ats_analyzer/.venv/Scripts/python.exe app.py --run-server
```

Open the UI at: http://127.0.0.1:5000/

---

## Tests

Run the test suite:

```powershell
C:/Users/utkar/Desktop/resume_ats_analyzer/.venv/Scripts/python.exe -m pytest
```

---

## Publishing to GitHub (one-line) 🔁

- Recommended (GitHub CLI):

```powershell
# login if not authenticated
gh auth login
# create repo and push current folder
gh repo create <your-username>/resume_ats_analyzer --public --source=. --remote=origin --push
```

- If you prefer a single script (PowerShell):

```powershell
# Option A (with gh):
.\scripts\create_github_repo.ps1 -Name "resume_ats_analyzer" -Private:$false

# Option B (no gh, using token):
$env:GITHUB_TOKEN = '<your-personal-access-token-with-repo-scope>'
.\scripts\create_github_repo.ps1 -Name "resume_ats_analyzer" -Private:$true
```

Note: For security, prefer using `gh auth login` or set `GITHUB_TOKEN` in your environment rather than typing tokens into the terminal history.

---

## CLI

Use the bundled sample files:

```powershell
C:/Users/utkar/Desktop/resume_ats_analyzer/.venv/Scripts/python.exe app.py --use-samples
```

Or pass file paths:

```powershell
C:/Users/utkar/Desktop/resume_ats_analyzer/.venv/Scripts/python.exe app.py --resume path\to\resume.txt --jd path\to\jd.txt
```

---

## Activating the virtualenv (PowerShell)

PowerShell can block script execution depending on the configured Execution Policy. Two safe options:

- Temporarily run the activation script (no policy change):

```powershell
powershell -ExecutionPolicy Bypass -NoProfile -Command "& 'C:\Users\utkar\Desktop\resume_ats_analyzer\.venv\Scripts\Activate.ps1'"
```

- Allow signed/local scripts for your user (recommended for development):

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force
```

> Note: See `Get-ExecutionPolicy -List` to inspect current policy values. For details read: https://go.microsoft.com/fwlink/?LinkID=135170

If you prefer not to change PowerShell settings, use the venv Python directly (commands above) or activate with Command Prompt (cmd):

```cmd
\.venv\Scripts\activate.bat
```

---

## PDF and Image support (OCR)

This project can extract text from PDF and image files (PNG, JPG) and run OCR on them when necessary. Two notes:

- The Python dependencies include `pytesseract` and `PyMuPDF` (installed via `requirements.txt`).
- You also need to install the Tesseract OCR engine on your system for `pytesseract` to work.

Windows: install Tesseract from https://github.com/UB-Mannheim/tesseract/wiki
macOS: `brew install tesseract`
Linux: `apt install tesseract-ocr` (or your distro package manager)

If Tesseract is not available, image/PDF OCR will return empty text; plain-text PDF extraction (if the PDF contains selectable text) does not require Tesseract.

---

## Security & Privacy

- Files are processed in memory and not stored on disk by this app.
- This project is intended for local use; review and modify before using in production.

---

## Contributing & Next Steps

- Add more robust phrase/synonym matching (spaCy), highlight matched text, or add E2E tests.

---

License: MIT (feel free to add your license file)
