"""Regenerate the binary sample files from samples/sample_resume.txt.

    python scripts/generate_samples.py

Keeps sample_resume.pdf (and a .docx) in step with the text version so the
upload paths can be demoed and tested without checking in a real resume.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAMPLES = ROOT / 'samples'
SOURCE = SAMPLES / 'sample_resume.txt'


def build_pdf(text: str, destination: Path) -> None:
    import fitz  # PyMuPDF

    doc = fitz.open()
    page = doc.new_page()
    y = 56
    for line in text.split('\n'):
        if y > 780:
            page = doc.new_page()
            y = 56
        heading = line.isupper() and line.strip()
        page.insert_text((56, y), line[:95], fontsize=9,
                         fontname='hebo' if heading else 'helv')
        y += 12
    doc.save(destination)
    print('wrote', destination.relative_to(ROOT))


def build_docx(text: str, destination: Path) -> None:
    import docx

    document = docx.Document()
    for line in text.split('\n'):
        stripped = line.strip()
        if not stripped:
            document.add_paragraph('')
        elif stripped.isupper():
            document.add_heading(stripped.title(), level=2)
        elif stripped.startswith('- '):
            document.add_paragraph(stripped[2:], style='List Bullet')
        else:
            document.add_paragraph(stripped)
    document.save(destination)
    print('wrote', destination.relative_to(ROOT))


def main() -> int:
    if not SOURCE.exists():
        print('missing {}'.format(SOURCE), file=sys.stderr)
        return 1
    text = SOURCE.read_text(encoding='utf-8')
    build_pdf(text, SAMPLES / 'sample_resume.pdf')
    build_docx(text, SAMPLES / 'sample_resume.docx')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
