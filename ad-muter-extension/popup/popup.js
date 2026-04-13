'use strict';

const adStatusEl  = document.getElementById('adStatus');
const muteCountEl = document.getElementById('muteCount');
const siteLabelEl = document.getElementById('siteLabel');
const enableToggle = document.getElementById('enableToggle');

// ── Load initial state ────────────────────────────────────────────────────────

chrome.runtime.sendMessage({ command: 'get-state' }, (res) => {
  if (res) enableToggle.checked = res.enabled;
});

chrome.tabs.query({ active: true, currentWindow: true }, (tabs) => {
  if (!tabs[0]) return;
  const tabId = tabs[0].id;

  chrome.runtime.sendMessage({ command: 'get-tab-state', tabId }, (state) => {
    if (!state) return;
    renderState(state);
  });
});

// ── Toggle ────────────────────────────────────────────────────────────────────

enableToggle.addEventListener('change', () => {
  chrome.runtime.sendMessage({ command: 'toggle' }, (res) => {
    if (res) enableToggle.checked = res.enabled;

    if (!res || !res.enabled) {
      adStatusEl.textContent = 'Disabled';
      adStatusEl.className = 'status-badge off';
    } else {
      adStatusEl.textContent = 'Watching';
      adStatusEl.className = 'status-badge watching';
    }
  });
});

// ── Render ────────────────────────────────────────────────────────────────────

function renderState(state) {
  muteCountEl.textContent = state.mutedCount || 0;

  const platformLabels = {
    youtube: 'YT',
    twitch:  'TW',
    generic: 'Web'
  };
  siteLabelEl.textContent = platformLabels[state.source] || '—';

  if (state.adActive) {
    adStatusEl.textContent = 'Ad muted!';
    adStatusEl.className = 'status-badge active';
  } else if (enableToggle.checked) {
    adStatusEl.textContent = 'Watching';
    adStatusEl.className = 'status-badge watching';
  } else {
    adStatusEl.textContent = 'Disabled';
    adStatusEl.className = 'status-badge off';
  }
}
