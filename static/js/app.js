/* =====================================================================
   SoulSync Downloader — app.js
   ===================================================================== */

/* ── Theme ──────────────────────────────────────────────────────────── */
(function () {
  const saved = localStorage.getItem('ss-theme') || 'dark';
  document.documentElement.setAttribute('data-theme', saved);
})();

function toggleTheme() {
  const cur = document.documentElement.getAttribute('data-theme') || 'dark';
  const next = cur === 'dark' ? 'light' : 'dark';
  document.documentElement.setAttribute('data-theme', next);
  localStorage.setItem('ss-theme', next);
  const btn = document.getElementById('themeToggle');
  if (btn) btn.textContent = next === 'dark' ? '☀️' : '🌙';
}

/* ── Toast Notifications ────────────────────────────────────────────── */
function showToast(message, type = 'info') {
  const icons = { success: '✅', error: '❌', info: 'ℹ️', warning: '⚠️' };
  const container = document.getElementById('toastContainer');
  if (!container) return;
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `
    <span class="toast-icon">${icons[type] || icons.info}</span>
    <span class="toast-msg">${escHtml(message)}</span>
    <button class="toast-close" onclick="removeToast(this.parentElement)">✕</button>
  `;
  container.appendChild(toast);
  setTimeout(() => removeToast(toast), 3500);
}

function removeToast(el) {
  if (!el || el.classList.contains('removing')) return;
  el.classList.add('removing');
  setTimeout(() => el.remove(), 280);
}

/* ── Helpers ────────────────────────────────────────────────────────── */
function escHtml(s) {
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function formatSize(bytes) {
  if (!bytes || bytes === 0) return '—';
  const units = ['B', 'KB', 'MB', 'GB'];
  let i = 0, n = Number(bytes);
  while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
  return `${n.toFixed(i > 0 ? 1 : 0)} ${units[i]}`;
}

function formatBitrate(b) {
  if (!b) return '—';
  return `${b} kbps`;
}

function formatSpeed(bytesPerSec) {
  if (!bytesPerSec) return '—';
  return `${(bytesPerSec / 1024).toFixed(0)} KB/s`;
}

function formatDate(iso) {
  if (!iso) return '—';
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function basename(path) {
  if (!path) return '';
  return path.replace(/\\/g, '/').split('/').pop();
}

function dirname(path) {
  if (!path) return '';
  const parts = path.replace(/\\/g, '/').split('/');
  parts.pop();
  return parts.join('/') || '/';
}

function setLoading(show) {
  const el = document.getElementById('loadingOverlay');
  if (el) el.classList.toggle('show', show);
}

/* ─────────────────────────────────────────────────────────────────────
   SEARCH PAGE
   ───────────────────────────────────────────────────────────────────── */
let searchResults = [];
let sortKey = '';
let sortDir = 1; // 1 = asc, -1 = desc

function initSearchPage() {
  const qInput = document.getElementById('searchQuery');
  if (!qInput) return;

  qInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') handleSearch();
  });

  document.getElementById('searchBtn')?.addEventListener('click', handleSearch);
  document.getElementById('toggleFilters')?.addEventListener('click', toggleFilters);
}

function toggleFilters() {
  const panel = document.getElementById('filtersPanel');
  if (!panel) return;
  panel.classList.toggle('open');
  const btn = document.getElementById('toggleFilters');
  if (btn) btn.textContent = panel.classList.contains('open') ? '▲ Filters' : '▼ Filters';
}

