document.addEventListener('DOMContentLoaded', () => {
  const resumeDrop = document.getElementById('resume_drop');
  const jdDrop = document.getElementById('jd_drop');
  const resumeFileInput = document.getElementById('resume_file_input');
  const jdFileInput = document.getElementById('jd_file_input');
  const resumeText = document.getElementById('resume_text');
  const jdText = document.getElementById('jd_text');
  const analyzeBtn = document.getElementById('analyze_btn');
  const kwRange = document.getElementById('keyword_weight');
  const kwLabel = document.getElementById('kw_label');
  const progress = document.getElementById('progress');
  const progressBar = document.getElementById('progress_bar');

  const resultCard = document.getElementById('result_card');
  const scoreBadge = document.getElementById('score_badge');
  const kwScore = document.getElementById('kw_score');
  const semScore = document.getElementById('sem_score');
  const commonKeywords = document.getElementById('common_keywords');
  const recommendationsList = document.getElementById('recommendations');
  const downloadBtn = document.getElementById('download_btn');
  const emptyState = document.getElementById('empty_state');

  const MAX_SIZE = 2 * 1024 * 1024; // 2MB

  function preventDefaults(e) { e.preventDefault(); e.stopPropagation(); }
  ['dragenter','dragover','dragleave','drop'].forEach(evt => {
    resumeDrop.addEventListener(evt, preventDefaults, false);
    jdDrop.addEventListener(evt, preventDefaults, false);
  });

  function handleDrop(dropArea, files, targetTextarea) {
    const f = files[0];
    if (!f) return;
    if (f.size > MAX_SIZE) { alert('File too large. Max 2MB.'); return; }
    // Accept .txt, .pdf, images
    const acceptTxt = f.name.toLowerCase().endsWith('.txt') || f.type.startsWith('text');
    const acceptPdf = f.name.toLowerCase().endsWith('.pdf');
    const acceptImage = f.type.startsWith('image/');
    if (acceptTxt) {
      const reader = new FileReader();
      reader.onload = () => { targetTextarea.value = reader.result; };
      reader.readAsText(f);
    } else if (acceptPdf || acceptImage) {
      // For files we can't preview as text, show a hint and attach the file to the file input
      alert('File attached. It will be processed on the server (PDF/image OCR supported).');
      // set the file input programmatically
      if (targetTextarea === resumeText) {
        resumeFileInput.files = files;
      } else {
        jdFileInput.files = files;
      }
    } else {
      alert('Only .txt, .pdf or image files are supported.');
      return;
    }
  }

  resumeDrop.addEventListener('drop', (e) => handleDrop(resumeDrop, e.dataTransfer.files, resumeText));
  jdDrop.addEventListener('drop', (e) => handleDrop(jdDrop, e.dataTransfer.files, jdText));

  resumeDrop.addEventListener('click', () => resumeFileInput.click());
  jdDrop.addEventListener('click', () => jdFileInput.click());

  resumeFileInput.addEventListener('change', (e) => handleDrop(resumeFileInput, e.target.files, resumeText));
  jdFileInput.addEventListener('change', (e) => handleDrop(jdFileInput, e.target.files, jdText));

  kwRange.addEventListener('input', (e) => { kwLabel.textContent = e.target.value + '%'; });

  function showProgress() {
    progress.style.display = 'block';
    progressBar.style.width = '20%';
    progressBar.classList.add('progress-bar-animated');
  }
  function hideProgress() {
    progress.style.display = 'none';
    progressBar.style.width = '0%';
    progressBar.classList.remove('progress-bar-animated');
  }

  analyzeBtn.addEventListener('click', async (e) => {
    e.preventDefault();
    const r = resumeText.value.trim();
    const j = jdText.value.trim();

    // Allow resume-only analysis: require at least a resume (file or text)
    if (!r && !resumeFileInput.files.length) { alert('Provide a resume (paste text or drop a file). You may leave the Job Description empty for resume-only analysis.'); return; }

    // compute weights
    const kw = parseInt(kwRange.value, 10);
    const sem = 100 - kw;

    showProgress();
    // fake incremental progress
    let pct = 20;
    const progInt = setInterval(() => { pct = Math.min(95, pct + Math.random() * 10); progressBar.style.width = pct + '%'; }, 200);

    try {
      // If either file input has a file, use FormData and call the API endpoint that accepts files
      let data;
      if (resumeFileInput.files.length || jdFileInput.files.length) {
        const form = new FormData();
        if (resumeFileInput.files.length) form.append('resume_file', resumeFileInput.files[0]);
        else form.append('resume_text', r);
        if (jdFileInput.files.length) form.append('jd_file', jdFileInput.files[0]);
        else form.append('jd_text', j);
        form.append('keyword_weight', kw);

        const resp = await fetch('/analyze_api', { method: 'POST', body: form });
        data = await resp.json();
        if (data.error) { alert(data.error); return; }
      } else {
        const resp = await fetch('/score', {
          method: 'POST', headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({resume: r, jd: j, weights: {keyword: kw, semantic: sem}})
        });
        data = await resp.json();
        if (data.error) { alert(data.error); return; }
      }

      clearInterval(progInt);
      progressBar.style.width = '100%';
      setTimeout(() => hideProgress(), 250);


      // display
      scoreBadge.textContent = data.score + '%';

      // If resume-only mode
      if (data.mode === 'resume') {
        document.getElementById('result_title').textContent = 'Resume Quality Score';
        document.getElementById('match_details').style.display = 'none';
        document.getElementById('resume_details').style.display = 'block';
        document.getElementById('word_count').textContent = data.details.word_count || 0;
        // show which sections are present
        const sections = data.details.sections || {};
        const present = Object.entries(sections).filter(([k,v]) => v > 0).map(([k,v]) => k).join(', ') || 'None';
        document.getElementById('sections_present').textContent = present;
      } else {
        document.getElementById('result_title').textContent = 'Match Score';
        document.getElementById('match_details').style.display = 'block';
        document.getElementById('resume_details').style.display = 'none';
        kwScore.textContent = data.details.keyword_score + '%';
        semScore.textContent = data.details.semantic_score + '%';
        commonKeywords.textContent = (data.keywords && data.keywords.common && data.keywords.common.length) ? data.keywords.common.join(', ') : '—';
      }

      // Recommendations
      recommendationsList.innerHTML = '';
      if (data.recommendations && data.recommendations.length) {
        data.recommendations.forEach(r => {
          const li = document.createElement('li'); li.textContent = r; recommendationsList.appendChild(li);
        });
      } else {
        const li = document.createElement('li'); li.textContent = 'No recommendations — good match!'; recommendationsList.appendChild(li);
      }

      resultCard.style.display = 'block';
      emptyState.style.display = 'none';

      downloadBtn.onclick = () => {
        const blob = new Blob([JSON.stringify(data, null, 2)], {type: 'application/json'});
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url; a.download = 'resume_analysis.json';
        document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url);
      };

    } catch (err) {
      clearInterval(progInt);
      hideProgress();
      alert('Error analyzing documents. See console for details.');
      console.error(err);
    }
  });
});