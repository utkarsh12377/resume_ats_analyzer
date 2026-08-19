"""Text extraction for the formats candidates actually upload.

Every extractor is best-effort and never raises: a resume that cannot be parsed
should degrade into an empty string plus a source label, so the caller can tell
the user *why* nothing was found instead of returning a 500.
"""

import io
import re
from typing import Tuple

SUPPORTED_EXTENSIONS = ('.txt', '.md', '.pdf', '.docx', '.png', '.jpg', '.jpeg', '.tiff', '.bmp', '.webp')

# Labels returned alongside the text so the UI can show how it was read.
SOURCE_LABELS = {
    'txt': 'Plain text',
    'markdown': 'Markdown',
    'pdf_text': 'PDF (embedded text)',
    'pdf_ocr': 'PDF (OCR)',
    'docx': 'Word document',
    'image_ocr': 'Image (OCR)',
    'unsupported': 'Unsupported file type',
    'unreadable': 'Could not read file',
    'ocr_unavailable': 'Scanned file — OCR engine not installed',
}


def _decode(data: bytes) -> str:
    try:
        return data.decode('utf-8')
    except UnicodeDecodeError:
        return data.decode('latin-1', errors='ignore')


def _extract_pdf(data: bytes) -> Tuple[str, str]:
    try:
        import fitz  # PyMuPDF
    except ImportError:
        return '', 'unreadable'

    try:
        doc = fitz.open(stream=data, filetype='pdf')
    except Exception:
        return '', 'unreadable'

    with doc:
        pages = [page.get_text() for page in doc]
        text = '\n'.join(pages).strip()
        if len(text) > 20:
            return text, 'pdf_text'

        # No embedded text: the PDF is a scan, so render and OCR each page.
        try:
            from PIL import Image
            import pytesseract
        except ImportError:
            return text, 'ocr_unavailable'

        try:
            ocr_pages = []
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                image = Image.open(io.BytesIO(pix.tobytes()))
                ocr_pages.append(pytesseract.image_to_string(image))
            return '\n'.join(ocr_pages).strip(), 'pdf_ocr'
        except Exception:
            return text, 'ocr_unavailable'


def _extract_docx(data: bytes) -> Tuple[str, str]:
    try:
        import docx  # python-docx
    except ImportError:
        return '', 'unreadable'

    try:
        document = docx.Document(io.BytesIO(data))
        parts = [p.text for p in document.paragraphs]
        # Tables are common in resumes and hold real content, so read them too.
        for table in document.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if cells:
                    parts.append(' | '.join(cells))
        return '\n'.join(parts).strip(), 'docx'
    except Exception:
        return '', 'unreadable'


def _extract_image(data: bytes) -> Tuple[str, str]:
    try:
        from PIL import Image
        import pytesseract
    except ImportError:
        return '', 'ocr_unavailable'

    try:
        image = Image.open(io.BytesIO(data))
        return pytesseract.image_to_string(image).strip(), 'image_ocr'
    except Exception:
        return '', 'ocr_unavailable'


def extract_text_from_file(file_bytes: bytes, filename: str) -> Tuple[str, str]:
    """Extract text from an uploaded file.

    Returns ``(text, source)`` where source is a key of :data:`SOURCE_LABELS`.
    """
    if not file_bytes:
        return '', 'unreadable'

    name = (filename or '').lower().strip()

    if name.endswith('.txt'):
        return clean_text(_decode(file_bytes)), 'txt'
    if name.endswith('.md'):
        return clean_text(_decode(file_bytes)), 'markdown'
    if name.endswith('.pdf'):
        text, source = _extract_pdf(file_bytes)
        return clean_text(text), source
    if name.endswith('.docx'):
        text, source = _extract_docx(file_bytes)
        return clean_text(text), source
    if name.endswith(('.png', '.jpg', '.jpeg', '.tiff', '.bmp', '.webp')):
        text, source = _extract_image(file_bytes)
        return clean_text(text), source

    return '', 'unsupported'


def clean_text(text: str) -> str:
    """Tidy extracted text without destroying the line structure we score on."""
    if not text:
        return ''
    # Some sample/fixture files contain the two-character sequence "\n"; treat it
    # as a real newline so those files score the same as properly formatted ones.
    text = text.replace('\\r\\n', '\n').replace('\\n', '\n').replace('\\t', ' ')
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = text.replace('•', '• ').replace('\xa0', ' ')
    text = re.sub(r'[ \t]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def source_label(source: str) -> str:
    return SOURCE_LABELS.get(source, 'Unknown')
