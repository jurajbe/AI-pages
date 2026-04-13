/**
 * Background Service Worker — Ad Audio Muter
 *
 * Tracks per-tab ad state and exposes it to the popup.
 * Also manages the enabled/disabled toggle across all tabs.
 */

'use strict';

// Map<tabId, { adActive: boolean, source: string, mutedCount: number }>
const tabState = new Map();

let globalEnabled = true;

// ── Persistence ───────────────────────────────────────────────────────────────

chrome.storage.local.get(['enabled'], (result) => {
  if (result.enabled !== undefined) globalEnabled = result.enabled;
});

// ── Message handling ──────────────────────────────────────────────────────────

chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  const tabId = sender.tab?.id;

  // Messages from content scripts
  if (msg.event === 'ad-started' && tabId !== undefined) {
    let state = tabState.get(tabId) || { adActive: false, source: '', mutedCount: 0 };
    state.adActive = true;
    state.source = msg.source || 'unknown';
    state.mutedCount = (state.mutedCount || 0) + 1;
    tabState.set(tabId, state);
    updateIcon(tabId, true);
  }

  if (msg.event === 'ad-ended' && tabId !== undefined) {
    let state = tabState.get(tabId) || { adActive: false, source: '', mutedCount: 0 };
    state.adActive = false;
    tabState.set(tabId, state);
    updateIcon(tabId, false);
  }

  // Messages from the popup
  if (msg.command === 'get-state') {
    sendResponse({ enabled: globalEnabled });
    return true;
  }

  if (msg.command === 'get-tab-state') {
    const tabId = msg.tabId;
    sendResponse(tabState.get(tabId) || { adActive: false, source: '', mutedCount: 0 });
    return true;
  }

  if (msg.command === 'toggle') {
    globalEnabled = !globalEnabled;
    chrome.storage.local.set({ enabled: globalEnabled });

    // Broadcast enable/disable to all tabs
    chrome.tabs.query({}, (tabs) => {
      for (const tab of tabs) {
        try {
          chrome.tabs.sendMessage(tab.id, {
            command: globalEnabled ? 'enable' : 'disable'
          });
        } catch (_) {}
      }
    });

    sendResponse({ enabled: globalEnabled });
    return true;
  }
});

// ── Clean up state when a tab is closed ──────────────────────────────────────

chrome.tabs.onRemoved.addListener((tabId) => {
  tabState.delete(tabId);
});

// ── Icon helper ───────────────────────────────────────────────────────────────

function updateIcon(tabId, adActive) {
  const suffix = adActive ? '48' : '48';
  // In a production build you'd swap between a "muted" and "active" icon;
  // for now we just set a badge to communicate state.
  const badge = adActive ? 'AD' : '';
  const color = adActive ? '#e53935' : '#43a047';

  chrome.action.setBadgeText({ text: badge, tabId });
  chrome.action.setBadgeBackgroundColor({ color, tabId });
}
