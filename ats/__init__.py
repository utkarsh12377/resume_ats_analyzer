"""Resume ATS Analyzer - text extraction and scoring engine."""

from .analyzer import (
    audit_resume,
    evaluate_resume,
    extract_keywords,
    find_skills,
    grade_for,
    jaccard_similarity,
    match_resume_to_jd,
    match_score,
    normalize,
    ranked_keywords,
    tfidf_cosine,
    tokenize,
)
from .extract import SUPPORTED_EXTENSIONS, extract_text_from_file, source_label
from .skills import TAXONOMY, canonical_skill, category_for

__version__ = '1.0.0'

__all__ = [
    'audit_resume',
    'evaluate_resume',
    'extract_keywords',
    'extract_text_from_file',
    'find_skills',
    'grade_for',
    'jaccard_similarity',
    'match_resume_to_jd',
    'match_score',
    'normalize',
    'ranked_keywords',
    'source_label',
    'tfidf_cosine',
    'tokenize',
    'canonical_skill',
    'category_for',
    'SUPPORTED_EXTENSIONS',
    'TAXONOMY',
    '__version__',
]
