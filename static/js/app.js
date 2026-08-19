/* =============================================================================
   Resume ATS Analyzer — front end
   Progressive enhancement: the form posts to /analyze without JS, and this
   script upgrades it to an in-page async report.
   ========================================================================== */

(function () {
  'use strict';

  var $ = function (id) { return document.getElementById(id); };
  var HISTORY_KEY = 'ats-history';
  var GAUGE_CIRCUMFERENCE = 2 * Math.PI * 68;  // matches r=68 on the gauge circle
  var MAX_HISTORY = 6;

  var el = {
    form: $('analyzeForm'),
    analyzeBtn: $('analyzeBtn'),
    resumeFile: $('resumeFile'),
    jdFile: $('jdFile'),
    resumeText: $('resumeText'),
    jdText: $('jdText'),
    jobTitle: $('jobTitle'),
    weight: $('keywordWeight'),
    weightValue: $('weightValue'),
    results: $('results'),
    empty: $('emptyState'),
    loading: $('loadingState'),
    loadingLabel: $('loadingLabel'),
    toasts: $('toasts'),
    historyCard: $('historyCard'),
    historyList: $('historyList')
  };

  if (!el.form) { return; }

  var state = { result: null };

  /* ------------------------------------------------------------------ utils */

  function esc(value) {
    return String(value === undefined || value === null ? '' : value)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }

  function titleCase(value) {
    return String(value).replace(/(^|[\s/-])([a-z])/g, function (_, pre, ch) {
      return pre + ch.toUpperCase();
    });
  }

  function wordCount(value) {
    var trimmed = (value || '').trim();
    return trimmed ? trimmed.split(/\s+/).length : 0;
  }

  function bytes(size) {
    if (size < 1024) { return size + ' B'; }
    if (size < 1048576) { return (size / 1024).toFixed(1) + ' KB'; }
    return (size / 1048576).toFixed(1) + ' MB';
  }

  function toneFor(score) {
    if (score >= 75) { return 'success'; }
    if (score >= 50) { return ''; }
    if (score >= 30) { return 'warn'; }
    return 'danger';
  }

  var ICONS = {
    ok: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m5 13 4 4L19 7"/></svg>',
    warn: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8v5M12 17v.01"/></svg>',
    fail: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18M6 6l12 12"/></svg>',
    info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8v.01"/></svg>',
    file: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/></svg>',
    close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>',
    download: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5M12 15V3"/></svg>',
    print: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 9V2h12v7M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/><path d="M6 14h12v8H6z"/></svg>',
    copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>'
  };

  /* ----------------------------------------------------------------- toasts */

  function toast(message, kind) {
    var node = document.createElement('div');
    node.className = 'toast toast--' + (kind || 'info');
    node.innerHTML = (kind === 'error' ? ICONS.fail : kind === 'ok' ? ICONS.ok : ICONS.info) +
      '<span>' + esc(message) + '</span>';
    el.toasts.appendChild(node);
    setTimeout(function () {
      node.classList.add('out');
      setTimeout(function () { node.remove(); }, 260);
    }, 3600);
  }

  /* ------------------------------------------------------------------- tabs */

  Array.prototype.forEach.call(document.querySelectorAll('.tab'), function (tab) {
    tab.addEventListener('click', function () {
      var group = tab.dataset.tab;
      var target = tab.dataset.panel;
      document.querySelectorAll('.tab[data-tab="' + group + '"]').forEach(function (other) {
        other.setAttribute('aria-selected', String(other === tab));
      });
      document.querySelectorAll('.panel[data-panel-for="' + group + '"]').forEach(function (panel) {
        panel.hidden = panel.dataset.panel !== target;
      });
    });
  });

  function showTab(group, panel) {
    var tab = document.querySelector('.tab[data-tab="' + group + '"][data-panel="' + panel + '"]');
    if (tab) { tab.click(); }
  }

  /* --------------------------------------------------------------- counters */

  function bindCounter(area, counter) {
    if (!area) { return; }
    var update = function () {
      counter.textContent = wordCount(area.value) + ' words · ' + area.value.length + ' characters';
    };
    area.addEventListener('input', update);
    update();
  }
  bindCounter(el.resumeText, $('resumeCount'));
  bindCounter(el.jdText, $('jdCount'));

  /* --------------------------------------------------------------- dropzone */

  function renderChip(container, input, file) {
    container.innerHTML =
      '<div class="filechip">' +
        '<span class="filechip__icon">' + ICONS.file + '</span>' +
        '<span class="filechip__meta">' +
          '<span class="filechip__name">' + esc(file.name) + '</span>' +
          '<span class="filechip__sub">' + bytes(file.size) + ' · ready to analyze</span>' +
        '</span>' +
        '<button class="icon-btn filechip__x" type="button" aria-label="Remove file">' + ICONS.close + '</button>' +
      '</div>';
    container.querySelector('button').addEventListener('click', function () {
      input.value = '';
      container.innerHTML = '';
    });
  }

  function setupDropzone(zoneId, input, chipId, textarea) {
    var zone = $(zoneId);
    var chip = $(chipId);
    if (!zone) { return; }

    var accept = function (file) {
      if (!file) { return; }
      if (file.size > 5 * 1024 * 1024) {
        toast('That file is larger than 5 MB.', 'error');
        return;
      }
      var transfer = new DataTransfer();
      transfer.items.add(file);
      input.files = transfer.files;
      renderChip(chip, input, file);
      if (textarea) { textarea.value = ''; }
    };

    zone.addEventListener('click', function () { input.click(); });
    zone.addEventListener('keydown', function (event) {
      if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); input.click(); }
    });
    input.addEventListener('change', function () { accept(input.files[0]); });

    ['dragenter', 'dragover'].forEach(function (name) {
      zone.addEventListener(name, function (event) {
        event.preventDefault();
        zone.classList.add('is-dragging');
      });
    });
    ['dragleave', 'drop'].forEach(function (name) {
      zone.addEventListener(name, function (event) {
        event.preventDefault();
        zone.classList.remove('is-dragging');
      });
    });
    zone.addEventListener('drop', function (event) {
      accept(event.dataTransfer.files[0]);
    });
  }

  setupDropzone('resumeDrop', el.resumeFile, 'resumeChip', el.resumeText);
  setupDropzone('jdDrop', el.jdFile, 'jdChip', el.jdText);

  /* ----------------------------------------------------------------- slider */

  function syncWeight() {
    var keyword = parseInt(el.weight.value, 10);
    el.weightValue.textContent = keyword + ' / ' + (100 - keyword);
    el.weight.style.backgroundSize = keyword + '% 100%';
  }
  el.weight.addEventListener('input', syncWeight);
  syncWeight();

  /* ---------------------------------------------------------------- samples */

  function loadSample() {
    fetch('/api/samples')
      .then(function (response) { return response.json(); })
      .then(function (data) {
        el.resumeFile.value = '';
        el.jdFile.value = '';
        $('resumeChip').innerHTML = '';
        $('jdChip').innerHTML = '';
        el.resumeText.value = data.resume || '';
        el.jdText.value = data.jd || '';
        el.resumeText.dispatchEvent(new Event('input'));
        el.jdText.dispatchEvent(new Event('input'));
        showTab('resume', 'paste');
        showTab('jd', 'paste');
        toast('Sample resume and job description loaded.', 'ok');
      })
      .catch(function () { toast('Could not load the samples.', 'error'); });
  }

  $('loadSample').addEventListener('click', loadSample);
  var emptySample = $('emptySample');
  if (emptySample) {
    emptySample.addEventListener('click', function () {
      loadSample();
      setTimeout(function () { el.form.requestSubmit ? el.form.requestSubmit() : el.form.submit(); }, 350);
    });
  }

  /* ---------------------------------------------------------------- request */

  var LOADING_STEPS = [
    'Reading your documents…',
    'Extracting skills and keywords…',
    'Scoring against the job description…',
    'Writing your recommendations…'
  ];

  el.form.addEventListener('submit', function (event) {
    event.preventDefault();

    var hasResume = el.resumeFile.files.length || (el.resumeText.value || '').trim();
    if (!hasResume) {
      toast('Add a resume first — upload a file or paste the text.', 'error');
      showTab('resume', el.resumeFile.files.length ? 'upload' : 'paste');
      (el.resumeText || el.resumeFile).focus();
      return;
    }

    var payload = new FormData();
    if (el.resumeFile.files.length) { payload.append('resume_file', el.resumeFile.files[0]); }
    else { payload.append('resume_text', el.resumeText.value); }
    if (el.jdFile.files.length) { payload.append('jd_file', el.jdFile.files[0]); }
    else { payload.append('jd_text', el.jdText.value); }
    payload.append('keyword_weight', el.weight.value);
    payload.append('job_title', el.jobTitle.value);

    setBusy(true);
    var step = 0;
    var ticker = setInterval(function () {
      step = Math.min(step + 1, LOADING_STEPS.length - 1);
      el.loadingLabel.textContent = LOADING_STEPS[step];
    }, 420);

    fetch('/api/analyze', { method: 'POST', body: payload })
      .then(function (response) {
        return response.json().then(function (data) {
          if (!response.ok) { throw new Error(data.error || 'Analysis failed.'); }
          return data;
        });
      })
      .then(function (data) {
        clearInterval(ticker);
        setBusy(false);
        state.result = data;
        render(data);
        remember(data);
        toast('Analysis complete — ' + data.score + '% ' +
          (data.mode === 'match' ? 'match' : 'ATS readiness') + '.', 'ok');
      })
      .catch(function (error) {
        clearInterval(ticker);
        setBusy(false);
        toast(error.message || 'Something went wrong.', 'error');
      });
  });

  function setBusy(busy) {
    el.analyzeBtn.disabled = busy;
    el.analyzeBtn.classList.toggle('is-loading', busy);
    el.loading.hidden = !busy;
    if (busy) {
      el.empty.hidden = true;
      el.results.hidden = true;
      el.loadingLabel.textContent = LOADING_STEPS[0];
    }
  }

  /* ----------------------------------------------------------------- render */

  function render(data) {
    var isMatch = data.mode === 'match';
    var html = [];

    html.push(scoreHero(data, isMatch));
    if (isMatch) {
      html.push(breakdownCard(data));
      html.push(skillsCard(data));
      if (data.skills.by_category && data.skills.by_category.length) {
        html.push(coverageCard(data));
      }
    }
    html.push(atsCard(data));
    html.push(recommendationsCard(data));
    if (isMatch && data.keywords.jd_ranked && data.keywords.jd_ranked.length) {
      html.push(keywordsCard(data));
    }
    html.push(documentsCard(data));
    html.push(actionsCard());

    el.results.innerHTML = html.join('');
    el.results.hidden = false;
    el.empty.hidden = true;

    animateGauge(data.score);

    bindActions();
    if (window.innerWidth < 1080) {
      el.results.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  function animateGauge(score) {
    var value = document.querySelector('.gauge__value');
    if (!value) { return; }

    // Write the real number first: if frames never arrive (background tab, reduced
    // motion, throttled renderer) the reader still sees the score, not a zero.
    value.innerHTML = Math.round(score) + '<sup>%</sup>';
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) { return; }

    var start = performance.now();
    var duration = 1100;
    var tick = function (now) {
      // Clamp both ends: a clock that jumps backwards must not render a negative score.
      var progress = Math.max(0, Math.min(1, (now - start) / duration));
      var eased = 1 - Math.pow(1 - progress, 3);
      value.innerHTML = Math.round(score * eased) + '<sup>%</sup>';
      if (progress < 1) { requestAnimationFrame(tick); }
    };
    requestAnimationFrame(tick);
  }

  function scoreHero(data, isMatch) {
    var grade = data.grade || {};
    var stats = (data.ats && data.ats.stats) || {};
    var metrics = [];

    if (isMatch) {
      metrics.push(metric(data.details.raw.skills_matched + '/' + data.details.raw.skills_required, 'Skills matched'));
      metrics.push(metric(Math.round(data.details.ats_score) + '%', 'ATS readiness'));
      metrics.push(metric(data.skills.missing.length, 'Gaps to close'));
      metrics.push(metric(data.meta.resume_words, 'Resume words'));
    } else {
      metrics.push(metric(stats.word_count || 0, 'Words'));
      metrics.push(metric(stats.skill_count || 0, 'Skills found'));
      metrics.push(metric(stats.bullet_count || 0, 'Bullet points'));
      metrics.push(metric(stats.metric_count || 0, 'Quantified wins'));
    }

    return '<div class="card">' +
      '<div class="score-hero">' +
        '<div class="gauge">' +
          '<svg viewBox="0 0 160 160" aria-hidden="true">' +
            '<circle class="gauge__track" cx="80" cy="80" r="68"/>' +
            '<circle class="gauge__fill" cx="80" cy="80" r="68" style="stroke-dasharray:' +
              GAUGE_CIRCUMFERENCE + ';stroke-dashoffset:' +
              (GAUGE_CIRCUMFERENCE * (1 - Math.max(0, Math.min(100, data.score)) / 100)).toFixed(2) + '"/>' +
          '</svg>' +
          '<div class="gauge__center">' +
            '<div class="gauge__value">0<sup>%</sup></div>' +
            '<div class="gauge__label">' + (isMatch ? 'Match' : 'ATS score') + '</div>' +
          '</div>' +
        '</div>' +
        '<div class="score-hero__body">' +
          '<span class="grade grade--' + esc(grade.band) + '">' + esc(grade.label) + '</span>' +
          '<h2>' + (isMatch
            ? (data.job_title ? esc(data.job_title) : 'Resume vs. job description')
            : 'Resume readiness audit') + '</h2>' +
          '<p>' + esc(grade.summary) + '</p>' +
        '</div>' +
      '</div>' +
      '<div class="metric-row">' + metrics.join('') + '</div>' +
    '</div>';
  }

  function metric(value, label) {
    return '<div class="metric"><div class="metric__value">' + esc(value) +
      '</div><div class="metric__label">' + esc(label) + '</div></div>';
  }

  function breakdownCard(data) {
    var bars = data.breakdown.map(function (item) {
      var tone = toneFor(item.score);
      return '<div>' +
        '<div class="bar__head">' +
          '<span class="bar__label">' + esc(item.label) + '</span>' +
          '<span class="bar__weight">' + esc(item.weight) + '% of score</span>' +
          '<span class="bar__value">' + item.score.toFixed(1) + '%</span>' +
        '</div>' +
        '<div class="bar__track"><div class="bar__fill' + (tone ? ' bar__fill--' + tone : '') +
          '" style="width:' + Math.max(1, item.score) + '%"></div></div>' +
        '<p class="bar__hint">' + esc(item.hint) + '</p>' +
      '</div>';
    }).join('');

    return '<div class="card"><div class="card__head"><h3>Where the score comes from</h3></div>' +
      '<div class="bars">' + bars + '</div></div>';
  }

  function skillChip(skill, kind) {
    var dots = '';
    if (skill.importance) {
      dots = '<span class="chip__dots">' +
        [1, 2, 3].map(function (level) {
          return '<i class="' + (level <= skill.importance ? 'on' : '') + '"></i>';
        }).join('') + '</span>';
    }
    var count = skill.resume_mentions ? '<span class="chip__count">×' + skill.resume_mentions + '</span>' : '';
    var tip = skill.hint ? ' title="' + esc(skill.hint) + '"' : '';
    return '<span class="chip chip--' + kind + '"' + tip + '>' + dots +
      esc(skill.label || titleCase(skill.name)) + count + '</span>';
  }

  function skillsCard(data) {
    var matched = data.skills.matched;
    var missing = data.skills.missing;
    var extra = data.skills.extra;

    var body = '<div class="legend">' +
      '<span><i style="background:var(--success)"></i> In your resume</span>' +
      '<span><i style="background:var(--danger)"></i> Missing</span>' +
      '<span><i class="chip__dots" style="background:none"><i class="on"></i><i class="on"></i><i class="on"></i></i> Importance in the posting</span>' +
    '</div>';

    body += '<div class="subhead">Matched <b>' + matched.length + '</b></div>' +
      '<div class="chips">' + (matched.length
        ? matched.map(function (s) { return skillChip(s, 'match'); }).join('')
        : '<span class="faint">None of the posting’s skills were found in your resume.</span>') + '</div>';

    body += '<div class="subhead">Missing <b>' + missing.length + '</b></div>' +
      '<div class="chips">' + (missing.length
        ? missing.map(function (s) { return skillChip(s, 'miss'); }).join('')
        : '<span class="chip chip--match">' + ICONS.ok + ' Nothing missing — full coverage</span>') + '</div>';

    if (extra && extra.length) {
      body += '<div class="subhead">Also on your resume <b>' + extra.length + '</b></div>' +
        '<div class="chips">' + extra.slice(0, 16).map(function (s) {
          return skillChip(s, 'extra');
        }).join('') + '</div>';
    }

    return '<div class="card"><div class="card__head"><h3>Skill gap analysis</h3></div>' + body + '</div>';
  }

  function coverageCard(data) {
    var rows = data.skills.by_category.map(function (row) {
      return '<div class="coverage__row">' +
        '<div>' +
          '<div class="coverage__name">' + esc(row.category) +
            ' <small>' + row.matched + '/' + row.total +
            (row.missing.length ? ' · missing ' + esc(row.missing.slice(0, 3).join(', ')) : '') +
            '</small></div>' +
          '<div class="coverage__bar"><div class="coverage__fill" style="width:' + Math.max(1, row.coverage) + '%"></div></div>' +
        '</div>' +
        '<div class="bar__value" style="text-align:right">' + row.coverage.toFixed(0) + '%</div>' +
      '</div>';
    }).join('');

    return '<div class="card"><div class="card__head"><h3>Coverage by category</h3></div>' +
      '<div class="coverage">' + rows + '</div></div>';
  }

  function atsCard(data) {
    var audit = data.ats;
    var checks = audit.checks.map(function (check) {
      return '<div class="check check--' + check.status + '">' +
        '<span class="check__icon">' + (check.status === 'pass' ? ICONS.ok : check.status === 'warn' ? ICONS.warn : ICONS.fail) + '</span>' +
        '<div class="check__body">' +
          '<div class="check__title">' + esc(check.label) +
            '<span class="check__score">' + check.points + '/' + check.max + '</span></div>' +
          '<div class="check__detail">' + esc(check.detail) + '</div>' +
          (check.status !== 'pass' && check.tip ? '<div class="check__tip">' + esc(check.tip) + '</div>' : '') +
        '</div>' +
      '</div>';
    }).join('');

    var warnings = audit.warnings.length
      ? '<div class="subhead">Parser risks</div><div class="recs">' + audit.warnings.map(function (warning) {
          return '<div class="rec rec--medium"><p>' + esc(warning) + '</p></div>';
        }).join('') + '</div>'
      : '';

    var years = audit.stats.experience_years;
    var meta = years ? '<span class="tag">~' + years + ' yrs experience detected</span>' : '';

    return '<div class="card"><div class="card__head"><h3>ATS readiness</h3>' +
      '<div class="spacer"></div>' + meta +
      '<span class="bar__value">' + audit.score + '%</span></div>' +
      '<div class="checklist">' + checks + '</div>' + warnings + '</div>';
  }

  function recommendationsCard(data) {
    var recs = data.recommendations.map(function (rec, index) {
      var items = rec.items && rec.items.length
        ? '<ul class="rec__items">' + rec.items.map(function (item) {
            return '<li><b>' + esc(item.name) + '</b><span>' + esc(item.hint) + '</span></li>';
          }).join('') + '</ul>'
        : '';
      return '<div class="rec rec--' + esc(rec.severity) + '" style="animation-delay:' + (index * 0.05) + 's">' +
        '<div class="rec__head"><h4>' + esc(rec.title) + '</h4>' +
          '<span class="sev sev--' + esc(rec.severity) + '">' + esc(rec.severity) + '</span></div>' +
        '<p>' + esc(rec.detail) + '</p>' + items +
      '</div>';
    }).join('');

    return '<div class="card"><div class="card__head"><h3>What to fix next</h3>' +
      '<div class="spacer"></div><span class="tag">' + data.recommendations.length +
      (data.recommendations.length === 1 ? ' action' : ' actions') + '</span></div>' +
      '<div class="recs">' + recs + '</div></div>';
  }

  function keywordsCard(data) {
    var present = {};
    data.keywords.common.forEach(function (term) { present[term] = true; });
    var cloud = data.keywords.jd_ranked.slice(0, 34).map(function (item) {
      return '<span class="' + (present[item.term] ? 'hit' : '') + '" title="' +
        item.count + ' mention' + (item.count === 1 ? '' : 's') + ' in the posting">' +
        esc(item.term) + '</span>';
    }).join('');

    return '<div class="card"><div class="card__head"><h3>Job description keywords</h3>' +
      '<div class="spacer"></div><span class="tag">' + data.keywords.common.length + ' of ' +
      data.keywords.jd_ranked.length + ' in your resume</span></div>' +
      '<div class="cloud">' + cloud + '</div></div>';
  }

  function documentsCard(data) {
    var sources = data.sources || {};
    var docs = data.documents || {};
    var blocks = '';

    if (docs.resume) {
      blocks += '<details class="doc"><summary>Resume text' +
        (sources.resume ? ' <span class="tag">' + esc(sources.resume.label) + '</span>' : '') +
        '</summary><pre>' + esc(docs.resume) + '</pre></details>';
    }
    if (docs.jd) {
      blocks += '<details class="doc"><summary>Job description text' +
        (sources.jd ? ' <span class="tag">' + esc(sources.jd.label) + '</span>' : '') +
        '</summary><pre>' + esc(docs.jd) + '</pre></details>';
    }
    if (!blocks) { return ''; }

    return '<div class="card"><div class="card__head"><h3>What we parsed</h3></div>' + blocks + '</div>';
  }

  function actionsCard() {
    return '<div class="card"><div class="card__head"><h3>Export</h3></div>' +
      '<div class="btn-row">' +
        '<button class="btn" type="button" data-action="json">' + ICONS.download + ' Download JSON</button>' +
        '<button class="btn" type="button" data-action="summary">' + ICONS.copy + ' Copy summary</button>' +
        '<button class="btn" type="button" data-action="print">' + ICONS.print + ' Print report</button>' +
      '</div></div>';
  }

  /* ---------------------------------------------------------------- actions */

  function bindActions() {
    el.results.querySelectorAll('[data-action]').forEach(function (button) {
      button.addEventListener('click', function () {
        var action = button.dataset.action;
        if (action === 'json') { downloadJson(); }
        if (action === 'print') { window.print(); }
        if (action === 'summary') { copySummary(); }
      });
    });
  }

  function downloadJson() {
    var blob = new Blob([JSON.stringify(state.result, null, 2)], { type: 'application/json' });
    var url = URL.createObjectURL(blob);
    var link = document.createElement('a');
    link.href = url;
    link.download = 'resume-ats-report.json';
    document.body.appendChild(link);
    link.click();
    link.remove();
    URL.revokeObjectURL(url);
    toast('Report downloaded.', 'ok');
  }

  function copySummary() {
    var data = state.result;
    var lines = [];
    lines.push('Resume ATS Analyzer — ' + (data.mode === 'match' ? 'match report' : 'resume audit'));
    lines.push('Score: ' + data.score + '% (' + data.grade.label + ')');
    if (data.mode === 'match') {
      data.breakdown.forEach(function (item) {
        lines.push('  ' + item.label + ': ' + item.score + '%');
      });
      lines.push('Matched skills: ' + data.skills.matched.map(function (s) { return s.label; }).join(', '));
      lines.push('Missing skills: ' + (data.skills.missing.map(function (s) { return s.label; }).join(', ') || 'none'));
    }
    lines.push('ATS readiness: ' + data.ats.score + '%');
    lines.push('');
    lines.push('Recommendations:');
    data.recommendations.forEach(function (rec, index) {
      lines.push((index + 1) + '. [' + rec.severity + '] ' + rec.title + ' — ' + rec.detail);
    });

    var text = lines.join('\n');
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text)
        .then(function () { toast('Summary copied to clipboard.', 'ok'); })
        .catch(function () { toast('Could not access the clipboard.', 'error'); });
    } else {
      toast('Clipboard is unavailable in this browser.', 'error');
    }
  }

  /* ---------------------------------------------------------------- history */

  function remember(data) {
    var entries = readHistory();
    entries.unshift({
      score: data.score,
      mode: data.mode,
      title: data.job_title || (data.mode === 'match' ? 'Job description match' : 'Resume audit'),
      at: Date.now(),
      payload: data
    });
    try {
      localStorage.setItem(HISTORY_KEY, JSON.stringify(entries.slice(0, MAX_HISTORY)));
    } catch (error) {
      // Quota exceeded (large documents) — drop the stored payloads and retry once.
      try {
        localStorage.setItem(HISTORY_KEY, JSON.stringify(entries.slice(0, 2).map(function (entry) {
          return { score: entry.score, mode: entry.mode, title: entry.title, at: entry.at };
        })));
      } catch (ignored) { /* history is a nicety, never a blocker */ }
    }
    renderHistory();
  }

  function readHistory() {
    try {
      return JSON.parse(localStorage.getItem(HISTORY_KEY)) || [];
    } catch (error) {
      return [];
    }
  }

  function timeAgo(timestamp) {
    var seconds = Math.floor((Date.now() - timestamp) / 1000);
    if (seconds < 60) { return 'just now'; }
    if (seconds < 3600) { return Math.floor(seconds / 60) + ' min ago'; }
    if (seconds < 86400) { return Math.floor(seconds / 3600) + ' h ago'; }
    return Math.floor(seconds / 86400) + ' d ago';
  }

  function renderHistory() {
    var entries = readHistory();
    el.historyCard.hidden = entries.length === 0;
    el.historyList.innerHTML = entries.map(function (entry, index) {
      return '<button class="history__item" type="button" data-index="' + index + '"' +
        (entry.payload ? '' : ' disabled') + '>' +
        '<span class="history__score" style="color:var(--' +
          (entry.score >= 75 ? 'success' : entry.score >= 50 ? 'accent' : entry.score >= 30 ? 'warn' : 'danger') +
          ')">' + Math.round(entry.score) + '%</span>' +
        '<span class="history__meta">' +
          '<span class="history__title">' + esc(entry.title) + '</span>' +
          '<span class="history__time">' + timeAgo(entry.at) + '</span>' +
        '</span></button>';
    }).join('');

    el.historyList.querySelectorAll('.history__item').forEach(function (button) {
      button.addEventListener('click', function () {
        var entry = readHistory()[parseInt(button.dataset.index, 10)];
        if (entry && entry.payload) {
          state.result = entry.payload;
          render(entry.payload);
        }
      });
    });
  }

  $('clearHistory').addEventListener('click', function () {
    localStorage.removeItem(HISTORY_KEY);
    renderHistory();
    toast('History cleared.', 'ok');
  });

  renderHistory();

  /* ------------------------------------------------------------------- demo */

  // /?demo=1 loads the bundled sample and runs it — handy for sharing a live link.
  if (/[?&]demo=1/.test(window.location.search)) {
    fetch('/api/samples')
      .then(function (response) { return response.json(); })
      .then(function (data) {
        el.resumeText.value = data.resume || '';
        el.jdText.value = data.jd || '';
        el.resumeText.dispatchEvent(new Event('input'));
        el.jdText.dispatchEvent(new Event('input'));
        showTab('resume', 'paste');
        el.form.requestSubmit ? el.form.requestSubmit() : el.form.submit();
      });
  }

  /* --------------------------------------------------------------- shortcut */

  document.addEventListener('keydown', function (event) {
    if ((event.metaKey || event.ctrlKey) && event.key === 'Enter') {
      event.preventDefault();
      el.form.requestSubmit ? el.form.requestSubmit() : el.form.submit();
    }
  });
})();
