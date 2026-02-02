Resume ATS Analyzer — Submission Summary

What this bundle contains:
- `sample_resume.pdf` — a minimal PDF resume used for demo and OCR testing.
- `sample_screenshot.png` — a small placeholder screenshot of the UI.
- `README_SUMMARY.md` — short run instructions, quick test commands, and notes.

How to use:
1. Extract the zip and copy the files into the project folder (or use files directly):
   - `sample_resume.pdf` can be uploaded into the UI or used with the `analyze_api` endpoint.
   - `sample_screenshot.png` is a UI screenshot placeholder.
2. Start the server (from project root):
   ```powershell
   C:/Users/utkar/Desktop/resume_ats_analyzer/.venv/Scripts/python.exe app.py --run-server
   ```
3. Open http://127.0.0.1:5000/ and drop `sample_resume.pdf` into the Resume panel, leave JD empty, and click Analyze.

Notes:
- OCR (image/PDF) requires Tesseract to be installed on the system. If OCR is not available, the PDF will be parsed for selectable text only.
- This bundle is intended for demo/smoke-test purposes only.

Contact: utkar@example.com