async function handleSearch() {
  const q = document.getElementById('searchQuery')?.value?.trim();
  if (!q) { showToast('Please enter a search query', 'warning'); return; }

  const params = new URLSearchParams({ q });
  const fileType   = document.getElementById('filterFileType')?.value;
  const minBitrate = document.getElementById('filterMinBitrate')?.value;
  const maxSize    = document.getElementById('filterMaxSize')?.value;
  const minSpeed   = document.getElementById('filterMinSpeed')?.value;
  const limit      = document.getElementById('filterResultsLimit')?.value;
  if (fileType)   params.set('file_type', fileType);
  if (minBitrate) params.set('min_bitrate', minBitrate);
  if (maxSize)    params.set('max_size', maxSize);
  if (minSpeed)   params.set('min_speed', minSpeed);
  if (limit)      params.set('results_limit', limit);

  const tbody = document.getElementById('resultsBody');
  const counter = document.getElementById('resultCount');
  const btn = document.getElementById('searchBtn');
  if (tbody) tbody.innerHTML = `<tr class="loading-row"><td colspan="6"><span class="spinner" style="width:28px;height:28px;border-width:2px;display:inline-block;"></span> Searching…</td></tr>`;
  if (counter) counter.innerHTML = '';
  if (btn) { btn.disabled = true; btn.innerHTML = '<span class="btn-spinner"></span> Searching'; }

  try {
    const resp = await fetch(`/api/search?${params}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Search failed');
    searchResults = data.results || [];
    sortKey = '';
    renderSearchResults();
    if (counter) counter.innerHTML = `Found <span>${searchResults.length}</span> result${searchResults.length !== 1 ? 's' : ''}`;
    showToast(`Found ${searchResults.length} results`, 'success');
  } catch (err) {
    showToast(err.message, 'error');
    if (tbody) tbody.innerHTML = `<tr><td colspan="6" class="text-center text-muted" style="padding:40px;">${escHtml(err.message)}</td></tr>`;
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = '🔍 Search'; }
  }
}

function renderSearchResults() {
  const tbody = document.getElementById('resultsBody');
  if (!tbody) return;

  let rows = [...searchResults];
  if (sortKey) {
    rows.sort((a, b) => {
      const av = a[sortKey] ?? '';
      const bv = b[sortKey] ?? '';
      if (typeof av === 'number') return (av - bv) * sortDir;
      return String(av).localeCompare(String(bv)) * sortDir;
    });
  }

  if (rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6"><div class="empty-state"><div class="empty-icon">🎵</div><h3>No results found</h3><p>Try a different search query or adjust your filters.</p></div></td></tr>`;
    return;
  }

  tbody.innerHTML = rows.map((r, i) => {
    const file = basename(r.filename);
    const dir  = dirname(r.filename);
    return `<tr>
      <td><span class="username-badge">👤 ${escHtml(r.username)}</span></td>
      <td class="filename-cell">
        <strong>${escHtml(file)}</strong>
        <span class="file-path">${escHtml(dir)}</span>
      </td>
      <td>${formatSize(r.size)}</td>
      <td>${formatBitrate(r.bitrate)}</td>
      <td>${formatSpeed(r.speed)}</td>
      <td>
        <button class="btn btn-primary btn-sm" onclick="queueDownload(${i})">⬇ Download</button>
      </td>
    </tr>`;
  }).join('');
}

function sortResults(key) {
  if (sortKey === key) {
    sortDir *= -1;
  } else {
    sortKey = key;
    sortDir = 1;
  }
  document.querySelectorAll('thead th[data-sort]').forEach(th => {
    th.classList.remove('sort-asc', 'sort-desc');
    if (th.dataset.sort === key) th.classList.add(sortDir === 1 ? 'sort-asc' : 'sort-desc');
  });
  renderSearchResults();
}

async function queueDownload(index) {
  const item = searchResults[index];
  if (!item) return;
  try {
    const resp = await fetch('/api/download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username: item.username, filename: item.filename, size: item.size, search_id: item.search_id }),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Download failed');
    showToast(`Download queued: ${basename(item.filename)}`, 'success');
  } catch (err) {
    showToast(err.message, 'error');
  }
}

/* ─────────────────────────────────────────────────────────────────────
   DOWNLOADS PAGE
   ───────────────────────────────────────────────────────────────────── */
let dlPage = 1;
let dlTotal = 0;
let dlLimit = 25;
let dlRefreshTimer = null;

function initDownloadsPage() {
  const tbody = document.getElementById('downloadsBody');
  if (!tbody) return;
  loadStats();
  loadDownloads();
  dlRefreshTimer = setInterval(() => {
    loadStats();
    loadDownloads(false);
  }, 5000);

  document.getElementById('statusFilter')?.addEventListener('change', () => { dlPage = 1; loadDownloads(); });
  document.getElementById('searchFilter')?.addEventListener('input', debounce(() => { dlPage = 1; loadDownloads(); }, 400));
  document.getElementById('syncBtn')?.addEventListener('click', syncDownloads);

  window.addEventListener('beforeunload', () => {
    if (dlRefreshTimer) clearInterval(dlRefreshTimer);
  });
}

function debounce(fn, ms) {
  let t;
  return (...args) => { clearTimeout(t); t = setTimeout(() => fn(...args), ms); };
}

async function loadStats() {
  try {
    const resp = await fetch('/api/downloads/stats');
    if (!resp.ok) return;
    const s = await resp.json();
    const set = (id, val) => { const el = document.getElementById(id); if (el) el.textContent = val; };
    set('statTotal', s.total ?? 0);
    set('statInProgress', s.in_progress ?? 0);
    set('statCompleted', s.completed ?? 0);
    set('statFailed', s.failed ?? 0);
  } catch {}
}

async function loadDownloads(showSpinner = true) {
  const tbody = document.getElementById('downloadsBody');
  if (!tbody) return;
  const status = document.getElementById('statusFilter')?.value || '';
  const search = document.getElementById('searchFilter')?.value || '';
  const params = new URLSearchParams({ page: dlPage, limit: dlLimit });
  if (status) params.set('status', status);
  if (search)  params.set('search', search);

  if (showSpinner) tbody.innerHTML = `<tr class="loading-row"><td colspan="7" style="text-align:center;padding:40px;"><span class="spinner" style="width:28px;height:28px;border-width:2px;display:inline-block;"></span></td></tr>`;

  try {
    const resp = await fetch(`/api/downloads?${params}`);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Failed to load downloads');
    dlTotal = data.total || 0;
    renderDownloads(data.items || []);
    renderPagination();
  } catch (err) {
    if (showSpinner) showToast(err.message, 'error');
  }
}

function renderDownloads(items) {
  const tbody = document.getElementById('downloadsBody');
  if (!tbody) return;
  if (items.length === 0) {
    tbody.innerHTML = `<tr><td colspan="7"><div class="empty-state"><div class="empty-icon">📥</div><h3>No downloads yet</h3><p>Search for music and queue downloads.</p></div></td></tr>`;
    return;
  }
  tbody.innerHTML = items.map(d => {
    const file = basename(d.filename);
    const prog = d.progress || 0;
    const statusClass = (d.status || 'unknown');
    return `<tr>
      <td class="filename-cell">
        <strong>${escHtml(file)}</strong>
        <span class="file-path">${escHtml(dirname(d.filename))}</span>
      </td>
      <td><span class="username-badge">👤 ${escHtml(d.username || '')}</span></td>
      <td>${formatSize(d.size)}</td>
      <td><span class="badge badge-${escHtml(statusClass)}">${escHtml((d.status || 'unknown').replace(/_/g, ' '))}</span></td>
      <td>
        <div class="progress-wrap">
          <div class="progress-bar"><div class="progress-fill" style="width:${prog}%"></div></div>
          <span class="progress-pct">${prog}%</span>
        </div>
      </td>
      <td class="text-small text-muted">${formatDate(d.started_at)}</td>
      <td>
        ${['queued','in_progress'].includes(d.status)
          ? `<button class="btn btn-danger btn-sm" onclick="cancelDownload('${escHtml(d._key || '')}')">✕ Cancel</button>`
          : ''}
      </td>
    </tr>`;
  }).join('');
}

function renderPagination() {
  const container = document.getElementById('pagination');
  if (!container) return;
  const totalPages = Math.ceil(dlTotal / dlLimit) || 1;
  if (totalPages <= 1) { container.innerHTML = ''; return; }

  let html = `<button class="page-btn" onclick="changePage(${dlPage - 1})" ${dlPage <= 1 ? 'disabled' : ''}>‹ Prev</button>`;
  const start = Math.max(1, dlPage - 2);
  const end = Math.min(totalPages, dlPage + 2);
  if (start > 1) html += `<button class="page-btn" onclick="changePage(1)">1</button>${start > 2 ? '<span style="padding:0 4px;color:var(--text-muted)">…</span>' : ''}`;
  for (let p = start; p <= end; p++) {
    html += `<button class="page-btn ${p === dlPage ? 'active' : ''}" onclick="changePage(${p})">${p}</button>`;
  }
  if (end < totalPages) html += `${end < totalPages - 1 ? '<span style="padding:0 4px;color:var(--text-muted)">…</span>' : ''}<button class="page-btn" onclick="changePage(${totalPages})">${totalPages}</button>`;
  html += `<button class="page-btn" onclick="changePage(${dlPage + 1})" ${dlPage >= totalPages ? 'disabled' : ''}>Next ›</button>`;
  container.innerHTML = html;
}

function changePage(p) {
  const totalPages = Math.ceil(dlTotal / dlLimit) || 1;
  if (p < 1 || p > totalPages) return;
  dlPage = p;
  loadDownloads();
}

async function cancelDownload(key) {
  if (!confirm('Cancel this download?')) return;
  try {
    const resp = await fetch(`/api/downloads/${key}`, { method: 'DELETE' });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Cancel failed');
    showToast('Download cancelled', 'success');
    loadDownloads(false);
    loadStats();
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function syncDownloads() {
  const btn = document.getElementById('syncBtn');
  if (btn) { btn.disabled = true; btn.innerHTML = '<span class="btn-spinner"></span> Syncing…'; }
  try {
    const resp = await fetch('/api/downloads/sync', { method: 'POST' });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Sync failed');
    showToast(`Synced ${data.synced} downloads`, 'success');
    loadDownloads(false);
    loadStats();
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = '🔄 Sync'; }
  }
}

/* ─────────────────────────────────────────────────────────────────────
   ADMIN PAGE
   ───────────────────────────────────────────────────────────────────── */
function initAdminPage() {
  const sidebar = document.getElementById('adminSidebar');
  if (!sidebar) return;
  loadAdminConfig();
  // Default to first section
  showAdminSection('connection');
}

function showAdminSection(id) {
  document.querySelectorAll('.settings-section').forEach(s => s.classList.remove('active'));
  document.querySelectorAll('.sidebar-item').forEach(i => i.classList.remove('active'));
  const section = document.getElementById(`section-${id}`);
  if (section) section.classList.add('active');
  const sideItem = document.querySelector(`.sidebar-item[data-section="${id}"]`);
  if (sideItem) sideItem.classList.add('active');
}

async function loadAdminConfig() {
  try {
    const resp = await fetch('/api/admin/config');
    const cfg = await resp.json();
    if (!resp.ok) throw new Error(cfg.error || 'Failed to load config');

    const set = (id, val) => { const el = document.getElementById(id); if (el) el.value = val ?? ''; };
    set('cfgSlskdUrl',      cfg.slskd?.base_url);
    set('cfgSlskdKey',      cfg.slskd?.api_key);
    set('cfgSlskdDir',      cfg.slskd?.download_dir);
    set('cfgSlskdTimeout',  cfg.slskd?.timeout);
    set('cfgDbHost',        cfg.database?.host);
    set('cfgDbPort',        cfg.database?.port);
    set('cfgDbUser',        cfg.database?.username);
    set('cfgDbPass',        cfg.database?.password);
    set('cfgDbName',        cfg.database?.database);
    set('cfgUiTheme',       cfg.ui?.theme);
    set('cfgUiPerPage',     cfg.ui?.items_per_page);
    set('cfgSearchLimit',   cfg.search?.default_results_limit);
    set('cfgSearchMax',     cfg.search?.max_results_limit);
    set('cfgSearchTimeout', cfg.search?.search_timeout);

    // System info
    const info = document.getElementById('sysInfo');
    if (info) {
      info.innerHTML = `
        <div class="info-grid">
          <div class="info-item"><div class="info-key">App Host</div><div class="info-value">${escHtml(String(cfg.app?.host || ''))}</div></div>
          <div class="info-item"><div class="info-key">App Port</div><div class="info-value">${escHtml(String(cfg.app?.port || ''))}</div></div>
          <div class="info-item"><div class="info-key">Debug Mode</div><div class="info-value">${cfg.app?.debug ? 'Enabled' : 'Disabled'}</div></div>
          <div class="info-item"><div class="info-key">Setup Complete</div><div class="info-value">${cfg.app?.setup_complete ? '✅ Yes' : '❌ No'}</div></div>
        </div>`;
    }
  } catch (err) {
    showToast(err.message, 'error');
  }
}

async function saveAdminConfig() {
  const get = (id) => document.getElementById(id)?.value;
  const payload = {
    slskd: {
      base_url:     get('cfgSlskdUrl'),
      api_key:      get('cfgSlskdKey'),
      download_dir: get('cfgSlskdDir'),
      timeout:      Number(get('cfgSlskdTimeout')) || 30,
    },
    database: {
      host:     get('cfgDbHost'),
      port:     Number(get('cfgDbPort')) || 8529,
      username: get('cfgDbUser'),
      password: get('cfgDbPass'),
      database: get('cfgDbName'),
    },
    ui: {
      theme:          get('cfgUiTheme'),
      items_per_page: Number(get('cfgUiPerPage')) || 25,
    },
    search: {
      default_results_limit: Number(get('cfgSearchLimit')) || 50,
      max_results_limit:     Number(get('cfgSearchMax')) || 200,
      search_timeout:        Number(get('cfgSearchTimeout')) || 10,
    },
  };
  const btn = document.getElementById('saveConfigBtn');
  if (btn) { btn.disabled = true; btn.innerHTML = '<span class="btn-spinner"></span> Saving…'; }
  try {
    const resp = await fetch('/api/admin/config', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Save failed');
    showToast('Configuration saved', 'success');
    if (payload.ui?.theme) {
      document.documentElement.setAttribute('data-theme', payload.ui.theme);
      localStorage.setItem('ss-theme', payload.ui.theme);
    }
  } catch (err) {
    showToast(err.message, 'error');
  } finally {
    if (btn) { btn.disabled = false; btn.innerHTML = '💾 Save All'; }
  }
}

async function testAdminSlskd() {
  const resultEl = document.getElementById('slskdTestResult');
  if (resultEl) { resultEl.className = 'test-result'; resultEl.style.display = 'none'; }
  try {
    const resp = await fetch('/api/admin/test-slskd', { method: 'POST' });
    const data = await resp.json();
    if (resultEl) {
      resultEl.textContent = data.success ? '✅ Connection successful' : `❌ ${data.error || 'Connection failed'}`;
      resultEl.className = `test-result ${data.success ? 'success' : 'error'}`;
    }
    showToast(data.success ? 'slskd connected!' : data.error || 'Connection failed', data.success ? 'success' : 'error');
  } catch (err) {
    if (resultEl) { resultEl.textContent = `❌ ${err.message}`; resultEl.className = 'test-result error'; }
    showToast(err.message, 'error');
  }
}

async function testAdminDb() {
  const resultEl = document.getElementById('dbTestResult');
  if (resultEl) { resultEl.className = 'test-result'; resultEl.style.display = 'none'; }
  try {
    const resp = await fetch('/api/admin/test-db', { method: 'POST' });
    const data = await resp.json();
    if (resultEl) {
      resultEl.textContent = data.success ? '✅ Database connected' : '❌ Connection failed';
      resultEl.className = `test-result ${data.success ? 'success' : 'error'}`;
    }
    showToast(data.success ? 'Database connected!' : 'Database connection failed', data.success ? 'success' : 'error');
  } catch (err) {
    if (resultEl) { resultEl.textContent = `❌ ${err.message}`; resultEl.className = 'test-result error'; }
    showToast(err.message, 'error');
  }
}

/* ─────────────────────────────────────────────────────────────────────
   SETUP WIZARD
   ───────────────────────────────────────────────────────────────────── */
let currentStep = 1;
const TOTAL_STEPS = 5;

function initSetupPage() {
  if (!document.getElementById('setupCard')) return;
  showStep(1);
}

function showStep(n) {
  currentStep = Math.min(Math.max(n, 1), TOTAL_STEPS);
  document.querySelectorAll('.setup-step').forEach((s, i) => {
    s.classList.toggle('active', i + 1 === currentStep);
  });
  document.querySelectorAll('.step-item').forEach((s, i) => {
    s.classList.remove('done', 'active');
    if (i + 1 < currentStep)  s.classList.add('done');
    if (i + 1 === currentStep) s.classList.add('active');
  });
  document.getElementById('prevBtn').style.display = currentStep > 1 ? '' : 'none';
  const nextBtn = document.getElementById('nextBtn');
  if (currentStep === TOTAL_STEPS) {
    nextBtn.style.display = 'none';
  } else if (currentStep === TOTAL_STEPS - 1) {
    nextBtn.textContent = '🚀 Complete Setup';
    nextBtn.style.display = '';
  } else {
    nextBtn.textContent = 'Next →';
    nextBtn.style.display = '';
  }
}

function nextStep() {
  if (currentStep === TOTAL_STEPS - 1) {
    completeSetup();
  } else {
    showStep(currentStep + 1);
  }
}

function prevStep() {
  showStep(currentStep - 1);
}

async function testSetupSlskd() {
  const url    = document.getElementById('setupSlskdUrl')?.value?.trim() || 'http://localhost:5030';
  const apiKey = document.getElementById('setupSlskdKey')?.value?.trim() || '';
  const btn    = document.getElementById('testSlskdBtn');
  const result = document.getElementById('setupSlskdResult');

  if (btn) { btn.disabled = true; btn.innerHTML = '<span class="btn-spinner"></span> Testing…'; }
  if (result) { result.className = 'test-result'; result.style.display = 'none'; }

  try {
    const resp = await fetch('/api/setup/test-slskd', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ base_url: url, api_key: apiKey }),
    });
    const data = await resp.json();
    if (result) {
      result.textContent = data.success ? '✅ Connected to slskd successfully!' : `❌ ${data.error || 'Connection failed'}`;
      result.className = `test-result ${data.success ? 'success' : 'error'}`;
    }
    showToast(data.success ? 'slskd connection verified!' : data.error || 'Connection failed', data.success ? 'success' : 'error');
  } catch (err) {
    if (result) { result.textContent = `❌ ${err.message}`; result.className = 'test-result error'; }
    showToast(err.message, 'error');
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '🔌 Test Connection'; }
  }
}

