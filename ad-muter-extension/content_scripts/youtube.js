/**
 * YouTube Ad Audio Muter
 *
 * Detects YouTube video ads via DOM class changes and the YouTube API,
 * mutes audio during ads, and restores volume when they end.
 */

(function () {
  'use strict';

  // Avoid injecting multiple times on SPA navigation
  if (window.__adMuterYouTubeActive) return;
  window.__adMuterYouTubeActive = true;

  let wasMutedBeforeAd = false;
  let adActive = false;
  let checkInterval = null;
  let mutationObserver = null;

  // ── Helpers ─────────────────────────────────────────────────────────────────

  function getVideoPlayer() {
    return document.querySelector('video.html5-main-video') ||
           document.querySelector('video');
  }

  function getPlayerContainer() {
    return document.querySelector('.html5-video-player') ||
           document.querySelector('#movie_player');
  }

  function isAdPlaying() {
    const player = getPlayerContainer();
    if (!player) return false;

    // Primary signals
    const hasAdShowingClass = player.classList.contains('ad-showing') ||
                              player.classList.contains('ad-interrupting');
    const adOverlay = document.querySelector(
      '.ytp-ad-player-overlay, .ytp-ad-text, .ytp-ad-preview-container'
    );
    const adBadge = document.querySelector(
      '.ytp-ad-simple-ad-badge, .ytp-ad-duration-remaining'
    );
    const skipButton = document.querySelector(
      '.ytp-skip-ad-button, .ytp-ad-skip-button, .ytp-ad-skip-button-modern'
    );

    return hasAdShowingClass || !!adOverlay || !!adBadge || !!skipButton;
  }

  // ── Mute / Unmute ────────────────────────────────────────────────────────────

  function muteForAd() {
    if (adActive) return;
    const video = getVideoPlayer();
    if (!video) return;

    adActive = true;
    wasMutedBeforeAd = video.muted;
    video.muted = true;

    notifyBackground('ad-started');
    console.debug('[AdMuter] YouTube ad detected — muted.');
  }

  function restoreAfterAd() {
    if (!adActive) return;
    const video = getVideoPlayer();
    if (!video) return;

    adActive = false;
    video.muted = wasMutedBeforeAd;

    notifyBackground('ad-ended');
    console.debug('[AdMuter] YouTube ad ended — audio restored.');
  }

  // ── State machine ────────────────────────────────────────────────────────────

  function evaluate() {
    if (isAdPlaying()) {
      muteForAd();
    } else {
      restoreAfterAd();
    }
  }

  // ── Communication ────────────────────────────────────────────────────────────

  function notifyBackground(event) {
    try {
      chrome.runtime.sendMessage({ source: 'youtube', event });
    } catch (_) {
      // Extension may have been reloaded; safe to ignore.
    }
  }

  // ── Observers ────────────────────────────────────────────────────────────────

  function startObserving() {
    // Poll at a reasonable rate as a safety net
    checkInterval = setInterval(evaluate, 500);

    // React immediately to DOM mutations (class changes on the player)
    mutationObserver = new MutationObserver(evaluate);
    const target = document.body;
    mutationObserver.observe(target, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ['class', 'src']
    });
  }

  function stopObserving() {
    clearInterval(checkInterval);
    mutationObserver?.disconnect();
  }

  // ── SPA navigation (YouTube is a single-page app) ─────────────────────────

  // YouTube fires yt-navigate-finish when it loads a new page
  document.addEventListener('yt-navigate-finish', () => {
    adActive = false;
    evaluate();
  });

  // ── Boot ─────────────────────────────────────────────────────────────────────

  // Wait until the player is in the DOM before starting
  function waitForPlayer() {
    if (getPlayerContainer()) {
      startObserving();
      evaluate();
    } else {
      setTimeout(waitForPlayer, 500);
    }
  }

  waitForPlayer();

  // Listen for enable/disable commands from the popup
  chrome.runtime.onMessage.addListener((msg) => {
    if (msg.command === 'disable') stopObserving();
    if (msg.command === 'enable')  { stopObserving(); startObserving(); evaluate(); }
  });
})();
