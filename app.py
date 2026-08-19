"""Resume ATS Analyzer - Flask web app, JSON API and CLI.

Run the server:      python app.py --serve
Score from the CLI:  python app.py --resume resume.txt --jd job.txt
"""

import argparse
import json
import os
import sys
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory

from ats import __version__, extract_text_from_file, match_score
from ats.extract import SUPPORTED_EXTENSIONS, source_label
from ats.skills import TAXONOMY

BASE_DIR = Path(__file__).resolve().parent
SAMPLES_DIR = BASE_DIR / 'samples'
MAX_UPLOAD_MB = int(os.environ.get('MAX_UPLOAD_MB', '5'))


def create_app() -> Flask:
    app = Flask(__name__)
    app.config['MAX_CONTENT_LENGTH'] = MAX_UPLOAD_MB * 1024 * 1024
    app.config['JSON_SORT_KEYS'] = False
    app.config['TEMPLATES_AUTO_RELOAD'] = True
    register_routes(app)
    register_error_handlers(app)
    return app


# --------------------------------------------------------------------------- #
# Request parsing
# --------------------------------------------------------------------------- #

def _read_upload(field: str):
    """Return ``(text, source, filename)`` for an uploaded file field, if present."""
    upload = request.files.get(field)
    if not upload or not upload.filename:
        return '', None, None
    name = upload.filename
    if not name.lower().endswith(SUPPORTED_EXTENSIONS):
        return '', 'unsupported', name
    text, source = extract_text_from_file(upload.read(), name)
    return text, source, name


def _collect_inputs():
    """Pull resume/JD text out of a multipart form or a JSON body."""
    payload = request.get_json(silent=True) or {}
    sources = {}

    resume, resume_source, resume_name = _read_upload('resume_file')
    if not resume:
        resume = (request.form.get('resume_text') or payload.get('resume') or '').strip()
    if resume_source:
        sources['resume'] = {'type': resume_source, 'label': source_label(resume_source),
                             'filename': resume_name}

    jd, jd_source, jd_name = _read_upload('jd_file')
    if not jd:
        jd = (request.form.get('jd_text') or payload.get('jd') or '').strip()
    if jd_source:
        sources['jd'] = {'type': jd_source, 'label': source_label(jd_source), 'filename': jd_name}

    weights = payload.get('weights')
    raw_weight = request.form.get('keyword_weight', payload.get('keyword_weight'))
    if weights is None and raw_weight is not None:
        try:
            keyword = float(raw_weight)
            if keyword > 1:
                keyword /= 100.0
            keyword = min(max(keyword, 0.0), 1.0)
            weights = {'keyword': keyword, 'semantic': 1.0 - keyword}
        except (TypeError, ValueError):
            weights = None

    job_title = (request.form.get('job_title') or payload.get('job_title') or '').strip() or None
    return resume, jd, weights, job_title, sources


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #

def register_routes(app: Flask) -> None:

    @app.route('/', methods=['GET'])
    def index():
        return render_template('index.html', version=__version__, max_upload_mb=MAX_UPLOAD_MB)

    @app.route('/api/health', methods=['GET'])
    def health():
        return jsonify({
            'status': 'ok',
            'version': __version__,
            'ocr_available': _ocr_available(),
            'max_upload_mb': MAX_UPLOAD_MB,
            'supported_formats': list(SUPPORTED_EXTENSIONS),
        })

    @app.route('/api/analyze', methods=['POST'])
    def api_analyze():
        """Single entry point: accepts multipart uploads, form fields or JSON."""
        resume, jd, weights, job_title, sources = _collect_inputs()

        if not resume:
            return jsonify({'error': _upload_error(sources)}), 400

        result = match_score(resume, jd, weights=weights, job_title=job_title)
        if 'error' in result:
            return jsonify(result), 400

        result['sources'] = sources
        result['documents'] = {'resume': resume, 'jd': jd}
        return jsonify(result)

    # Legacy endpoints kept so existing scripts and tests keep working.
    @app.route('/analyze_api', methods=['POST'])
    def analyze_api():
        return api_analyze()

    @app.route('/score', methods=['POST'])
    @app.route('/api/score', methods=['POST'])
    def score():
        data = request.get_json(silent=True) or {}
        resume = (data.get('resume') or '').strip()
        jd = (data.get('jd') or '').strip()
        if not resume:
            return jsonify({'error': 'Provide a resume in the JSON payload.'}), 400
        result = match_score(resume, jd, weights=data.get('weights'), job_title=data.get('job_title'))
        if 'error' in result:
            return jsonify(result), 400
        return jsonify(result)

    @app.route('/analyze', methods=['POST'])
    def analyze():
        """Progressive-enhancement fallback: renders results server-side."""
        resume, jd, weights, job_title, sources = _collect_inputs()
        if not resume:
            return render_template('index.html', version=__version__,
                                   max_upload_mb=MAX_UPLOAD_MB,
                                   error=_upload_error(sources)), 400
        result = match_score(resume, jd, weights=weights, job_title=job_title)
        if 'error' in result:
            return render_template('index.html', version=__version__,
                                   max_upload_mb=MAX_UPLOAD_MB, error=result['error']), 400
        return render_template('result.html', result=result, resume=resume, jd=jd,
                               sources=sources, version=__version__)

    @app.route('/api/samples', methods=['GET'])
    def samples():
        return jsonify({
            'resume': _read_sample('sample_resume.txt'),
            'jd': _read_sample('sample_jd.txt'),
        })

    @app.route('/api/skills', methods=['GET'])
    def skills():
        return jsonify({'categories': {c: sorted(s.keys()) for c, s in TAXONOMY.items()}})

    @app.route('/favicon.svg')
    def favicon():
        return send_from_directory(app.static_folder, 'favicon.svg')


