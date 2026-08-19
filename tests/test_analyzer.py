"""Scoring engine behaviour: text handling, skill detection and match scores."""

import pytest

from ats.analyzer import (
    audit_resume,
    evaluate_resume,
    extract_keywords,
    find_skills,
    jaccard_similarity,
    match_score,
    normalize,
    ranked_keywords,
    stem,
    tfidf_cosine,
    tokenize,
)


# --------------------------------------------------------------------- text --

def test_normalize_keeps_tech_punctuation():
    assert normalize('C++, CI/CD and Node.js!') == 'c++ ci/cd and node.js'


def test_normalize_expands_literal_escape_sequences():
    assert normalize('Jane Doe\\nPython developer') == 'jane doe python developer'


@pytest.mark.parametrize('word,expected', [
    ('apis', 'api'),
    ('services', 'service'),
    ('designed', 'design'),
    ('engineering', 'engineer'),
    ('kubernetes', 'kubernete'),  # taxonomy matching does not rely on stemming
    ('css', 'css'),
    ('api', 'api'),
])
def test_stem(word, expected):
    assert stem(word) == expected


def test_tokenize_drops_boilerplate_and_numbers():
    tokens = tokenize('We are looking for a candidate with 5 years of Python experience')
    assert 'python' in tokens
    for noise in ('we', 'are', 'looking', 'candidate', '5', 'years', 'experience'):
        assert noise not in tokens


def test_ranked_keywords_orders_by_frequency():
    ranked = ranked_keywords('python python python docker docker kubernetes')
    assert ranked[0] == ('python', 3)
    assert ranked[1] == ('docker', 2)


def test_extract_keywords_returns_terms_only():
    assert extract_keywords('docker docker python')[0] == 'docker'


# ------------------------------------------------------------------- skills --

def test_find_skills_resolves_aliases():
    found = find_skills('Deployed on k8s using GH Actions with postgres and sklearn')
    assert 'kubernetes' in found
    assert 'github actions' in found
    assert 'postgresql' in found
    assert 'scikit-learn' in found


def test_find_skills_prefers_the_longest_match():
    found = find_skills('Machine learning research')
    assert 'machine learning' in found
    # "learning" alone is not a skill, and must not be double counted
    assert sum(found.values()) == 1


def test_find_skills_tolerates_word_forms():
    assert 'leadership' in find_skills('Mentored three junior engineers')


def test_find_skills_counts_mentions():
    found = find_skills('Python for scripting, Python for services, Python everywhere')
    assert found['python'] == 3


def test_find_skills_does_not_match_inside_words():
    assert 'go' not in find_skills('Going forward we algorithmically ignore this')


# ------------------------------------------------------------- similarities --

def test_jaccard_similarity_bounds():
    assert jaccard_similarity(set(), set()) == 1.0
    assert jaccard_similarity({'a'}, set()) == 0.0
    assert jaccard_similarity({'a', 'b'}, {'a'}) == pytest.approx(0.5)


def test_tfidf_cosine_identical_and_unrelated():
    text = 'Python developer building REST APIs on AWS'
    assert tfidf_cosine(text, text) == pytest.approx(1.0, abs=1e-6)
    assert tfidf_cosine(text, 'Ceramic pottery glazing kiln techniques') == pytest.approx(0.0)


def test_tfidf_cosine_handles_empty_input():
    assert tfidf_cosine('', 'python') == 0.0


# --------------------------------------------------------------- audit mode --

def test_audit_detects_contact_details():
    resume = 'Jane Doe\njane@example.com | +91 98765 43210 | linkedin.com/in/janedoe'
    stats = audit_resume(resume)['stats']
    assert stats['has_email'] and stats['has_phone'] and stats['has_linkedin']


def test_audit_ignores_years_when_looking_for_a_phone_number():
    assert audit_resume('Engineer, 2019 - 2024, built things')['stats']['has_phone'] is False


def test_audit_counts_bullets_and_metrics():
    resume = '\n'.join([
        'EXPERIENCE',
        '- Reduced p95 latency by 38% across the fleet',
        '- Scaled the service to 2M requests per day',
        '- Cut infrastructure spend by $40k',
    ])
    audit = audit_resume(resume)
    assert audit['stats']['bullet_count'] == 3
    assert audit['stats']['metric_count'] >= 3


def test_audit_flags_a_missing_contact_block():
    audit = audit_resume('Backend engineer who worked on things.')
    contact = next(c for c in audit['checks'] if c['id'] == 'contact')
    assert contact['status'] == 'fail'
    assert any('contact' in rec['title'].lower() for rec in audit['recommendations'])


