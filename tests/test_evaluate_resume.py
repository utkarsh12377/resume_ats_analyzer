from utils import evaluate_resume


def test_evaluate_resume_minimal():
    r = 'John Doe\n\nPython developer'
    res = evaluate_resume(r)
    assert 'score' in res
    assert 'recommendations' in res
    assert res['details']['word_count'] <= 10


def test_evaluate_resume_missing_contact():
    r = 'Experienced backend engineer with Python and AWS.\n\nSkills: Python, AWS, Docker.'
    res = evaluate_resume(r)
    assert any('contact' in rec.lower() or 'email' in rec.lower() for rec in res['recommendations'])
