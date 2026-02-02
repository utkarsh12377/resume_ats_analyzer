import re
import string
import io
from typing import Tuple
from PIL import Image
import pytesseract
import fitz  # PyMuPDF
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Small stopword list for simplicity, extended to exclude JD boilerplate
STOPWORDS = set([
    'the', 'and', 'or', 'in', 'on', 'for', 'with', 'a', 'an', 'to', 'of', 'by', 'is', 'are', 'that',
    'we', 'seeking', 'seeker', 'seeks', 'candidate', 'candidates', 'should', 'must', 'ability', 'skills', 'skill',
    'experience', 'experienced', 'required', 'plus', 'knowledge', 'looking', 'you', 'your', 'role', 'responsibilities',
    # JD boilerplate / tokens to ignore
    'n', 'software', 'engineer', 'building', 'apis', 'be', 'have', 'familiar', 'platforms', 'containerization'
])


def extract_text_from_file(file_bytes: bytes, filename: str) -> Tuple[str, str]:
    """Extract text from a file (txt, pdf, image). Returns (text, source_type).

    source_type is one of: 'txt', 'pdf_text', 'pdf_ocr', 'image_ocr', 'unknown'.
    """
    name = (filename or '').lower()
    # TXT
    if name.endswith('.txt'):
        try:
            return file_bytes.decode('utf-8', errors='ignore'), 'txt'
        except Exception:
            return file_bytes.decode('latin-1', errors='ignore'), 'txt'

    # PDF
    if name.endswith('.pdf'):
        try:
            doc = fitz.open(stream=file_bytes, filetype='pdf')
            text_pages = []
            for page in doc:
                text_pages.append(page.get_text())
            text = '\n'.join(text_pages).strip()
            if len(text) > 20:
                return text, 'pdf_text'
            # fallback: render pages to images and OCR
            ocr_texts = []
            for page in doc:
                pix = page.get_pixmap(dpi=150)
                img = Image.open(io.BytesIO(pix.tobytes()))
                ocr_texts.append(pytesseract.image_to_string(img))
            return '\n'.join(ocr_texts).strip(), 'pdf_ocr'
        except Exception:
            return '', 'unknown'

    # Image
    if name.endswith('.png') or name.endswith('.jpg') or name.endswith('.jpeg') or name.endswith('.tiff'):
        try:
            img = Image.open(io.BytesIO(file_bytes))
            text = pytesseract.image_to_string(img)
            return text.strip(), 'image_ocr'
        except Exception:
            return '', 'unknown'

    return '', 'unknown'


