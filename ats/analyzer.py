"""Scoring engine: resume quality auditing and resume-vs-job-description matching.

Two independent axes are reported, because they answer different questions:

* **Match score** - how well this resume answers *this* job description
  (skill coverage + keyword overlap + semantic similarity).
* **ATS readiness** - how well the resume survives an applicant tracking
  system at all (contact details, sections, bullets, metrics, formatting).

Every number in the output is accompanied by the evidence that produced it, so
the UI can explain *why* a score is what it is.
"""

import re
import string
from collections import Counter
from datetime import datetime, timezone
from typing import Dict, List, Optional

from .skills import (
    ACTION_VERBS,
    ALL_TERMS,
    BOILERPLATE,
    SECTION_PATTERNS,
    canonical_skill,
    category_for,
    display_name,
    hint_for,
)

DEFAULT_WEIGHTS = {'keyword': 0.6, 'semantic': 0.4}

# How the three match components combine into the headline match score.
SKILL_WEIGHT = 0.40
TEXT_WEIGHT = 0.60  # split between keyword/semantic by the user-supplied weights

# Raw keyword recall and cosine similarity have realistic ceilings well below 100%
# (no resume repeats a job ad's benefits section), so both are scaled against an
# empirical "excellent" level before being reported. Perfect stays perfect, and
# the unscaled figures remain available under details.raw.
KEYWORD_CEILING = 0.65
SEMANTIC_CEILING = 0.55

EMAIL_RE = re.compile(r'[\w.+-]+@[\w-]+\.[\w.]{2,}')
# Deliberately permissive: covers +91 98765 43210, (555) 123-4567, 555.123.4567.
PHONE_RE = re.compile(r'(?:\+\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)[\s.-]?)?\d{3,5}[\s.-]?\d{3,5}(?:[\s.-]?\d{2,4})?')
URL_RE = re.compile(r'(?:https?://|www\.)[^\s,;)]+', re.I)
LINKEDIN_RE = re.compile(r'linkedin\.com/in/[\w-]+', re.I)
GITHUB_RE = re.compile(r'github\.com/[\w-]+', re.I)
BULLET_RE = re.compile(r'^\s*[-*•●▪·>]\s+', re.M)
NUMBER_RE = re.compile(r'\b\d[\d,.]*\s*(?:%|percent|k\b|m\b|x\b|\+)?')
METRIC_RE = re.compile(r'(\d+\s*%|\$\s*\d|\b\d[\d,.]*\s*(?:k|m|bn|million|billion|users|customers|requests|hours|days|x)\b|\b\d+\s*(?:\+|times)\b)', re.I)
YEARS_RE = re.compile(r'(\d{1,2})\+?\s*(?:\+\s*)?years?', re.I)
DATE_RANGE_RE = re.compile(
    r'\b((?:19|20)\d{2})\s*(?:-{1,2}|–|—|to)\s*(present|current|(?:19|20)\d{2})\b', re.I)
REQUIRED_LINE_RE = re.compile(r'\b(require|required|must have|must-have|essential|minimum|you have|responsibilities)\b', re.I)


# --------------------------------------------------------------------------- #
# Text helpers
# --------------------------------------------------------------------------- #

def normalize(text: str) -> str:
    """Lowercase, strip punctuation and collapse whitespace, keeping tech tokens intact."""
    if not text:
        return ''
    text = text.replace('\\n', ' ').replace('\\r', ' ')
    text = text.lower()
    # Keep the characters that are meaningful inside skill names (c++, ci/cd, node.js).
    keep = {'+', '#', '/', '.', '-'}
    punctuation = ''.join(ch for ch in string.punctuation if ch not in keep)
    text = text.translate(str.maketrans(punctuation, ' ' * len(punctuation)))
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def stem(token: str) -> str:
    """Very small suffix stripper so "APIs"/"API" and "designed"/"design" agree.

    A real stemmer (Porter) over-trims tech vocabulary - "kubernetes" becomes
    "kubernet" - so this only removes the endings that actually cause misses.
    """
    if len(token) < 4 or not token.isalpha():
        return token
    if token.endswith('ies') and len(token) > 4:
        return token[:-3] + 'y'
    if token.endswith('sses'):
        return token[:-2]
    # "analysis"/"status"/"business" keep their ending; "apis"/"services" lose it.
    if token.endswith('s') and not token.endswith(('ss', 'us', 'sis')):
        return token[:-1]
    if len(token) >= 7 and token.endswith('ing'):
        return token[:-3]
    if len(token) >= 6 and token.endswith('ed'):
        return token[:-2]
    return token