def register_error_handlers(app: Flask) -> None:

    def wants_json() -> bool:
        return request.path.startswith('/api') or request.path in ('/score', '/analyze_api') \
            or request.accept_mimetypes.best == 'application/json'

    @app.errorhandler(404)
    def not_found(_error):
        if wants_json():
            return jsonify({'error': 'Not found.'}), 404
        return render_template('error.html', code=404, message='That page does not exist.',
                               version=__version__), 404

    @app.errorhandler(413)
    def too_large(_error):
        message = 'File is too large. The limit is {} MB.'.format(MAX_UPLOAD_MB)
        if wants_json():
            return jsonify({'error': message}), 413
        return render_template('error.html', code=413, message=message, version=__version__), 413

    @app.errorhandler(500)
    def server_error(error):  # pragma: no cover - defensive
        app.logger.exception('Unhandled error: %s', error)
        if wants_json():
            return jsonify({'error': 'Something went wrong while analysing the documents.'}), 500
        return render_template('error.html', code=500,
                               message='Something went wrong while analysing the documents.',
                               version=__version__), 500


def _upload_error(sources: dict, field: str = 'resume') -> str:
    """Explain *why* an upload produced no text, rather than 'add a resume'."""
    source = (sources.get(field) or {}).get('type')
    name = (sources.get(field) or {}).get('filename') or 'that file'
    if source == 'unsupported':
        return ('We cannot read {}. Supported formats: PDF, DOCX, TXT, MD, PNG, JPG.'
                .format(name))
    if source == 'ocr_unavailable':
        return ('{} looks like a scan and no OCR engine (Tesseract) is installed on this '
                'server. Paste the text instead, or export a text-based PDF.'.format(name))
    if source == 'unreadable':
        return 'We could not parse {}. Try re-exporting it, or paste the text.'.format(name)
    return 'Add a resume - upload a file or paste the text.'


def _ocr_available() -> bool:
    try:
        import pytesseract
        pytesseract.get_tesseract_version()
        return True
    except Exception:
        return False


def _read_sample(name: str) -> str:
    for candidate in (SAMPLES_DIR / name, BASE_DIR / name):
        if candidate.exists():
            return candidate.read_text(encoding='utf-8')
    return ''


app = create_app()


# --------------------------------------------------------------------------- #
# CLI
# --------------------------------------------------------------------------- #

def _load(path: str) -> str:
    data = Path(path).read_bytes()
    text, source = extract_text_from_file(data, path)
    if not text:
        raise SystemExit('Could not read {} ({}).'.format(path, source_label(source)))
    return text


def _print_report(result: dict) -> None:
    bar_width = 28
    print()
    print('  Resume ATS Analyzer v{}'.format(__version__))
    print('  ' + '-' * 46)
    score = result['score']
    filled = int(round(score / 100 * bar_width))
    print('  {:<20} {:>5.1f}%  [{}{}]'.format(
        'Overall' if result['mode'] == 'match' else 'ATS readiness',
        score, '#' * filled, '.' * (bar_width - filled)))
    print('  {:<20} {:>5}'.format('Verdict', result['grade']['label']))
    print()
    for item in result['breakdown']:
        filled = int(round(item['score'] / 100 * bar_width))
        print('  {:<20} {:>5.1f}%  [{}{}]'.format(
            item['label'][:20], item['score'], '#' * filled, '.' * (bar_width - filled)))

    if result['mode'] == 'match':
        matched = [s['name'] for s in result['skills']['matched']]
        missing = [s['name'] for s in result['skills']['missing']]
        print()
        print('  Matched skills ({}): {}'.format(len(matched), ', '.join(matched) or 'none'))
        print('  Missing skills ({}): {}'.format(len(missing), ', '.join(missing) or 'none'))

    print()
    print('  Recommendations')
    for rec in result['recommendations']:
        print('   [{}] {}'.format(rec['severity'].upper(), rec['title']))
        print('        {}'.format(rec['detail']))
    print()


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog='resume-ats-analyzer',
        description='Score a resume against a job description, or audit it on its own.')
    parser.add_argument('--resume', help='Path to a resume (.txt, .md, .pdf, .docx, image)')
    parser.add_argument('--jd', help='Path to a job description file')
    parser.add_argument('--use-samples', action='store_true', help='Score the bundled sample files')
    parser.add_argument('--json', action='store_true', help='Print the raw JSON result')
    parser.add_argument('--keyword-weight', type=float, default=60,
                        help='Keyword weight 0-100 (semantic weight is the remainder)')
    parser.add_argument('--serve', '--run-server', dest='serve', action='store_true',
                        help='Run the web server')
    parser.add_argument('--host', default=os.environ.get('HOST', '127.0.0.1'))
    parser.add_argument('--port', type=int, default=int(os.environ.get('PORT', 5000)))
    parser.add_argument('--debug', action='store_true', help='Run the server in debug mode')
    args = parser.parse_args(argv)

    if args.serve:
        print('  Resume ATS Analyzer running on http://{}:{}'.format(args.host, args.port))
        app.run(host=args.host, port=args.port, debug=args.debug)
        return 0

    if args.use_samples:
        resume_text = _read_sample('sample_resume.txt')
        jd_text = _read_sample('sample_jd.txt')
    else:
        if not args.resume:
            parser.print_help()
            return 1
        resume_text = _load(args.resume)
        jd_text = _load(args.jd) if args.jd else ''

    keyword = min(max(args.keyword_weight, 0), 100) / 100
    result = match_score(resume_text, jd_text,
                         weights={'keyword': keyword, 'semantic': 1 - keyword})
    if 'error' in result:
        print(result['error'], file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        _print_report(result)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
