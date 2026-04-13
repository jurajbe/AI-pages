/**
 * Twitch Ad Audio Muter
 *
 * Detects Twitch pre-roll and mid-roll ads via DOM signals,
 * mutes the video player during the ad, then restores audio.
 */

(function () {
  'use strict';

  if (window.__adMuterTwitchActive) return;
  window.__adMuterTwitchActive = true;

  let wasMutedBeforeAd = false;
  let adActive = false;
  let checkInterval = null;
  let observer = null;

  // ── Helpers ──────────────────────────────────────────────────────────────────

  function getVideo() {
    return document.querySelector('video');
  }

  function isAdPlaying() {
    // Twitch overlays an ad container over the player during ads
    const adOverlay = document.querySelector(
      '[data-a-target="ad-overlay"], ' +
      '.video-ad-label, ' +
      '.tw-ad-label, ' +
      '[class*="ad-banner"], ' +
      '[class*="AdBanner"], ' +
      '[class*="ad-overlay"]'
    );
    if (adOverlay) return true;

    // Twitch sometimes shows "Ad" text in the player controls
    const adText = document.querySelector('[data-test-selector="ad-countdown"]');
    if (adText) return true;

    // Heuristic: if the main video src contains common ad CDN patterns
    const video = getVideo();
    if (video && video.src) {
      const adPatterns = [/amazon-adsystem/, /doubleclick/, /googlevideo.*ad/i];
      if (adPatterns.some((p) => p.test(video.src))) return true;
    }

    return false;
  }

  // ── Mute / Unmute ────────────────────────────────────────────────────────────

  function muteForAd() {
    if (adActive) return;
    const video = getVideo();
    if (!video) return;

    adActive = true;
    wasMutedBeforeAd = video.muted;
    video.muted = true;

    notifyBackground('ad-started');
    console.debug('[AdMuter] Twitch ad detected — muted.');
  }

  function restoreAfterAd() {
    if (!adActive) return;
    const video = getVideo();
    if (!video) return;

    adActive = false;
    video.muted = wasMutedBeforeAd;

    notifyBackground('ad-ended');
    console.debug('[AdMuter] Twitch ad ended — audio restored.');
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
      chrome.runtime.sendMessage({ source: 'twitch', event });
    } catch (_) {}
  }

  // ── Observers ────────────────────────────────────────────────────────────────

  function startObserving() {
    checkInterval = setInterval(evaluate, 500);

    observer = new MutationObserver(evaluate);
    observer.observe(document.body, {
      subtree: true,
      childList: true,
      attributes: true,
      attributeFilter: ['class', 'data-a-target', 'src']
    });
  }

  function stopObserving() {
    clearInterval(checkInterval);
    observer?.disconnect();
  }

  // ── Boot ─────────────────────────────────────────────────────────────────────

  function waitForVideo() {
    if (getVideo()) {
      startObserving();
      evaluate();
    } else {
      setTimeout(waitForVideo, 600);
    }
  }

  waitForVideo();

  chrome.runtime.onMessage.addListener((msg) => {
    if (msg.command === 'disable') stopObserving();
    if (msg.command === 'enable')  { stopObserving(); startObserving(); evaluate(); }
  });
})();