def normalize(text: str) -> str:
    # handle literal escape sequences like "\n" that might appear in sample files
    text = text.replace('\\n', ' ').replace('\\r', ' ')
    text = text.lower()
    text = re.sub(r"[{}]".format(re.escape(string.punctuation)), " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_keywords(text: str, top_n: int = 50) -> list:
    """Return an ordered list of keywords (most frequent non-stopword tokens)."""
    text = normalize(text)
    tokens = [t for t in text.split() if t not in STOPWORDS and len(t) > 1]
    freqs = {}
    for t in tokens:
        freqs[t] = freqs.get(t, 0) + 1
    # sort by frequency and return top_n
    keywords = [t for t, _ in sorted(freqs.items(), key=lambda x: x[1], reverse=True)[:top_n]]
    return keywords


def jaccard_similarity(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    inter = a.intersection(b)
    union = a.union(b)
    return len(inter) / len(union)


def tfidf_cosine(a: str, b: str) -> float:
    vect = TfidfVectorizer().fit([a, b])
    m = vect.transform([a, b])
    sim = cosine_similarity(m[0], m[1])[0][0]
    return float(sim)


def evaluate_resume(resume_text: str) -> dict:
    """Evaluate a single resume for quality and completeness and return a score 0..100 with recommendations.

    Checks presence of contact info, summary, skills, experience, education, projects, length, and bullet usage.
    """
    text = normalize(resume_text)
    words = text.split()
    word_count = len(words)

    # heuristics
    has_email = bool(re.search(r"[\w\.-]+@[\w\.-]+\.[a-z]{2,}", resume_text, re.I))
    has_phone = bool(re.search(r"\+?\d[\d\s\-\(\)]{7,}\d", resume_text))
    has_summary = len(re.findall(r"\bsummary\b|\bprofessional summary\b|\boverview\b", text)) > 0 or (word_count > 100 and resume_text.strip().split('\n')[0].strip().count(' ') > 4)
    has_skills = len(re.findall(r"\bskills\b", text)) > 0 or len(re.findall(r"\b(\w+),\s*\w+\b", text)) > 5 and 'skills' in text
    has_experience = len(re.findall(r"\bexperience\b|\bworked at\b|\bat\b", text)) > 0
    has_education = len(re.findall(r"\b(bachelor|master|b\.sc|m\.sc|bsc|msc|degree|university|college)\b", text)) > 0
    bullet_points = len(re.findall(r"\n\s*[-•*]\s+", resume_text))

    # scores for each aspect
    scores = {}
    scores['contact'] = 20 if (has_email or has_phone) else 0
    scores['summary'] = 20 if has_summary else 0
    scores['skills'] = 20 if has_skills else 0
    scores['experience'] = 20 if has_experience else 0
    scores['education'] = 10 if has_education else 0
    # bonus for length and bullets
    length_score = 10 if word_count >= 200 else max(0, int((word_count/200)*10))
    bullet_score = min(10, bullet_points * 2)

    raw_score = scores['contact'] + scores['summary'] + scores['skills'] + scores['experience'] + scores['education'] + length_score + bullet_score
    final_score = round(min(100, raw_score), 2)

    recommendations = []
    if not has_email and not has_phone:
        recommendations.append('Add contact information (email and/or phone) at the top so recruiters can reach you.')
    if not has_summary:
        recommendations.append('Add a short professional summary (2-4 lines) highlighting your main skills and impact.')
    if not has_skills:
        recommendations.append('Add a clear Skills section listing technologies and tools (e.g., Python, Docker, AWS).')
    if not has_experience:
        recommendations.append('Add work experience entries with bullet points that describe achievements and results.')
    if not has_education:
        recommendations.append('Include education details (degree, institution, graduation year) if applicable.')
    if word_count < 150:
        recommendations.append('Consider adding more details about projects and outcomes; aim for 200+ words.')
    if bullet_points < 3:
        recommendations.append('Use bullet points for responsibilities and achievements to improve readability and ATS parsing.')
    if not recommendations:
        recommendations.append('Your resume has the main sections covered — consider adding metrics (numbers) to project bullets for extra impact.')

    return {
        'score': final_score,
        'details': {
            'word_count': word_count,
            'sections': scores,
            'length_score': length_score,
            'bullet_score': bullet_score
        },
        'recommendations': recommendations,
        'mode': 'resume'
    }


def match_score(resume_text: str, jd_text: str = None, weights: dict = None) -> dict:
    """Compute a composite score (0-100) using keyword overlap and TF-IDF cosine similarity.

    If `jd_text` is empty or None, evaluate the resume for quality instead.
    """
    if not jd_text:
        return evaluate_resume(resume_text)

    weights = weights or {'keyword': 0.6, 'semantic': 0.4}
    resume_norm = normalize(resume_text)
    jd_norm = normalize(jd_text)

    keywords_resume_list = extract_keywords(resume_norm)
    keywords_jd_list = extract_keywords(jd_norm)

    keywords_resume = set(keywords_resume_list)
    keywords_jd = set(keywords_jd_list)

    keyword_score = jaccard_similarity(keywords_resume, keywords_jd)  # 0..1
    semantic_score = tfidf_cosine(resume_norm, jd_norm)  # 0..1

    combined = (keyword_score * weights['keyword'] + semantic_score * weights['semantic'])
    # scale to percentage
    final_score = round(combined * 100, 2)

    # common keywords in JD order (most relevant to the job)
    common_keywords = [k for k in keywords_jd_list if k in keywords_resume][:10]

    # missing keywords from the JD that are not in the resume
    missing_keywords = [k for k in keywords_jd_list if k not in keywords_resume][:10]

    # small hint map for common skills/keywords
    HINTS = {
        'docker': 'Add Docker experience or mention containerized projects (Dockerfiles, containers).',
        'kubernetes': 'Add Kubernetes experience (clusters, deployments, helm charts).',
        'aws': 'Highlight specific AWS services you used (EC2, S3, Lambda, RDS).',
        'sql': 'Mention databases and SQL queries, optimizations, and schema design.',
        'elasticsearch': 'Mention Elasticsearch usage (indices, queries, scaling).',
        'testing': 'Add unit/integration tests and mention test frameworks (pytest, unittest).',
        'ci/cd': 'Add CI/CD pipeline experience (GitHub Actions, Jenkins, CircleCI).',
        'pipelines': 'Add experience building CI/CD pipelines (GitHub Actions, Jenkins).',
        'rest': 'Mention RESTful APIs you built and the frameworks used (Flask, FastAPI).',
        'flask': 'Mention Flask projects, endpoints, and architecture decisions.',
        'python': 'Highlight Python projects, libraries used, and contributions.'
    }

    recommendations = []
    if missing_keywords:
        recommendations.append("The job description mentions these important keywords that are missing from your resume: " + ", ".join(missing_keywords))
        for k in missing_keywords:
            hint = HINTS.get(k)
            if hint:
                recommendations.append(hint)
            else:
                recommendations.append(f"Consider adding experience or projects that demonstrate '{k}'.")
    else:
        recommendations.append('Keywords from the job description are well represented in your resume.')

    # Add general recommendations based on low scores
    if keyword_score * 100 < 40:
        recommendations.append('Keyword overlap is low — include relevant keywords in your summary, skills section, and project bullet points.')
    if semantic_score * 100 < 55:
        recommendations.append('Semantic similarity is moderate/low — add concrete project descriptions, metrics, and technologies to improve match.')

    return {
        'score': final_score,
        'details': {
            'keyword_score': round(keyword_score * 100, 2),
            'semantic_score': round(semantic_score * 100, 2),
            'weights': weights
        },
        'keywords': {
            'resume': keywords_resume_list,
            'jd': keywords_jd_list,
            'common': common_keywords,
            'missing': missing_keywords
        },
        'recommendations': recommendations
    }
