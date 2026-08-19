"""Backwards-compatible facade over the :mod:`ats` package.

The scoring engine moved into ``ats/`` when it outgrew a single module; this
shim keeps ``from utils import match_score`` working for existing scripts.
"""

from ats.analyzer import (  # noqa: F401
    audit_resume,
    evaluate_resume,
    extract_keywords,
    find_skills,
    jaccard_similarity,
    match_resume_to_jd,
    match_score,
    normalize,
    ranked_keywords,
    tfidf_cosine,
    tokenize,
)
from ats.extract import extract_text_from_file, source_label  # noqa: F401

__all__ = [
    'audit_resume',
    'evaluate_resume',
    'extract_keywords',
    'extract_text_from_file',
    'find_skills',
    'jaccard_similarity',
    'match_resume_to_jd',
    'match_score',
    'normalize',
    'ranked_keywords',
    'source_label',
    'tfidf_cosine',
    'tokenize',
]
