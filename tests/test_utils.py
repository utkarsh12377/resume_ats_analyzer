import pytest
from utils import match_score


def test_identical_texts():
    a = 'Python developer with AWS and Docker experience'
    b = 'Python developer with AWS and Docker experience'
    res = match_score(a, b)
    assert res['score'] > 90


def test_different_texts():
    a = 'Graphic designer with Photoshop skills'
    b = 'Backend engineer with Python and AWS'
    res = match_score(a, b)
    assert res['score'] < 50


def test_common_keywords_present():
    a = 'Python developer with AWS and Docker experience'
    b = 'We are looking for Python, Docker and AWS experience'
    res = match_score(a, b)
    assert 'keywords' in res
    assert 'common' in res['keywords']
    assert 'python' in [k.lower() for k in res['keywords']['common']]


def test_recommendations_for_missing_keyword():
    a = 'Python developer with AWS'
    b = 'We need Docker and Kubernetes expertise'
    res = match_score(a, b)
    assert 'recommendations' in res
    # recommendations should mention the missing technologies
    assert any(('docker' in r.lower() or 'kubernetes' in r.lower()) for r in res['recommendations'])