async function testSetupDb() {
  const config = {
    host:     document.getElementById('setupDbHost')?.value?.trim() || 'localhost',
    port:     Number(document.getElementById('setupDbPort')?.value) || 8529,
    username: document.getElementById('setupDbUser')?.value?.trim() || 'root',
    password: document.getElementById('setupDbPass')?.value?.trim() || '',
    database: document.getElementById('setupDbName')?.value?.trim() || 'soulsync',
  };
  const btn    = document.getElementById('testDbBtn');
  const result = document.getElementById('setupDbResult');

  if (btn) { btn.disabled = true; btn.innerHTML = '<span class="btn-spinner"></span> Testing…'; }
  if (result) { result.className = 'test-result'; result.style.display = 'none'; }

  try {
    const resp = await fetch('/api/setup/test-db', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(config),
    });
    const data = await resp.json();
    if (result) {
      result.textContent = data.success ? '✅ Database connected successfully!' : '❌ Connection failed — check host, port and credentials';
      result.className = `test-result ${data.success ? 'success' : 'error'}`;
    }
    showToast(data.success ? 'Database connection verified!' : 'Database connection failed', data.success ? 'success' : 'error');
  } catch (err) {
    if (result) { result.textContent = `❌ ${err.message}`; result.className = 'test-result error'; }
    showToast(err.message, 'error');
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = '🔌 Test Connection'; }
  }
}

