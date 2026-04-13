# Ad Audio Muter — Installation Guide

## Installing in Brave (or Chrome)

1. Open Brave and navigate to `brave://extensions/`
   (Chrome: `chrome://extensions/`)

2. Enable **Developer mode** (toggle in the top-right corner).

3. Click **Load unpacked**.

4. Select the `ad-muter-extension` folder (the folder containing `manifest.json`).

5. The extension icon (🔇) will appear in your toolbar. Click it to open the popup.

## How it works

| Site | Detection method |
|------|-----------------|
| **YouTube** | Watches for `.ad-showing` / `.ad-interrupting` classes on the player container, plus ad overlay elements (skip button, ad badge, duration counter). |
| **Twitch** | Detects `[data-a-target="ad-overlay"]`, `.video-ad-label`, ad countdown timers, and ad CDN URL patterns. |
| **Other sites** | Scans class names, element IDs, and `<video src>` URLs for known ad patterns (VAST, IMA SDK, DoubleClick, etc.). |

When an ad is detected the video element is muted. When the ad finishes the previous mute state is restored, so users who were already muted stay muted.

## Popup

- **Status badge** — shows *Watching* (green), *Ad muted!* (red), or *Disabled* (grey).
- **Ads muted counter** — total ads muted on the current tab.
- **Platform label** — YT / TW / Web.
- **Toggle switch** — globally enable or disable the extension without uninstalling it.

## Updating

Reload the extension on `brave://extensions/` after making changes to any source file.
