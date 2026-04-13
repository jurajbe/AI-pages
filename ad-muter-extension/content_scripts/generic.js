/**
 * Generic Video Ad Audio Muter
 *
 * Works on any website by detecting common ad signals around <video> elements:
 *  - Ad-related class names / attributes on or near the video
 *  - VAST / IMA SDK overlay containers
 *  - Video source URL patterns matching known ad CDNs
 *  - Sudden very-short video duration (most pre-roll ads are < 60 s)
 *    combined with structural ad indicators
 *
 * This script skips YouTube and Twitch because dedicated scripts handle those.
 */

(function () {
  'use strict';

  const SKIP_HOSTS = ['youtube.com', 'youtu.be', 'twitch.tv'];
  if (SKIP_HOSTS.some((h) => location.hostname.includes(h))) return;

  if (window.__adMuterGenericActive) return;
  window.__adMuterGenericActive = true;

  // ── Config ───────────────────────────────────────────────────────────────────

  // Class / attribute patterns that strongly suggest an ad container
  const AD_CLASS_PATTERNS = [
    /\bad[-_]?(container|overlay|player|slot|unit|wrap|banner|break|roll|pod|interstitial|preroll|midroll|postroll)\b/i,
    /\b(preroll|midroll|postroll|ad-show|advert|advertisement|sponsored)\b/i,
    /\bimaContainer\b/i,
    /\bvast[-_]?(ad|container|player)\b/i,
  ];

  // CDN / URL patterns that appear in ad video sources
  const AD_URL_PATTERNS = [
    /amazon-adsystem\.com/,
    /googlesyndication\.com/,
    /doubleclick\.net/,
    /2mdn\.net/,
    /imasdk\.googleapis\.com/,
    /\bad\.youtube\.com/,
    /ads\.rubiconproject\.com/,
    /securepubads\.g\.doubleclick\.net/,
    /[?&](adurl|ad_url|vast_url|adsid)=/i,
  ];

  // How many ancestors above a <video> to inspect for ad classes
  const ANCESTOR_DEPTH = 6;

  // ── State ────────────────────────────────────────────────────────────────────

  // Map<HTMLVideoElement, { wasMuted: boolean, adActive: boolean }>
  const videoState = new WeakMap();

  let checkInterval = null;
  let observer = null;

  // ── Detection ────────────────────────────────────────────────────────────────

  function matchesAdPattern(str) {
    return AD_CLASS_PATTERNS.some((p) => p.test(str));
  }

  function isAdUrl(url) {
    return url && AD_URL_PATTERNS.some((p) => p.test(url));
  }

  function hasAdOverlayNear(video) {
    // Check the video element itself and its ancestors
    let el = video;
    for (let i = 0; i < ANCESTOR_DEPTH && el; i++) {
      const classStr = el.className || '';
      const id = el.id || '';
      const role = el.getAttribute('role') || '';
      const dataAttr = el.dataset ? Object.values(el.dataset).join(' ') : '';

      if (matchesAdPattern(classStr) || matchesAdPattern(id) ||
          matchesAdPattern(role) || matchesAdPattern(dataAttr)) {
        return true;
      }
      el = el.parentElement;
    }

    // Also scan siblings / nearby DOM for VAST / IMA containers
    const container = video.closest('[class],[id]') || video.parentElement;
    if (container) {
      const nearby = container.querySelectorAll('[class],[id],[data-ad],[data-vast]');
      for (const node of nearby) {
        if (matchesAdPattern(node.className || '') ||
            matchesAdPattern(node.id || '') ||
            node.hasAttribute('data-ad') ||
            node.hasAttribute('data-vast')) {
          return true;
        }
      }
    }

    return false;
  }

  function isVideoShowingAd(video) {
    // 1. URL-based detection
    if (isAdUrl(video.src)) return true;
    if (video.currentSrc && isAdUrl(video.currentSrc)) return true;

    // 2. Structural ad overlay near the video
    if (hasAdOverlayNear(video)) return true;

    // 3. Check <source> children
    for (const source of video.querySelectorAll('source')) {
      if (isAdUrl(source.src)) return true;
    }

    return false;
  }

  // ── Per-video mute control ───────────────────────────────────────────────────

  function handleVideo(video) {
    let state = videoState.get(video);
    if (!state) {
      state = { wasMuted: video.muted, adActive: false };
      videoState.set(video, state);
    }

    const adNow = isVideoShowingAd(video);

    if (adNow && !state.adActive) {
      state.adActive = true;
      state.wasMuted = video.muted;
      video.muted = true;
      notifyBackground('ad-started');
      console.debug('[AdMuter] Generic ad detected on', location.hostname, '— muted.');
    } else if (!adNow && state.adActive) {
      state.adActive = false;
      video.muted = state.wasMuted;
      notifyBackground('ad-ended');
      console.debug('[AdMuter] Generic ad ended on', location.hostname, '— audio restored.');
    }
  }

  function evaluateAll() {
    document.querySelectorAll('video').forEach(handleVideo);
  }

  // ── Communication ────────────────────────────────────────────────────────────

  function notifyBackground(event) {
    try {
      chrome.runtime.sendMessage({ source: 'generic', event });
    } catch (_) {}
  }

  // ── Observers ────────────────────────────────────────────────────────────────

  function startObserving() {
    checkInterval = setInterval(evaluateAll, 800);

    observer = new MutationObserver((mutations) => {
      let relevant = false;
      for (const m of mutations) {
        if (m.type === 'childList' || m.attributeName === 'class' ||
            m.attributeName === 'src' || m.attributeName === 'id') {
          relevant = true;
          break;
        }
      }
      if (relevant) evaluateAll();
    });

    observer.observe(document.body, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ['class', 'id', 'src', 'data-ad', 'data-vast']
    });
  }

  function stopObserving() {
    clearInterval(checkInterval);
    observer?.disconnect();
  }

  // ── Boot ─────────────────────────────────────────────────────────────────────

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
      startObserving();
      evaluateAll();
    });
  } else {
    startObserving();
    evaluateAll();
  }

  chrome.runtime.onMessage.addListener((msg) => {
    if (msg.command === 'disable') stopObserving();
    if (msg.command === 'enable')  { stopObserving(); startObserving(); evaluateAll(); }
  });
})();