async function completeSetup() {
  const payload = {
    slskd: {
      base_url:     document.getElementById('setupSlskdUrl')?.value?.trim() || 'http://localhost:5030',
      api_key:      document.getElementById('setupSlskdKey')?.value?.trim() || '',
      download_dir: document.getElementById('setupDownloadDir')?.value?.trim() || '/music/downloads',
    },
    database: {
      host:     document.getElementById('setupDbHost')?.value?.trim() || 'localhost',
      port:     Number(document.getElementById('setupDbPort')?.value) || 8529,
      username: document.getElementById('setupDbUser')?.value?.trim() || 'root',
      password: document.getElementById('setupDbPass')?.value?.trim() || '',
      database: document.getElementById('setupDbName')?.value?.trim() || 'soulsync',
    },
  };

  const nextBtn = document.getElementById('nextBtn');
  if (nextBtn) { nextBtn.disabled = true; nextBtn.innerHTML = '<span class="btn-spinner"></span> Setting up…'; }

  try {
    const resp = await fetch('/api/setup/complete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || 'Setup failed');
    showStep(5);
    showToast('Setup complete! 🎉', 'success');
  } catch (err) {
    showToast(err.message, 'error');
    if (nextBtn) { nextBtn.disabled = false; nextBtn.textContent = '🚀 Complete Setup'; }
  }
}

/* ─────────────────────────────────────────────────────────────────────
   INIT
   ───────────────────────────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
  // Theme toggle button
  const themeBtn = document.getElementById('themeToggle');
  if (themeBtn) {
    const theme = localStorage.getItem('ss-theme') || 'dark';
    themeBtn.textContent = theme === 'dark' ? '☀️' : '🌙';
    themeBtn.addEventListener('click', toggleTheme);
  }

  // Highlight active nav link
  const path = window.location.pathname;
  document.querySelectorAll('.nav-link').forEach(a => {
    a.classList.remove('active');
    if ((path === '/' && a.getAttribute('href') === '/') ||
        (path !== '/' && a.getAttribute('href') !== '/' && path.startsWith(a.getAttribute('href')))) {
      a.classList.add('active');
    }
  });

  // Page-specific init
  initSearchPage();
  initDownloadsPage();
  initAdminPage();
  initSetupPage();
});