def tokenize(text: str, apply_stem: bool = True) -> List[str]:
    """Content-bearing tokens: no boilerplate, no single characters, no bare numbers."""
    tokens = []
    for raw in normalize(text).split():
        token = raw.strip('.-/')
        if not token or token in BOILERPLATE:
            continue
        if len(token) < 2 and token not in {'r', 'c'}:
            continue
        if token.replace('.', '').isdigit():
            continue
        token = stem(token) if apply_stem else token
        if token in BOILERPLATE:
            continue
        tokens.append(token)
    return tokens


def extract_keywords(text: str, top_n: int = 40) -> List[str]:
    """Most frequent content words, most frequent first."""
    return [term for term, _ in ranked_keywords(text, top_n)]


def ranked_keywords(text: str, top_n: int = 40) -> List[tuple]:
    """``[(term, count), ...]`` ordered by frequency then alphabetically."""
    counts = Counter(tokenize(text))
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return ranked[:top_n]


def find_skills(text: str) -> Dict[str, int]:
    """Detect known skills in text, returning ``{canonical_skill: mentions}``.

    Longer aliases are matched first and their spans removed, so "machine
    learning" is never double-counted as "learning".
    """
    if not text:
        return {}
    haystack = ' ' + normalize(text) + ' '
    found: Counter = Counter()
    for term in ALL_TERMS:
        # Word-form tolerance ("mentor" also matches "mentored"/"mentoring"), but only
        # for longer alphabetic terms - "go" must never match "going".
        suffixes = r'(?:s|es|ed|ing|d)?' if len(term) >= 5 and term.replace(' ', '').isalpha() else ''
        pattern = r'(?<![\w+#.])' + re.escape(term) + suffixes + r'(?![\w+#])'
        matches = list(re.finditer(pattern, haystack))
        if not matches:
            continue
        found[canonical_skill(term)] += len(matches)
        # Blank out the matched spans so shorter aliases cannot re-match them.
        haystack = re.sub(pattern, lambda m: ' ' * len(m.group(0)), haystack)
    return dict(found)


