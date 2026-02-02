import argparse
from flask import Flask, request, jsonify, render_template
from utils import match_score, extract_text_from_file

app = Flask(__name__)
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024  # 2MB uploads

@app.route('/', methods=['GET'])
def index():
    """Upload form / paste text UI."""
    return render_template('index.html')

@app.route('/analyze', methods=['POST'])
def analyze():
    """Handle form upload or pasted text and render results (HTML page)."""
    # Get resume content
    resume = ''
    resume_source = 'text'
    if 'resume_file' in request.files and request.files['resume_file'].filename:
        f = request.files['resume_file']
        data = f.read()
        text, src = extract_text_from_file(data, f.filename)
        resume = text
        resume_source = src
    else:
        resume = request.form.get('resume_text', '')

    # Get JD content
    jd = ''
    jd_source = 'text'
    if 'jd_file' in request.files and request.files['jd_file'].filename:
        f = request.files['jd_file']
        data = f.read()
        text, src = extract_text_from_file(data, f.filename)
        jd = text
        jd_source = src
    else:
        jd = request.form.get('jd_text', '')

    if not resume:
        return render_template('index.html', error='Provide a resume (file or text).')

    # if JD missing -> evaluate resume quality
    if not jd:
        result = match_score(resume)
        return render_template('result.html', result=result, resume=resume, jd='')

    result = match_score(resume, jd)
    return render_template('result.html', result=result, resume=resume, jd=jd)


# New API endpoint to analyze files and return JSON
@app.route('/analyze_api', methods=['POST'])
def analyze_api():
    """Accepts multipart/form-data (files or text fields) and returns JSON result."""
    # resume
    resume = ''
    if 'resume_file' in request.files and request.files['resume_file'].filename:
        f = request.files['resume_file']
        data = f.read()
        resume, _ = extract_text_from_file(data, f.filename)
    else:
        resume = request.form.get('resume_text', '')

    # jd
    jd = ''
    if 'jd_file' in request.files and request.files['jd_file'].filename:
        f = request.files['jd_file']
        data = f.read()
        jd, _ = extract_text_from_file(data, f.filename)
    else:
        jd = request.form.get('jd_text', '')

    if not resume or not jd:
        # allow resume-only analysis
        result = match_score(resume) if resume else ({'error': 'Provide resume file or text.'})
        if 'error' in result:
            return jsonify(result), 400
        return jsonify(result)

    # weights
    kw = request.form.get('keyword_weight')
    sem = None
    if kw is not None:
        try:
            kw = float(kw)
            if kw > 1:
                kw = kw / 100.0
            sem = 1.0 - kw
        except Exception:
            kw = None

    weights = None
    if kw is not None and sem is not None:
        weights = {'keyword': kw, 'semantic': sem}

    result = match_score(resume, jd, weights=weights) if weights else match_score(resume, jd)
    return jsonify(result)



@app.route('/score', methods=['POST'])
def score():
    """Accepts JSON: {"resume": "...", "jd": "...", "weights": {"keyword": 60, "semantic": 40}} and returns JSON score."""
    data = request.get_json() or {}
    resume = data.get('resume', '')
    jd = data.get('jd', '')

    if not resume or not jd:
        return jsonify({'error': 'Provide both resume and jd in JSON payload.'}), 400

    weights = data.get('weights')
    if weights:
        # normalize weights (allow either 0..1 floats or 0..100 ints)
        kw = float(weights.get('keyword', 0))
        sem = float(weights.get('semantic', 0))
        # if weights look like percentages >1, scale them to 0..1
        if kw > 1 or sem > 1:
            total = kw + sem if (kw + sem) > 0 else 1
            kw = kw / total
            sem = sem / total
        else:
            # assume they sum to 1 or not; normalize
            total = kw + sem if (kw + sem) > 0 else 1
            kw = kw / total
            sem = sem / total
        norm = {'keyword': kw, 'semantic': sem}
        result = match_score(resume, jd, weights=norm)
    else:
        result = match_score(resume, jd)

    return jsonify(result)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Resume ATS Analyzer')
    parser.add_argument('--resume', help='Path to resume text file')
    parser.add_argument('--jd', help='Path to job description text file')
    parser.add_argument('--use-samples', action='store_true', help='Use bundled sample files')
    parser.add_argument('--host', default='127.0.0.1', help='Flask host')
    parser.add_argument('--port', default=5000, type=int, help='Flask port')
    parser.add_argument('--run-server', action='store_true', help='Run the Flask server')
    args = parser.parse_args()

    if args.run_server:
        app.run(host=args.host, port=args.port, debug=True)
    else:
        # CLI mode: compute and print score
        if args.use_samples:
            with open('sample_resume.txt', 'r', encoding='utf-8') as f:
                resume_text = f.read()
            with open('sample_jd.txt', 'r', encoding='utf-8') as f:
                jd_text = f.read()
        else:
            resume_text = ''
            jd_text = ''
            if args.resume:
                with open(args.resume, 'r', encoding='utf-8') as f:
                    resume_text = f.read()
            if args.jd:
                with open(args.jd, 'r', encoding='utf-8') as f:
                    jd_text = f.read()

        if not resume_text or not jd_text:
            print('Provide both resume and job description (or use --use-samples).')
        else:
            result = match_score(resume_text, jd_text)
            print('Score: {:.2f}%'.format(result['score']))
            print('Details:', result['details'])