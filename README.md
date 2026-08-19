<div align="center">

# Resume ATS Analyzer

**Find out why your resume never gets a reply.**

Score any resume against any job description, see exactly which skills are missing,
and get an ATS readiness audit — locally, in about a second, with nothing stored.

[![CI](https://github.com/utkarsh12377/resume_ats_analyzer/actions/workflows/ci.yml/badge.svg)](https://github.com/utkarsh12377/resume_ats_analyzer/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.9%2B-3776ab)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/flask-3.x-000000)](https://flask.palletsprojects.com/)
[![License: MIT](https://img.shields.io/badge/license-MIT-22c55e)](LICENSE)

![Resume ATS Analyzer in dark mode](docs/screenshot-dark.png)

</div>

---

## What it does

Applicant tracking systems throw out most resumes before a human sees them. This tool
shows you what that filter sees:

| | |
|---|---|
| **Match score** | How well your resume answers *this* posting — skill coverage, keyword recall and semantic similarity, each shown with the evidence behind it. |
| **Skill gap analysis** | Every skill in the job description, resolved through a 130-term taxonomy (`k8s` → Kubernetes, `sklearn` → scikit-learn), split into matched / missing / extra and weighted by how central it is to the role. |
| **ATS readiness audit** | Seven structural checks — contact block, standard section headings, quantified impact, action verbs, bullet formatting, length, recognisable skills — plus parser-risk warnings for tables and odd characters. |
| **Actionable fixes** | A ranked list of what to change, with a concrete hint per missing skill rather than "add more keywords". |

Works with **PDF, DOCX, TXT, Markdown and images** (scanned files go through OCR), or you
can paste text straight in. Leave the job description out and you get the resume audit alone.

<details>
<summary>Light mode screenshot</summary>

![Resume ATS Analyzer in light mode](docs/screenshot-light.png)

</details>

---

## Quick start

```bash
git clone https://github.com/utkarsh12377/resume_ats_analyzer.git
cd resume_ats_analyzer

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

pip install -r requirements.txt
python app.py --serve
```

Open <http://127.0.0.1:5000>. Add `?demo=1` to load the bundled sample and score it immediately.

> **Windows PowerShell** — if activation is blocked by execution policy, call the interpreter
> directly instead: `.\.venv\Scripts\python.exe app.py --serve`

### Docker

```bash
docker build -t resume-ats-analyzer .
docker run --rm -p 8000:8000 resume-ats-analyzer
```

The image includes Tesseract, so OCR for scanned resumes works out of the box.

---

## Command line

```bash
# Score the bundled sample resume against the sample job description
python app.py --use-samples

# Score your own files (PDF, DOCX, TXT, MD or image)
python app.py --resume resume.pdf --jd job-posting.txt

# Audit a resume on its own, no job description
python app.py --resume resume.pdf

# Machine-readable output, and a keyword-heavy weighting
python app.py --resume resume.pdf --jd job.txt --json --keyword-weight 80
```

```
  Resume ATS Analyzer v1.0.0
  ----------------------------------------------
  Overall               81.4%  [#######################.....]
  Verdict              Excellent match

  Skill coverage        86.7%  [########################....]
  Keyword match         84.6%  [########################....]
  Semantic similarity   67.8%  [###################.........]

  Matched skills (19): aws, python, docker, kubernetes, rest, testing, ...
  Missing skills (4): machine learning, monitoring, system design, typescript
```

---

## HTTP API

| Method | Endpoint | Purpose |
|---|---|---|
| `GET`  | `/` | The web app |
| `POST` | `/api/analyze` | Analyse an upload, form fields or JSON — the main endpoint |
| `POST` | `/api/score` | JSON-only scoring (alias: `/score`) |
| `GET`  | `/api/health` | Version, upload limit, whether OCR is available |
| `GET`  | `/api/samples` | The bundled sample resume and job description |
| `GET`  | `/api/skills` | The full skill taxonomy by category |
| `POST` | `/analyze` | Server-rendered HTML report (works without JavaScript) |

```bash
# JSON in, JSON out
curl -s http://127.0.0.1:5000/api/score \
  -H 'Content-Type: application/json' \
  -d '{"resume": "Python developer with AWS and Docker", "jd": "Need Python, Docker, Kubernetes"}'

# File upload
curl -s http://127.0.0.1:5000/api/analyze \
  -F resume_file=@resume.pdf \
  -F jd_text="Senior Backend Engineer, Python, AWS, Kubernetes" \
  -F keyword_weight=60
```

<details>
<summary>Response shape</summary>

```jsonc
{
  "mode": "match",                       // or "resume" when no JD is supplied
  "score": 81.4,
  "grade": { "band": "excellent", "label": "Excellent match", "summary": "…" },
  "job_title": "Senior Backend Engineer",
  "breakdown": [ { "key": "skill_coverage", "score": 86.7, "weight": 40, "hint": "…" } ],
  "details": {
    "keyword_score": 84.6, "semantic_score": 67.8, "skill_score": 86.7,
    "ats_score": 97.0, "weights": { "keyword": 0.6, "semantic": 0.4 },
    "raw": { "keyword_recall": 55.0, "cosine_similarity": 37.3,
             "skills_matched": 19, "skills_required": 23 }
  },
  "skills": {
    "matched": [ { "name": "python", "label": "Python", "category": "Languages",
                   "importance": 3, "jd_mentions": 5, "resume_mentions": 4 } ],
    "missing": [ { "name": "monitoring", "label": "Monitoring", "hint": "…" } ],
    "extra":   [ … ],
    "by_category": [ { "category": "Cloud & DevOps", "matched": 6, "total": 7, "coverage": 85.7 } ]
  },
  "keywords": { "jd_ranked": [ { "term": "python", "count": 5 } ], "common": [ … ], "missing": [ … ] },
  "ats": { "score": 97.0, "checks": [ … ], "warnings": [ … ], "stats": { … } },
  "recommendations": [ { "id": "critical-skills", "severity": "high",
                         "title": "…", "detail": "…", "items": [ … ] } ],
  "meta": { "resume_words": 305, "jd_words": 226, "analyzed_at": "…" }
}
```

</details>

---

## How the score is built

```
match score = 0.40 × skill coverage
            + 0.60 × (keyword match × w_kw + semantic similarity × w_sem)
```

The slider in the UI (or `keyword_weight` in the API) sets `w_kw` / `w_sem`; skill coverage
always carries 40%.

- **Skill coverage** — each skill found in the posting is weighted 1–3 by how often it appears
  and whether it sits under a "required" heading. Your coverage is the weighted hit rate.
- **Keyword match** — recall over the posting's key terms after boilerplate is stripped and
  words are lightly stemmed (`APIs` ≡ `API`, `designed` ≡ `design`).
- **Semantic similarity** — TF-IDF cosine similarity. The vectoriser is fitted on the *lines*
  of both documents rather than the two documents themselves: with a two-document corpus,
  IDF penalises exactly the shared vocabulary you are trying to measure.
- **Calibration** — raw keyword recall and cosine similarity have realistic ceilings well below
  100% (no resume repeats a job ad's benefits section), so both are scaled against an empirical
  "excellent" level. Identical documents still score 100, unrelated ones still score 0, and the
  unscaled numbers stay available under `details.raw`.

**ATS readiness** is scored separately, out of 100, and never mixed into the match score —
a perfect resume for the wrong job should not look like a good application.

---

## Project layout

```
resume_ats_analyzer/
├── app.py                  Flask app, JSON API and CLI
├── ats/
│   ├── analyzer.py         Scoring engine: audit, matching, recommendations
│   ├── extract.py          PDF / DOCX / TXT / image text extraction
│   └── skills.py           Skill taxonomy, aliases, display names, coaching hints
├── templates/              base · index · result (no-JS) · error
├── static/
│   ├── css/style.css       Token-driven design system, dark + light
│   └── js/app.js           Drag & drop, async analysis, report rendering
├── samples/                Sample resume (txt/pdf/docx) and job description
├── scripts/                generate_samples.py
├── tests/                  84 tests across engine, extraction, API and CLI
└── Dockerfile
```

`utils.py` remains as a thin re-export of `ats/` so older imports keep working.

---

## Development

```bash
pip install -r requirements-dev.txt
pytest                    # 84 tests
pytest --cov              # with coverage
python scripts/generate_samples.py   # rebuild sample PDF/DOCX from the .txt
```

Handy URL flags while developing: `?demo=1` runs the sample end to end,
`?theme=light` / `?theme=dark` forces a theme.

### OCR (optional)

Scanned PDFs and images need the Tesseract binary in addition to the Python packages:

- **Windows** — <https://github.com/UB-Mannheim/tesseract/wiki>
- **macOS** — `brew install tesseract`
- **Linux** — `apt install tesseract-ocr`

Without it, text-based PDFs still parse fine and the API tells you OCR is unavailable
(`GET /api/health` → `ocr_available`) instead of failing silently.

---

## Privacy

Uploads are parsed in memory and never written to disk, never logged, and never sent
anywhere. Analysis history in the browser lives in `localStorage` and is cleared with one
button. Run it locally and the documents never leave your machine.

---

## Roadmap

- Phrase-level and synonym matching via spaCy word vectors
- Inline resume rewriting suggestions per bullet
- Multi-JD comparison ("which of these five roles fits best?")
- Export the report as a styled PDF server-side

---

## License

MIT — see [LICENSE](LICENSE).
