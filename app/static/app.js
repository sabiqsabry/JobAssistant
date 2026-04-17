const dropzone = document.getElementById('dropzone');
const fileInput = document.getElementById('cvFile');
const pickFileBtn = document.getElementById('pickFileBtn');
const cvMeta = document.getElementById('cvMeta');
const statusEl = document.getElementById('status');
const runBtn = document.getElementById('runBtn');
const applyBtn = document.getElementById('applyBtn');
const resultsEl = document.getElementById('results');
const sessionDownloadsEl = document.getElementById('sessionDownloads');
const applyLogsEl = document.getElementById('applyLogs');

let currentCvId = null;
let currentSessionId = null;

function setStatus(text) {
  statusEl.textContent = text;
}

function parseRoles() {
  const raw = document.getElementById('roles').value || '';
  return raw
    .split(',')
    .map((v) => v.trim())
    .filter(Boolean);
}

function fileLink(sessionId, filename, label) {
  if (!filename) return '';
  const href = `/files/${sessionId}/${encodeURIComponent(filename)}`;
  return `<a href="${href}" target="_blank" rel="noopener noreferrer">${label}</a>`;
}

function jobCard(job, tailoredCv, coverLetter, sessionId) {
  const cvMd = fileLink(sessionId, tailoredCv?.markdown_filename, 'Tailored CV (MD)');
  const cvPdf = fileLink(sessionId, tailoredCv?.pdf_filename, 'Tailored CV (PDF)');
  const clMd = fileLink(sessionId, coverLetter?.markdown_filename, 'Cover Letter (MD)');
  const clPdf = fileLink(sessionId, coverLetter?.pdf_filename, 'Cover Letter (PDF)');

  return `
    <article class="card">
      <h3>${job.title}</h3>
      <div class="company">${job.company} • ${job.location}</div>
      <div class="meta-line">Source: ${job.source} | Score: ${job.score}</div>
      <div class="meta-line">${job.fit_summary || ''}</div>
      <div class="meta-line">Gaps: ${(job.keyword_gaps || []).join(', ') || 'None'}</div>
      <div class="links">
        <a href="${job.apply_url}" target="_blank" rel="noopener noreferrer">Open Apply Link</a>
        ${cvMd}
        ${cvPdf}
        ${clMd}
        ${clPdf}
      </div>
    </article>
  `;
}

function renderDownloads(sessionId, csvFilename) {
  const csvLink = csvFilename
    ? `<a href="/files/${sessionId}/${encodeURIComponent(csvFilename)}" target="_blank" rel="noopener noreferrer">Download Jobs CSV</a>`
    : '';
  sessionDownloadsEl.innerHTML = `
    <div class="links">
      <span>Session: <code>${sessionId}</code></span>
      ${csvLink}
      <a href="/api/session/${sessionId}" target="_blank" rel="noopener noreferrer">Open Manifest JSON</a>
    </div>
  `;
}

async function uploadCv(file) {
  setStatus('Uploading CV...');
  const form = new FormData();
  form.append('file', file);

  const res = await fetch('/api/upload-cv', {
    method: 'POST',
    body: form,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || 'Upload failed');
  }

  const data = await res.json();
  currentCvId = data.cv_id;
  cvMeta.classList.remove('hidden');
  cvMeta.textContent = `Uploaded: ${data.filename}\nCV ID: ${data.cv_id}\nPreview:\n${data.extracted_text_preview}`;
  setStatus('CV uploaded. Ready to run.');
}

pickFileBtn.addEventListener('click', () => fileInput.click());

fileInput.addEventListener('change', async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  try {
    await uploadCv(file);
  } catch (err) {
    setStatus(`Error: ${err.message}`);
  }
});

['dragenter', 'dragover'].forEach((eventName) => {
  dropzone.addEventListener(eventName, (e) => {
    e.preventDefault();
    dropzone.classList.add('dragover');
  });
});

['dragleave', 'drop'].forEach((eventName) => {
  dropzone.addEventListener(eventName, (e) => {
    e.preventDefault();
    dropzone.classList.remove('dragover');
  });
});

dropzone.addEventListener('drop', async (e) => {
  const file = e.dataTransfer?.files?.[0];
  if (!file) return;
  try {
    await uploadCv(file);
  } catch (err) {
    setStatus(`Error: ${err.message}`);
  }
});

runBtn.addEventListener('click', async () => {
  if (!currentCvId) {
    setStatus('Please upload CV first.');
    return;
  }

  setStatus('Finding jobs and generating CV + cover letter pack... this can take 1-3 minutes.');
  resultsEl.innerHTML = '';
  sessionDownloadsEl.innerHTML = '';
  applyLogsEl.classList.add('hidden');

  const payload = {
    cv_id: currentCvId,
    target_roles: parseRoles(),
    location: document.getElementById('location').value || 'Remote',
    jobs_count: Number(document.getElementById('jobsCount').value || 12),
    openai_api_key: (document.getElementById('apiKey').value || '').trim() || null,
    openai_model: (document.getElementById('model').value || '').trim() || null,
    include_cover_letters: document.getElementById('includeCoverLetters').checked,
    export_pdf: document.getElementById('exportPdf').checked,
  };

  try {
    const res = await fetch('/api/run-session', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Run failed');
    }

    const data = await res.json();
    currentSessionId = data.session_id;

    const cvByJobId = {};
    data.tailored_cvs.forEach((item) => {
      cvByJobId[item.job_id] = item;
    });

    const clByJobId = {};
    data.cover_letters.forEach((item) => {
      clByJobId[item.job_id] = item;
    });

    data.jobs.forEach((job) => {
      resultsEl.insertAdjacentHTML(
        'beforeend',
        jobCard(job, cvByJobId[job.id], clByJobId[job.id], data.session_id)
      );
    });

    renderDownloads(data.session_id, data.csv_filename);
    setStatus(`Done. Session ${data.session_id} created with ${data.jobs.length} jobs.`);
  } catch (err) {
    setStatus(`Error: ${err.message}`);
  }
});

applyBtn.addEventListener('click', async () => {
  if (!currentSessionId) {
    setStatus('Run a session first, then start guided apply.');
    return;
  }

  setStatus('Starting guided apply browser run...');
  applyLogsEl.classList.add('hidden');

  const payload = {
    session_id: currentSessionId,
    max_jobs: Number(document.getElementById('applyMaxJobs').value || 5),
    mode: document.getElementById('applyMode').value,
    cv_file_type: document.getElementById('cvFileType').value,
    profile: {
      full_name: document.getElementById('fullName').value || '',
      email: document.getElementById('email').value || '',
      phone: document.getElementById('phone').value || '',
      linkedin: document.getElementById('linkedin').value || '',
      portfolio: document.getElementById('portfolio').value || '',
    },
  };

  try {
    const res = await fetch('/api/run-guided-apply', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });

    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || 'Guided apply failed');
    }

    const data = await res.json();
    applyLogsEl.textContent = (data.logs || []).join('\n');
    applyLogsEl.classList.remove('hidden');
    setStatus(`Guided apply completed. Processed ${data.processed_jobs} jobs in ${data.mode} mode.`);
  } catch (err) {
    setStatus(`Error: ${err.message}`);
  }
});
