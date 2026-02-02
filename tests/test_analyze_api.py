from app import app


def test_analyze_api_with_text():
    with app.test_client() as client:
        data = {'resume_text': 'Python AWS Docker', 'jd_text': 'Looking for Python and Docker'}
        resp = client.post('/analyze_api', data=data)
        assert resp.status_code == 200
        j = resp.get_json()
        assert 'score' in j
        assert 'recommendations' in j