def test_audit_warns_about_table_pipes():
    resume = 'Name\n' + '\n'.join('Role | Company | 2020 | Detail' for _ in range(4))
    assert any('table' in warning.lower() for warning in audit_resume(resume)['warnings'])


def test_audit_estimates_experience_years():
    assert audit_resume('Engineer with 7 years of experience')['stats']['experience_years'] == 7.0


def test_strong_resume_scores_well(sample_resume):
    audit = audit_resume(sample_resume)
    assert audit['score'] >= 80
    assert audit['warnings'] == []


def test_evaluate_resume_shape(sample_resume):
    result = evaluate_resume(sample_resume)
    assert result['mode'] == 'resume'
    assert 0 <= result['score'] <= 100
    assert result['grade']['label']
    assert result['breakdown'] and result['recommendations']
    assert all('items' in rec for rec in result['recommendations'])


# --------------------------------------------------------------- match mode --

def test_identical_documents_score_full_marks():
    text = 'Python developer with AWS, Docker and Kubernetes experience building REST APIs'
    assert match_score(text, text)['score'] == pytest.approx(100.0)


def test_unrelated_documents_score_low():
    result = match_score('Graphic designer skilled in Photoshop and brand identity',
                         'Backend engineer with Python, AWS and Kubernetes')
    assert result['score'] < 30
    assert result['grade']['band'] == 'weak'


def test_match_reports_missing_skills():
    result = match_score('Python developer with AWS',
                         'We need Docker and Kubernetes expertise. Required: Docker, Kubernetes.')
    missing = {skill['name'] for skill in result['skills']['missing']}
    assert {'docker', 'kubernetes'} <= missing
    assert any('docker' in rec['detail'].lower() for rec in result['recommendations'])


def test_match_reports_matched_skills_with_labels(sample_resume, sample_jd):
    result = match_score(sample_resume, sample_jd)
    labels = {skill['label'] for skill in result['skills']['matched']}
    assert {'Python', 'AWS', 'Docker', 'Kubernetes'} <= labels


def test_required_skills_rank_as_more_important():
    jd = ('Required skills: Kubernetes, Kubernetes orchestration is central here.\n'
          'Nice to have: Figma.')
    result = match_score('Photoshop and Figma work', jd)
    importance = {skill['name']: skill['importance'] for skill in
                  result['skills']['matched'] + result['skills']['missing']}
    assert importance['kubernetes'] > importance['figma']


def test_weights_shift_the_score():
    resume = 'Python developer. Python, Docker, AWS.'
    jd = 'Looking for a Python engineer who knows Docker and AWS in a fast growing team.'
    keyword_heavy = match_score(resume, jd, weights={'keyword': 1, 'semantic': 0})
    semantic_heavy = match_score(resume, jd, weights={'keyword': 0, 'semantic': 1})
    assert keyword_heavy['score'] != semantic_heavy['score']
    assert keyword_heavy['details']['weights'] == {'keyword': 1.0, 'semantic': 0.0}


def test_weights_are_normalised_from_percentages():
    result = match_score('python', 'python', weights={'keyword': 70, 'semantic': 30})
    assert result['details']['weights'] == {'keyword': 0.7, 'semantic': 0.3}


def test_invalid_weights_fall_back_to_defaults():
    result = match_score('python', 'python', weights={'keyword': 'abc'})
    assert result['details']['weights'] == {'keyword': 0.6, 'semantic': 0.4}


def test_missing_resume_returns_an_error():
    assert 'error' in match_score('', 'A job description')


def test_missing_jd_falls_back_to_audit(sample_resume):
    assert match_score(sample_resume, '')['mode'] == 'resume'


def test_match_result_is_json_serialisable(sample_resume, sample_jd):
    import json

    result = match_score(sample_resume, sample_jd)
    payload = json.loads(json.dumps(result))
    assert payload['mode'] == 'match'
    assert payload['ats']['score'] == result['ats']['score']


def test_breakdown_weights_sum_to_one_hundred(sample_resume, sample_jd):
    result = match_score(sample_resume, sample_jd)
    assert sum(item['weight'] for item in result['breakdown']) == 100


def test_job_title_is_guessed_from_the_posting(sample_jd, sample_resume):
    assert 'Engineer' in match_score(sample_resume, sample_jd)['job_title']


def test_explicit_job_title_wins(sample_resume, sample_jd):
    result = match_score(sample_resume, sample_jd, job_title='Staff Platform Engineer')
    assert result['job_title'] == 'Staff Platform Engineer'


def test_category_breakdown_covers_every_jd_skill(sample_resume, sample_jd):
    result = match_score(sample_resume, sample_jd)
    counted = sum(row['total'] for row in result['skills']['by_category'])
    assert counted == len(result['skills']['matched']) + len(result['skills']['missing'])
