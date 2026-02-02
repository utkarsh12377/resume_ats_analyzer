from app import app


def test_analyze_api_with_file_upload():
    with app.test_client() as client:
        with open('sample_resume.pdf', 'rb') as f:
            data = {'resume_file': (f, 'sample_resume.pdf')}
            resp = client.post('/analyze_api', data=data, content_type='multipart/form-data')
            assert resp.status_code == 200
            j = resp.get_json()
            assert 'score' in j
            assert 'recommendations' in j
