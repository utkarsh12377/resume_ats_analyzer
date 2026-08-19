"""File parsing: every format degrades to (text, source) and never raises."""

import io

import pytest

from ats.extract import clean_text, extract_text_from_file, source_label


def test_plain_text():
    text, source = extract_text_from_file(b'Jane Doe\nPython developer', 'resume.txt')
    assert source == 'txt'
    assert 'Python developer' in text


def test_markdown():
    text, source = extract_text_from_file(b'# Jane Doe\n\n- Python', 'resume.md')
    assert source == 'markdown'
    assert 'Jane Doe' in text


def test_non_utf8_bytes_still_decode():
    text, source = extract_text_from_file('Jos\xe9 Garc\xeda'.encode('latin-1'), 'resume.txt')
    assert source == 'txt'
    assert text  # decoded rather than crashed


def test_pdf_with_embedded_text(sample_pdf):
    text, source = extract_text_from_file(sample_pdf, 'sample_resume.pdf')
    assert source == 'pdf_text'
    assert 'PRIYA SHARMA' in text


def test_corrupt_pdf_is_reported_not_raised():
    text, source = extract_text_from_file(b'%PDF-1.4 this is not really a pdf', 'broken.pdf')
    assert text == ''
    assert source == 'unreadable'


def test_docx_round_trip():
    docx = pytest.importorskip('docx')
    document = docx.Document()
    document.add_paragraph('Jane Doe')
    document.add_paragraph('Senior Python Engineer')
    table = document.add_table(rows=1, cols=2)
    table.rows[0].cells[0].text = 'Skills'
    table.rows[0].cells[1].text = 'Docker, Kubernetes'
    buffer = io.BytesIO()
    document.save(buffer)

    text, source = extract_text_from_file(buffer.getvalue(), 'resume.docx')
    assert source == 'docx'
    assert 'Senior Python Engineer' in text
    assert 'Kubernetes' in text  # table content is not skipped


def test_unsupported_extension():
    text, source = extract_text_from_file(b'data', 'resume.pages')
    assert (text, source) == ('', 'unsupported')


def test_empty_upload():
    assert extract_text_from_file(b'', 'resume.pdf') == ('', 'unreadable')


def test_clean_text_normalises_line_endings_and_escapes():
    assert clean_text('a\\nb\r\nc') == 'a\nb\nc'


def test_clean_text_collapses_blank_runs():
    assert clean_text('a\n\n\n\n\nb') == 'a\n\nb'


def test_source_label_is_human_readable():
    assert source_label('pdf_ocr') == 'PDF (OCR)'
    assert source_label('nonsense') == 'Unknown'