def jaccard_similarity(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def tfidf_cosine(a: str, b: str) -> float:
    """TF-IDF cosine similarity between two documents.

    The vectoriser is fitted on the *lines* of both documents rather than on the
    two documents themselves. With a two-document corpus every shared term gets
    a lower IDF than every unique term, which inverts the thing we are measuring;
    fitting per line restores a meaningful IDF (common phrasing is damped,
    distinctive vocabulary counts).
    """
    if not a.strip() or not b.strip():
        return 0.0

    doc_a, doc_b = ' '.join(tokenize(a)), ' '.join(tokenize(b))
    if not doc_a or not doc_b:
        return 0.0

    corpus = []
    for text in (a, b):
        for line in text.split('\n'):
            line_tokens = tokenize(line)
            if len(line_tokens) > 2:
                corpus.append(' '.join(line_tokens))

    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        multi_line = len(corpus) >= 4
        vectorizer = TfidfVectorizer(sublinear_tf=True, use_idf=multi_line)
        vectorizer.fit(corpus if multi_line else [doc_a, doc_b])
        matrix = vectorizer.transform([doc_a, doc_b])
        return float(cosine_similarity(matrix[0], matrix[1])[0][0])
    except ValueError:
        # Happens when both documents are pure stopwords - fall back to overlap.
        return jaccard_similarity(set(doc_a.split()), set(doc_b.split()))


# --------------------------------------------------------------------------- #
# Resume audit (ATS readiness)
# --------------------------------------------------------------------------- #

def _check(check_id, label, earned, maximum, detail, tip=None):
    if earned >= maximum:
        status = 'pass'
    elif earned <= 0:
        status = 'fail'
    else:
        status = 'warn'
    return {
        'id': check_id,
        'label': label,
        'status': status,
        'points': round(earned, 1),
        'max': maximum,
        'detail': detail,
        'tip': tip,
    }


def detect_sections(text: str) -> Dict[str, bool]:
    lowered = text.lower()
    return {name: bool(re.search(pattern, lowered)) for name, pattern in SECTION_PATTERNS.items()}


def estimate_experience_years(text: str) -> Optional[float]:
    """Best guess at total years of experience from explicit claims or date ranges."""
    explicit = [int(m.group(1)) for m in YEARS_RE.finditer(text) if int(m.group(1)) <= 50]
    if explicit:
        return float(max(explicit))

    spans = []
    current_year = datetime.now(timezone.utc).year
    for match in DATE_RANGE_RE.finditer(text):
        start = int(match.group(1))
        end_token = match.group(2)
        end = current_year if end_token.lower() in ('present', 'current') else int(end_token)
        if start <= end <= current_year + 1:
            spans.append(end - start)
    if spans:
        return float(min(sum(spans), 50))
    return None


def audit_resume(resume_text: str) -> dict:
    """Score a resume on ATS readiness alone (no job description needed)."""
    text = resume_text or ''
    words = tokenize(text)
    all_words = normalize(text).split()
    word_count = len(all_words)
    lines = [line.strip() for line in text.split('\n') if line.strip()]
    bullets = BULLET_RE.findall(text)
    bullet_count = len(bullets)
    bullet_lines = [line for line in lines if re.match(r'^[-*•●▪·>]\s+', line)]

    emails = EMAIL_RE.findall(text)
    # A real phone number has at least 8 digits; this filters out years and metrics.
    phones = [p for p in PHONE_RE.findall(text) if len(re.sub(r'\D', '', p)) >= 8]
    linkedin = LINKEDIN_RE.search(text)
    github = GITHUB_RE.search(text)
    urls = URL_RE.findall(text)

    sections = detect_sections(text)
    skills_found = find_skills(text)
    metrics = METRIC_RE.findall(text)
    # Action verbs are past tense ("migrated"), so match before stemming.
    action_verb_hits = sorted({w for w in tokenize(text, apply_stem=False) if w in ACTION_VERBS})

    checks: List[dict] = []

    # 1. Contact details (15)
    contact_bits = []
    contact_points = 0.0
    if emails:
        contact_points += 7
        contact_bits.append('email')
    if phones:
        contact_points += 4
        contact_bits.append('phone')
    if linkedin or github or urls:
        contact_points += 4
        contact_bits.append('profile link')
    checks.append(_check(
        'contact', 'Contact details', contact_points, 15,
        'Found: ' + ', '.join(contact_bits) if contact_bits else 'No email, phone or profile link detected.',
        'Put email, phone and a LinkedIn/GitHub URL in the top third of page one.',
    ))

    # 2. Core sections (25)
    core = ['summary', 'skills', 'experience', 'education']
    present_core = [s for s in core if sections.get(s)]
    section_points = len(present_core) * 5.0
    if sections.get('projects') or sections.get('certifications'):
        section_points += 5
    checks.append(_check(
        'sections', 'Standard sections', min(section_points, 25), 25,
        'Detected: ' + ', '.join(s.title() for s in sections if sections[s]) if any(sections.values())
        else 'No standard section headings found.',
        'ATS parsers look for literal headings: Summary, Skills, Experience, Education, Projects.',
    ))

    # 3. Quantified achievements (15)
    metric_points = min(len(metrics) * 3.0, 15)
    checks.append(_check(
        'metrics', 'Quantified impact', metric_points, 15,
        '{} measurable result{} found.'.format(len(metrics), '' if len(metrics) == 1 else 's'),
        'Numbers sell: "cut p95 latency 38%" beats "improved performance".',
    ))

    # 4. Action verbs (10)
    verb_points = min(len(action_verb_hits) * 2.0, 10)
    checks.append(_check(
        'action_verbs', 'Strong action verbs', verb_points, 10,
        'Used: ' + ', '.join(action_verb_hits[:6]) if action_verb_hits else 'No strong action verbs detected.',
        'Open every bullet with a verb: built, led, migrated, reduced.',
    ))

    # 5. Bullet structure (10)
    if bullet_count >= 6:
        bullet_points_score = 10.0
    else:
        bullet_points_score = bullet_count * 1.6
    long_bullets = [b for b in bullet_lines if len(b.split()) > 32]
    if long_bullets:
        bullet_points_score = max(0.0, bullet_points_score - 2)
    checks.append(_check(
        'bullets', 'Bullet formatting', min(bullet_points_score, 10), 10,
        '{} bullet point{} detected{}.'.format(
            bullet_count, '' if bullet_count == 1 else 's',
            '; {} run long (>32 words)'.format(len(long_bullets)) if long_bullets else ''),
        'Aim for 3-5 bullets per role, each one line or two.',
    ))

    # 6. Length (10)
    if 320 <= word_count <= 900:
        length_points, length_detail = 10.0, '{} words - a healthy one-to-two page resume.'.format(word_count)
    elif 250 <= word_count < 320:
        length_points, length_detail = 7.0, '{} words - a little thin for a full resume.'.format(word_count)
    elif 900 < word_count <= 1200:
        length_points, length_detail = 6.0, '{} words - slightly long; tighten older roles.'.format(word_count)
    elif word_count < 250:
        length_points, length_detail = max(0.0, word_count / 250 * 5), '{} words - too short to rank well.'.format(word_count)
    else:
        length_points, length_detail = 3.0, '{} words - long enough that recruiters will skim past detail.'.format(word_count)
    checks.append(_check('length', 'Length', length_points, 10, length_detail,
                         'Target 350-800 words: one page early career, two pages after ~8 years.'))

    # 7. Skills surfaced (15)
    skill_points = min(len(skills_found) * 1.5, 15)
    top_skills = [s for s, _ in sorted(skills_found.items(), key=lambda kv: -kv[1])[:8]]
    checks.append(_check(
        'skills', 'Recognisable skills', skill_points, 15,
        '{} known skills detected{}'.format(
            len(skills_found),
            ': ' + ', '.join(display_name(s) for s in top_skills) if top_skills else '.'),
        'Name tools explicitly - parsers match strings, not implications.',
    ))

    # 8. Parser hygiene (deduction-only, surfaced as warnings)
    warnings = []
    if '|' in text and text.count('|') > 8:
        warnings.append('Table-like pipe characters detected - ATS parsers often scramble tables.')
    if re.search(r'[░-▟■-◿]{3,}', text):
        warnings.append('Decorative block characters detected - replace with plain text.')
    if word_count and len(re.findall(r'[A-Z]{4,}', text)) > 20:
        warnings.append('Heavy use of ALL CAPS - some parsers lowercase it and lose emphasis anyway.')
    if not DATE_RANGE_RE.search(text) and sections.get('experience'):
        warnings.append('No clear date ranges (e.g. "2021 - Present") found next to roles.')
    if emails and len(emails) > 3:
        warnings.append('Multiple email addresses found - keep exactly one.')

    earned = sum(c['points'] for c in checks)
    penalty = min(len(warnings) * 2.5, 10)
    ats_score = round(max(0.0, min(100.0, earned - penalty)), 1)

    recommendations = _audit_recommendations(checks, warnings, sections, word_count, bullet_count)

    return {
        'score': ats_score,
        'checks': checks,
        'warnings': warnings,
        'sections': sections,
        'stats': {
            'word_count': word_count,
            'line_count': len(lines),
            'bullet_count': bullet_count,
            'unique_terms': len(set(words)),
            'skill_count': len(skills_found),
            'metric_count': len(metrics),
            'action_verbs': action_verb_hits,
            'experience_years': estimate_experience_years(text),
            'has_email': bool(emails),
            'has_phone': bool(phones),
            'has_linkedin': bool(linkedin),
            'has_github': bool(github),
        },
        'skills': [
            {'name': name, 'label': display_name(name), 'mentions': count,
             'category': category_for(name)}
            for name, count in sorted(skills_found.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        'recommendations': recommendations,
    }


def _audit_recommendations(checks, warnings, sections, word_count, bullet_count) -> List[dict]:
    recs: List[dict] = []
    by_id = {c['id']: c for c in checks}

    def add(rec_id, title, detail, severity):
        recs.append({'id': rec_id, 'title': title, 'detail': detail,
                     'severity': severity, 'category': 'format', 'items': []})

    if by_id['contact']['status'] != 'pass':
        add('contact', 'Complete your contact block',
            'Recruiters and parsers both start at the top of the page. Include a professional '
            'email, a phone number with country code, and a LinkedIn or GitHub URL.',
            'high' if by_id['contact']['status'] == 'fail' else 'medium')

    missing_core = [s for s in ('summary', 'skills', 'experience', 'education') if not sections.get(s)]
    if missing_core:
        add('sections', 'Add the missing section headings',
            'No heading found for: {}. Use those exact words as headings - ATS parsers key off '
            'them to decide which text is what.'.format(', '.join(s.title() for s in missing_core)),
            'high' if len(missing_core) > 1 else 'medium')

    if by_id['metrics']['status'] != 'pass':
        add('metrics', 'Quantify your results',
            'Most bullets read as duties rather than outcomes. Attach a number to at least half of '
            'them: percentages, latency, revenue, users, time saved, or team size.', 'high')

    if by_id['action_verbs']['status'] != 'pass':
        add('action_verbs', 'Lead with stronger verbs',
            'Replace "responsible for" and "worked on" with verbs that carry ownership: built, led, '
            'migrated, automated, reduced, shipped.', 'medium')

    if bullet_count < 6:
        add('bullets', 'Break prose into bullets',
            'Dense paragraphs get skimmed and parsed badly. Convert each role into 3-5 bullets of '
            'the form: verb + what you built + measurable result.', 'medium')

    if word_count < 250:
        add('length', 'Add substance',
            'The resume is short enough that keyword matching will struggle. Expand projects with '
            'the stack you used, your specific contribution, and the outcome.', 'high')
    elif word_count > 1200:
        add('length', 'Trim the resume',
            'Cut roles older than ten years to a single line and remove skills you would not want '
            'to be interviewed on.', 'low')

    for warning in warnings:
        add('hygiene', 'Fix a parser risk', warning, 'medium')

    if not recs:
        add('polish', 'Strong ATS foundation',
            'Structure, contact details and metrics all check out. Tailor the wording per '
            'application and you are in good shape.', 'low')
    return recs


# --------------------------------------------------------------------------- #
# Resume vs job description
# --------------------------------------------------------------------------- #

def _skill_importance(jd_text: str, skill: str, mentions: int) -> int:
    """1 = nice to have, 2 = important, 3 = critical."""
    importance = 1
    if mentions >= 2:
        importance = 2
    if mentions >= 4:
        importance = 3
    for line in jd_text.split('\n'):
        if REQUIRED_LINE_RE.search(line) and re.search(r'(?<![\w+#])' + re.escape(skill) + r'(?![\w+#])', normalize(line)):
            importance = min(3, importance + 1)
            break
    return importance


def _normalise_weights(weights: Optional[dict]) -> Dict[str, float]:
    if not weights:
        return dict(DEFAULT_WEIGHTS)
    try:
        keyword = float(weights.get('keyword', DEFAULT_WEIGHTS['keyword']))
        semantic = float(weights.get('semantic', DEFAULT_WEIGHTS['semantic']))
    except (TypeError, ValueError):
        return dict(DEFAULT_WEIGHTS)
    total = keyword + semantic
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)
    return {'keyword': round(keyword / total, 4), 'semantic': round(semantic / total, 4)}


def grade_for(score: float) -> dict:
    if score >= 80:
        return {'band': 'excellent', 'label': 'Excellent match',
                'summary': 'This resume lines up closely with the role. Apply, and lead with the matched skills.'}
    if score >= 65:
        return {'band': 'strong', 'label': 'Strong match',
                'summary': 'A competitive application. Closing the few gaps below would make it hard to screen out.'}
    if score >= 45:
        return {'band': 'fair', 'label': 'Fair match',
                'summary': 'You are in range but not obviously on-target. Rework the summary and skills around this job description.'}
    return {'band': 'weak', 'label': 'Needs work',
            'summary': 'As written, keyword screening will likely filter this out. Rewrite around the requirements below.'}


def match_resume_to_jd(resume_text: str, jd_text: str, weights: Optional[dict] = None,
                       job_title: Optional[str] = None) -> dict:
    weights = _normalise_weights(weights)

    resume_norm = normalize(resume_text)
    jd_norm = normalize(jd_text)

    resume_skills = find_skills(resume_text)
    jd_skills = find_skills(jd_text)

    matched, missing = [], []
    weighted_total = 0.0
    weighted_hit = 0.0
    for skill, mentions in sorted(jd_skills.items(), key=lambda kv: (-kv[1], kv[0])):
        importance = _skill_importance(jd_text, skill, mentions)
        weighted_total += importance
        entry = {
            'name': skill,
            'label': display_name(skill),
            'category': category_for(skill),
            'importance': importance,
            'jd_mentions': mentions,
        }
        if skill in resume_skills:
            entry['resume_mentions'] = resume_skills[skill]
            weighted_hit += importance
            matched.append(entry)
        else:
            entry['hint'] = hint_for(skill)
            missing.append(entry)

    extra = [
        {'name': skill, 'label': display_name(skill),
         'category': category_for(skill), 'resume_mentions': count}
        for skill, count in sorted(resume_skills.items(), key=lambda kv: (-kv[1], kv[0]))
        if skill not in jd_skills
    ]

    jd_ranked = ranked_keywords(jd_text, 40)
    jd_terms = [term for term, _ in jd_ranked]
    resume_terms = set(tokenize(resume_text))
    common_keywords = [term for term in jd_terms if term in resume_terms]
    missing_keywords = [term for term in jd_terms if term not in resume_terms]

    keyword_recall = (len(common_keywords) / len(jd_terms)) if jd_terms else 0.0
    semantic_raw = tfidf_cosine(resume_text, jd_text)

    keyword_score = min(100.0, keyword_recall / KEYWORD_CEILING * 100)
    semantic_score = min(100.0, semantic_raw / SEMANTIC_CEILING * 100)
    # With no recognised skills in the JD, keyword recall is the only honest signal.
    skill_score = (weighted_hit / weighted_total * 100) if weighted_total else keyword_score

    text_score = keyword_score * weights['keyword'] + semantic_score * weights['semantic']
    overall = skill_score * SKILL_WEIGHT + text_score * TEXT_WEIGHT
    overall = round(max(0.0, min(100.0, overall)), 1)

    by_category = _category_breakdown(matched, missing)
    audit = audit_resume(resume_text)

    result = {
        'mode': 'match',
        'score': overall,
        'grade': grade_for(overall),
        'job_title': job_title or _guess_job_title(jd_text),
        'breakdown': [
            {'key': 'skill_coverage', 'label': 'Skill coverage', 'score': round(skill_score, 1),
             'weight': round(SKILL_WEIGHT * 100), 'hint': 'Weighted by how often each skill appears in the job description.'},
            {'key': 'keyword_match', 'label': 'Keyword match', 'score': round(keyword_score, 1),
             'weight': round(TEXT_WEIGHT * weights['keyword'] * 100),
             'hint': '{}% of the posting’s key terms appear in your resume, scaled against a realistic ceiling.'
                     .format(round(keyword_recall * 100))},
            {'key': 'semantic_similarity', 'label': 'Semantic similarity', 'score': round(semantic_score, 1),
             'weight': round(TEXT_WEIGHT * weights['semantic'] * 100),
             'hint': 'TF-IDF cosine similarity between the two documents (raw: {}%).'
                     .format(round(semantic_raw * 100))},
        ],
        'details': {
            'keyword_score': round(keyword_score, 2),
            'semantic_score': round(semantic_score, 2),
            'skill_score': round(skill_score, 2),
            'ats_score': audit['score'],
            'weights': weights,
            'raw': {
                'keyword_recall': round(keyword_recall * 100, 2),
                'cosine_similarity': round(semantic_raw * 100, 2),
                'skills_matched': len(matched),
                'skills_required': len(matched) + len(missing),
            },
        },
        'skills': {
            'matched': matched,
            'missing': missing,
            'extra': extra[:20],
            'by_category': by_category,
        },
        'keywords': {
            'resume': extract_keywords(resume_text, 40),
            'jd': jd_terms,
            'jd_ranked': [{'term': t, 'count': c} for t, c in jd_ranked],
            'common': common_keywords[:20],
            'missing': missing_keywords[:20],
        },
        'ats': audit,
        'meta': {
            'resume_words': len(resume_norm.split()),
            'jd_words': len(jd_norm.split()),
            'analyzed_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        },
    }
    result['recommendations'] = _match_recommendations(result, audit)
    return result


def _category_breakdown(matched: List[dict], missing: List[dict]) -> List[dict]:
    categories: Dict[str, dict] = {}
    for entry in matched + missing:
        bucket = categories.setdefault(entry['category'], {'category': entry['category'],
                                                           'matched': 0, 'total': 0, 'missing': []})
        bucket['total'] += 1
    for entry in matched:
        categories[entry['category']]['matched'] += 1
    for entry in missing:
        categories[entry['category']]['missing'].append(entry['name'])
    breakdown = []
    for bucket in categories.values():
        bucket['coverage'] = round(bucket['matched'] / bucket['total'] * 100, 1) if bucket['total'] else 0.0
        breakdown.append(bucket)
    return sorted(breakdown, key=lambda b: (-b['total'], b['category']))


def _guess_job_title(jd_text: str) -> Optional[str]:
    """Pull a plausible role title out of the first few lines of the job description."""
    titles = (r'(senior|junior|lead|principal|staff|sr\.?|jr\.?)?\s*'
              r'(software|backend|back-end|frontend|front-end|full[- ]stack|data|machine learning|ml|devops|cloud|'
              r'mobile|android|ios|qa|security|platform|site reliability)?\s*'
              r'(engineer|developer|scientist|analyst|architect|manager|designer|administrator)')
    for line in (jd_text or '').split('\n')[:8]:
        match = re.search(titles, line, re.I)
        if match and match.group(0).strip():
            return ' '.join(match.group(0).split()).title()
    return None


def _match_recommendations(result: dict, audit: dict) -> List[dict]:
    recs: List[dict] = []
    missing = result['skills']['missing']
    matched = result['skills']['matched']
    details = result['details']

    critical = [m for m in missing if m['importance'] >= 3]
    important = [m for m in missing if m['importance'] == 2]

    if critical:
        recs.append({
            'id': 'critical-skills',
            'title': 'Add the must-have skills you are missing',
            'detail': 'The job description leans hard on {}. If you have touched any of them, get them into '
                      'your summary and skills section verbatim - screening filters match exact strings.'
                      .format(', '.join(m['label'] for m in critical[:5])),
            'severity': 'high',
            'category': 'skills',
            'items': [{'name': m['label'], 'hint': m['hint']} for m in critical[:5]],
        })
    if important:
        recs.append({
            'id': 'important-skills',
            'title': 'Close the secondary skill gaps',
            'detail': 'These appear more than once in the posting: {}.'
                      .format(', '.join(m['label'] for m in important[:6])),
            'severity': 'medium',
            'category': 'skills',
            'items': [{'name': m['label'], 'hint': m['hint']} for m in important[:6]],
        })

    if details['keyword_score'] < 35:
        recs.append({
            'id': 'keyword-density',
            'title': 'Mirror the job description’s language',
            'detail': 'Only {}% of the posting’s key terms appear in your resume. Reuse its exact phrasing '
                      '("{}") instead of synonyms.'
                      .format(round(details['raw']['keyword_recall']),
                              '", "'.join(result['keywords']['missing'][:4]) or 'n/a'),
            'severity': 'high',
            'category': 'keywords',
            'items': [],
        })
    elif details['keyword_score'] < 60:
        recs.append({
            'id': 'keyword-density',
            'title': 'Work a few more of their terms in',
            'detail': 'Missing terms worth adding where they are true: {}.'
                      .format(', '.join(result['keywords']['missing'][:6]) or 'none'),
            'severity': 'medium',
            'category': 'keywords',
            'items': [],
        })

    if details['semantic_score'] < 30:
        recs.append({
            'id': 'semantic',
            'title': 'Rewrite the summary for this role',
            'detail': 'The two documents read as different jobs. Open with a two-line summary naming the role '
                      '{}and the stack the posting asks for.'
                      .format('("' + result['job_title'] + '") ' if result.get('job_title') else ''),
            'severity': 'high',
            'category': 'positioning',
            'items': [],
        })

    if matched and details['skill_score'] >= 60:
        recs.append({
            'id': 'lead-with-strength',
            'title': 'Lead with what already matches',
            'detail': 'You match on {}. Move those to the first third of the resume so a six-second scan lands on them.'
                      .format(', '.join(m['label'] for m in matched[:6])),
            'severity': 'low',
            'category': 'positioning',
            'items': [],
        })

    # Fold in the highest-value formatting fixes so one list covers everything.
    recs.extend([r for r in audit['recommendations'] if r['severity'] == 'high'][:3])

    if not recs:
        recs.append({
            'id': 'ready',
            'title': 'This resume is ready to send',
            'detail': 'Skills, keywords and formatting all check out against this posting.',
            'severity': 'low',
            'category': 'positioning',
            'items': [],
        })
    return recs


# --------------------------------------------------------------------------- #
# Public entry point
# --------------------------------------------------------------------------- #

def evaluate_resume(resume_text: str) -> dict:
    """Resume-only analysis (no job description supplied)."""
    audit = audit_resume(resume_text)
    return {
        'mode': 'resume',
        'score': audit['score'],
        'grade': _resume_grade(audit['score']),
        'breakdown': [
            {'key': c['id'], 'label': c['label'],
             'score': round(c['points'] / c['max'] * 100, 1) if c['max'] else 0.0,
             'weight': c['max'], 'hint': c['detail']}
            for c in audit['checks']
        ],
        'details': {
            'ats_score': audit['score'],
            'word_count': audit['stats']['word_count'],
            'sections': audit['sections'],
            'stats': audit['stats'],
        },
        'ats': audit,
        'skills': {'matched': [], 'missing': [], 'extra': audit['skills'], 'by_category': []},
        'keywords': {'resume': extract_keywords(resume_text, 40), 'jd': [], 'common': [], 'missing': []},
        'recommendations': audit['recommendations'],
        'meta': {
            'resume_words': audit['stats']['word_count'],
            'jd_words': 0,
            'analyzed_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        },
    }


def _resume_grade(score: float) -> dict:
    if score >= 80:
        return {'band': 'excellent', 'label': 'ATS ready',
                'summary': 'Structure, contact details and impact statements all hold up to automated parsing.'}
    if score >= 65:
        return {'band': 'strong', 'label': 'Nearly there',
                'summary': 'A solid resume with a few fixable gaps - see the checklist below.'}
    if score >= 45:
        return {'band': 'fair', 'label': 'Needs tightening',
                'summary': 'Parsers will read this, but recruiters will have to work for the highlights.'}
    return {'band': 'weak', 'label': 'High risk',
            'summary': 'Missing structure that most applicant tracking systems depend on.'}


def match_score(resume_text: str, jd_text: str = None, weights: dict = None,
                job_title: str = None) -> dict:
    """Analyse a resume, against a job description when one is provided."""
    if not (resume_text or '').strip():
        return {'error': 'No resume text supplied.'}
    if not (jd_text or '').strip():
        return evaluate_resume(resume_text)
    return match_resume_to_jd(resume_text, jd_text, weights=weights, job_title=job_title)
