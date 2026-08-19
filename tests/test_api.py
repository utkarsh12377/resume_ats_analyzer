"""HTTP surface: JSON API, server-rendered pages and error handling."""

import io

import pytest


def test_index_renders(client):
    response = client.get('/')
    assert response.status_code == 200
    assert b'Resume ATS Analyzer' in response.data


def test_health(client):
    payload = client.get('/api/health').get_json()
    assert payload['status'] == 'ok'
    assert payload['version']
    assert '.pdf' in payload['supported_formats']
    assert isinstance(payload['ocr_available'], bool)


def test_samples_endpoint(client):
    payload = client.get('/api/samples').get_json()
    assert 'PRIYA SHARMA' in payload['resume']
    assert 'Senior Backend Engineer' in payload['jd']


def test_skills_endpoint(client):
    categories = client.get('/api/skills').get_json()['categories']
    assert 'python' in categories['Languages']


def test_analyze_with_form_text(client, sample_resume, sample_jd):
    response = client.post('/api/analyze', data={
        'resume_text': sample_resume, 'jd_text': sample_jd, 'keyword_weight': '60',
    })
    assert response.status_code == 200
    payload = response.get_json()
    assert payload['mode'] == 'match'
    assert payload['score'] > 50
    assert payload['skills']['matched']
    assert payload['documents']['resume'].startswith('PRIYA')


def test_analyze_with_json_body(client):
    response = client.post('/api/analyze', json={
        'resume': 'Python developer with Docker', 'jd': 'Need Python and Docker',
    })
    assert response.status_code == 200
    assert response.get_json()['mode'] == 'match'


def test_analyze_resume_only(client, sample_resume):
    payload = client.post('/api/analyze', data={'resume_text': sample_resume}).get_json()
    assert payload['mode'] == 'resume'
    assert payload['ats']['checks']


def test_analyze_requires_a_resume(client):
    response = client.post('/api/analyze', data={'jd_text': 'Python engineer'})
    assert response.status_code == 400
    assert 'error' in response.get_json()


def test_analyze_with_pdf_upload(client, sample_pdf, sample_jd):
    response = client.post('/api/analyze', data={
        'resume_file': (io.BytesIO(sample_pdf), 'sample_resume.pdf'),
        'jd_text': sample_jd,
    }, content_type='multipart/form-data')
    payload = response.get_json()
    assert response.status_code == 200
    assert payload['sources']['resume']['type'] == 'pdf_text'
    assert payload['score'] > 50


def test_analyze_rejects_unsupported_upload(client):
    response = client.post('/api/analyze', data={
        'resume_file': (io.BytesIO(b'binary'), 'resume.pages'),
    }, content_type='multipart/form-data')
    assert response.status_code == 400
    assert 'resume.pages' in response.get_json()['error']


def test_analyze_explains_an_unreadable_pdf(client):
    response = client.post('/api/analyze', data={
        'resume_file': (io.BytesIO(b'not a pdf at all'), 'broken.pdf'),
    }, content_type='multipart/form-data')
    assert response.status_code == 400
    assert 'broken.pdf' in response.get_json()['error']


def test_keyword_weight_is_applied(client):
    resume = 'Python developer. Python, Docker, AWS.'
    jd = 'Looking for a Python engineer with Docker and AWS in a fast growing team.'
    keyword = client.post('/api/analyze', data={
        'resume_text': resume, 'jd_text': jd, 'keyword_weight': '100'}).get_json()
    assert keyword['details']['weights'] == {'keyword': 1.0, 'semantic': 0.0}


def test_job_title_is_passed_through(client, sample_resume, sample_jd):
    payload = client.post('/api/analyze', data={
        'resume_text': sample_resume, 'jd_text': sample_jd,
        'job_title': 'Staff Engineer'}).get_json()
    assert payload['job_title'] == 'Staff Engineer'


@pytest.mark.parametrize('endpoint', ['/score', '/api/score'])
def test_legacy_score_endpoint(client, endpoint):
    response = client.post(endpoint, json={
        'resume': 'Python and Docker', 'jd': 'Need Python and Docker',
        'weights': {'keyword': 70, 'semantic': 30},
    })
    assert response.status_code == 200
    assert response.get_json()['details']['weights'] == {'keyword': 0.7, 'semantic': 0.3}


def test_legacy_score_requires_resume(client):
    assert client.post('/score', json={'jd': 'x'}).status_code == 400


def test_legacy_analyze_api_alias(client):
    response = client.post('/analyze_api', data={'resume_text': 'Python developer'})
    assert response.status_code == 200
    assert 'score' in response.get_json()


def test_html_result_page(client, sample_resume, sample_jd):
    response = client.post('/analyze', data={'resume_text': sample_resume, 'jd_text': sample_jd})
    assert response.status_code == 200
    body = response.data.decode('utf-8')
    assert 'Where the score comes from' in body
    assert 'Skill gap analysis' in body


def test_html_result_page_resume_only(client, sample_resume):
    response = client.post('/analyze', data={'resume_text': sample_resume})
    assert response.status_code == 200
    assert b'ATS readiness' in response.data


def test_html_form_reports_missing_resume(client):
    response = client.post('/analyze', data={'jd_text': 'Python engineer'})
    assert response.status_code == 400
    assert b'Add a resume' in response.data


def test_json_404(client):
    assert client.get('/api/nothing-here').get_json() == {'error': 'Not found.'}


def test_html_404(client):
    response = client.get('/nothing-here')
    assert response.status_code == 404
    assert b'404' in response.data


def test_upload_too_large_returns_413(client):
    from app import MAX_UPLOAD_MB

    oversized = b'x' * (MAX_UPLOAD_MB * 1024 * 1024 + 1024)
    response = client.post('/api/analyze', data={
        'resume_file': (io.BytesIO(oversized), 'huge.txt')}, content_type='multipart/form-data')
    assert response.status_code == 413
    assert 'error' in response.get_json()


def test_favicon(client):
    response = client.get('/favicon.svg')
    assert response.status_code == 200
    assert b'<svg' in response.data
