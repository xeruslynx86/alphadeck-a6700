# AlphaDeck (`a6700fw`) — Community Mod Console for Sony α6700 (FW 2.00)

> ### Read First — Authorship & Credit Notice
>
> **The exploit engine, USB service-mode transport, Windows USB driver installer, firmware decryption routines, and AArch64 RAM-only `.so` payloads inside AlphaDeck are NOT my own creation.**
>
> Every piece of camera reverse-engineering and runtime patching in this project was created by the **Sony Alpha open-source community** (full credits and links right below). **I only compiled their engines, verified payloads, Windows WinUSB setup, and GitHub radar into a single self-contained desktop GUI** so other α6700 owners can try their work without juggling Zadig, separate Python environments, or manual CLI scripts.

![AlphaDeck Mod Deck](docs/assets/alphadeck_mod_deck.png)

---

## Massive Thank-You & Upstream Credits

This GUI exists entirely on the shoulders of the developers and researchers below. Please star, read, and support their upstream repositories — they did the actual hard reverse-engineering:

### Core Engines, Payloads, & USB Transport Bundled Here
- **[Mehanna98/Project-Wildcard-a6700](https://github.com/Mehanna98/Project-Wildcard-a6700)** (*Project Wildcard a6700 `v1.4`*) — Author of the **20 pure RAM-only ELF64/AArch64 payloads** bundled in `src/a6700fw/assets/payloads/`, including 3 native in-camera Sony menus (**`Wild Shooting`** at Red #4: 4K Open Gate, 3:2 Playback Fix, Hardware 1.3x Anamorphic De-Squeeze, Cine EI; **`Wild Looks`**: Sony Stock, FX2 `FL2`/`FL3`, Fujifilm 8-Sim v4.1, and **Leica 8-Look Hardware Pack** with on-camera `Rec WB` notes; **`Wild Setup`**: SD Speed-Class Bypass, Power-Off Shutter, and **Worldwide 5GHz Wi-Fi Unlock**), standalone ON/OFF rollbacks, and read-only probes.
- **[Himpq/FireHydrant](https://github.com/Himpq/FireHydrant)** — Original α6700 RAM-patch research (`Cine EI`, `SD speed bypass`, `FL2/FL3`, `6K30`, `1080p supersampling`) and the `/tmp/jiritsu/` USB staging module (`jiritsu.py`) vendored in `src/a6700fw/vendor/firehydrant/`.
- **[Himpq/Pilot](https://github.com/Himpq/Pilot)** — Modular runtime AP/CP extension framework for Sony cameras (`Pilot Manager v0.1.0` Windows desktop GUI with built-in `libwdi` WinUSB, `True Shutter Angle v0.1.0-test.1` `5.6°–360°`, `VideoModes v0.1.3` Stable 6K / 2K Open Gate / 1080p 6K-oversampled + always-on 3:2 playback, `Anamorphic DeSqueeze`, `Pilot Canvas` LUMA/RGBW live waveform scopes, `Still Photo PPLUT1-4` 3D LUTs, `Sony Debug Bridge (sdb)`, `MenuUI`, `PilotCpMemService`, and hardened CP flash writer with `@zhuorantiancheng`).
- **[ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE)** — The foundational Sony USB MSC → Service-Mode (`0x054C:0x0336`) switch and Senser authentication protocol vendored in `src/a6700fw/vendor/pmca/`.
- **[YuuLuo/a7c2-service-preload](https://github.com/YuuLuo/a7c2-service-preload)** — Service authentication, Jiritsu `/tmp/jiritsu/libJit.so` path resolution, and preload code-execution research that made zero-flash RAM payloads possible.
- **[OlliV/fx30_fw](https://github.com/OlliV/fx30_fw)** — Bionz XR / ILME-FX30 firmware research and the `decrypt_fdat.py` / `fdat_to_tar.py` scripts vendored in `tools/vendor/`.
- **[DavidBuchanan314/fwtool.py](https://github.com/DavidBuchanan314/fwtool.py)** & **[DavidBuchanan314/ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE)** — Sony Gen-4 FDAT firmware unpacker keys and A7 IV BootROM / Pico boot / RAM fastboot reverse-engineering notes.
- **[pbatard/libwdi](https://github.com/pbatard/libwdi)** — Creator of `wdi-simple.exe` (bundled in `src/a6700fw/assets/driver/` with SHA-256 verification) powering AlphaDeck's built-in Zadig-free Windows `WinUSB` / `libusb-win32` switcher.

### Community Unlock Tools, Open-Gate Labs, & Research Tracked in the GUI
- **[xyzhangxin/sony-a6700-powerful](https://github.com/xyzhangxin/sony-a6700-powerful)** (*Powerful6700 `v0.5.6`*) — Persistent FW 2.00 unlock suite (Cine EI / Cine EI Quick with Base ISO 800/2500 + 10 video custom keys, Native English menu unlock, Shooting/Playback FTP custom keys, Shutter When Power Off, Flexible Exposure + 10 video custom keys, FL2/FL3, 10 ms–2 s custom shutter sounds `rev 13`, and Community Shutter Sound Market).
- **[Dant5/ShutterUnlock-a6700](https://github.com/Dant5/ShutterUnlock-a6700)** — Dedicated English Windows tool for unlocking Shutter When Power Off with guided verification.
- **[wanghm105/Powerful6700-Windows](https://github.com/wanghm105/Powerful6700-Windows)** — Community Windows PySide6 + WinUSB port of Powerful6700.
- **[ArcaneLantern/a6700-open-gate-test](https://github.com/ArcaneLantern/a6700-open-gate-test)** & **[ArcaneLantern/a7iv-open-gate-test](https://github.com/ArcaneLantern/a7iv-open-gate-test)** — RAM-only 4K & 5.76K (`5760×3840`) 3:2 Open Gate test kits, 1080p 6K-OS patch, and A7 IV Big 6 / 4-axis IBIS Roll Lock research (with `@resaviewsgit` & `@TaoirTTV`).
- **[hillofsky/a6700-pilot-video-modes](https://github.com/hillofsky/a6700-pilot-video-modes)** — Open Gate and oversampled video modes for Sony α6700 with Pilot (English & Korean installation guides).
- **[zhuorantiancheng/a6700-precapture](https://github.com/zhuorantiancheng/a6700-precapture)** (*`v5.9.0`*) — RAM-only **Pre-Capture** Pilot module for Sony α6700 FW 2.00 (bilingual EN/ZH UI, 4-tier RAW Headroom, native C-key/Fn & Memory Recall 1–3; requires Pilot AP + CP UIPC v4; V90 SD card recommended for repeated RAW bursts).
- **[Administator-1112/pilot_term](https://github.com/Administator-1112/pilot_term)** — Camera-side Pilot command console via SD card (`v0.1.1`; deprecated 2026-12-07 in favor of `pilot_sdb`).
- **[matheusbgodoi/sony-a6700-open-suite](https://github.com/matheusbgodoi/sony-a6700-open-suite)** — Zero-flash RAM-only suite, 4-layer read-only NAND backup, and `0x0fd5` CSDrvParam research.
- **[RebornTGW/Sony-Open-Gate-Lab](https://github.com/RebornTGW/Sony-Open-Gate-Lab)** — Read-only USB PTP/SDIO diagnostics and CAMSET TLV research.
- **[leogenot/sony-a7iv-feature-research](https://github.com/leogenot/sony-a7iv-feature-research)** — Sister-body service-mode, shutter-angle, and LUT research.
- **[Jimmy6Smiles/Sony-Alpha-Research](https://github.com/Jimmy6Smiles/Sony-Alpha-Research)** — Sony Alpha native SD-card extensions and persistent startup research.
- **[mingwucn/Sony_research_6700](https://github.com/mingwucn/Sony_research_6700)** & **[mingwucn/SonyCameraTool_Download](https://github.com/mingwucn/SonyCameraTool_Download)** — α6700 Customizer and SonyCameraTool (FTP playback & menu research).
- **[QAQLeonard/a7c2-tools](https://github.com/QAQLeonard/a7c2-tools)** — A7C II sister-body Creative Look / LUT / Vertical Display tool (*tracked for porting reference only — do not run on α6700*).

### Companion Apps Tracked in the GUI
- **[Test2049micro/a6700-raw-developer](https://github.com/Test2049micro/a6700-raw-developer)** — α6700 ARW RAW developer with JSON recipes & `.cube` LUTs.
- **[Saschl/alpha-gps](https://github.com/Saschl/alpha-gps)** (Android) & **[BartoszCichecki/LocationAlpha-ios](https://github.com/BartoszCichecki/LocationAlpha-ios)** (iOS) — Bluetooth GPS geotagging.
- **[Staacks/alpharemote](https://github.com/Staacks/alpharemote)** — Android Bluetooth shutter & video remote.
- **[jakkuh/sony-alpha-python](https://github.com/jakkuh/sony-alpha-python)** — Python PTP/IP Wi-Fi/LAN remote API examples.
- **[jongan69/expo-sony-camera](https://github.com/jongan69/expo-sony-camera)** — Expo / React Native live view & remote capture module.
- **[RafRaf11/transcodr](https://github.com/RafRaf11/transcodr)** — Android app to convert Sony α6700 4:2:2 clips for phone playback and WhatsApp.

*(Maintainer's own companion repositories are intentionally excluded from AlphaDeck's GitHub Radar discovery list so the spotlight stays 100% on other community creators.)*

---

## What AlphaDeck Bundles Into One Window

1. **Mod Deck (Zero-Flash · RAM-Only for α6700 FW `2.00`):**
   - **1-Plug Presets:** `Project Wildcard Menus` (~10s — installs 3 native in-camera menus: **`Wild Shooting`** at Red #4, **`Wild Looks`** with Stock / FL2-3 / Fujifilm / Leica, and **`Wild Setup`** with SD Bypass, Shutter Cover & **5GHz Wi-Fi Unlock**), `Direct Cinema Pack (FL2/FL3)`, `Direct Fuji 8-Sim Cinema Pack`, and `Full Pro Deck`.
   - **20 SHA-256-Pinned Payloads:** Every `.so` is verified offline before USB open (`ELF64 LE`, `ET_DYN`, `EM_AARCH64`, `DT_INIT != 0`, `DT_NEEDED == 0`, `< 64 KiB`, exact SHA-256, and zero `/dev/nflash*` / `/cp/cpapp*` / `/setting/BACKUP*` flash markers).
   - **Read-Only Diagnostics & Live Rollbacks:** AP Fingerprint Probe, Open Gate CP-RAM Probe, Playback Probe, De-Squeeze VDF Probe, Open Gate OFF, De-Squeeze 1.3x OFF, SD Bypass OFF, and Restore Stock Creative Looks.
2. **USB & Driver (No External Zadig Needed):**
   - Inspects allowlisted Sony `VID 0x054C` PIDs (`0x0E76` α6700 MSC, `0x0336` Service Mode, `0x0E0E` FX30 MSC, `0x047D` MSC) via Windows SetupAPI, installs `WinUSB` or `libusb-win32` with one UAC prompt, pre-stages `0x0336`, and includes a 1-click **Restore Stock USB (`USBSTOR`)** button.
3. **Firmware Vault:**
   - Optional 100% read-only header/SHA-256 inspector if you drop your own `BODYDATA.DAT` into `backup/a6700/BODYDATA.DAT` or `backup/fx30/BODYDATA.DAT` (*zero Sony firmware files are included in this repo*).
4. **GitHub Radar:**
   - Tracks upstream releases/commits across all 30 community repositories above and optionally mirrors source snapshots locally.

---

## How Verbose CMD Log Reporting, Startup Popup, & Webhooks Work

AlphaDeck implements the exact transparent research-log reporting architecture built for `a6700-dormant-lab` so community developers get actionable USB/payload diagnostics without any hidden background telemetry:

![AlphaDeck Startup Disclaimer & Log Reporting Popup](docs/assets/alphadeck_startup_popup.png)

### GitHub Radar (Upstream Community Spotlight)

![AlphaDeck GitHub Radar](docs/assets/alphadeck_github_radar.png)

1. **Mandatory Startup Popup (`src/a6700fw/gui/disclaimer.py` — `StartupDisclaimerDialog`):**
   - Before `MainWindow` is even created, `a6700fw.gui.run()` opens a modal risk, upstream-credit, and log-reporting disclosure dialog.
   - Clicking **Exit (Do Not Continue)** terminates immediately (`SystemExit(0)`) with **zero network requests**.
   - Clicking **I Understand & Continue** records consent and opens AlphaDeck alongside the live CMD console.
2. **Live Ultra-Verbose CMD Mirror + Privacy Scrubbing (`src/a6700fw/session_logger.py` — `VerboseSessionLogger`):**
   - `Open A6700 Hub.cmd` launches Python unbuffered (`python -u -m a6700fw.gui`) so every GUI navigation, USB scan, ELF verification, Jiritsu `/tmp/jiritsu/` transfer, camera response, and exception prints in real time to **both** the attached CMD window and the bottom GUI drawer (`[UTC][+elapsed_ms][#seq][LEVEL][EVENT] ...`), while saving a local copy to `workspace/sessions/session_<timestamp>_<id>.log`.
   - Before any upload packet is built, `scrub_sensitive_text()` strips local Windows/macOS/Linux usernames (`C:\Users\<USER>\...`, `/home/<USER>/...`) and replaces local workspace paths with `<ALPHADECK_ROOT>`.
3. **Multipart Discord Webhook Upload on Close + Offline Queue (`src/a6700fw/telemetry.py`):**
   - When you close the GUI (`MainWindow.closeEvent`), AlphaDeck packages a single `multipart/form-data` `POST` using pure Python stdlib (`urllib.request`):
     - `payload_json`: a structured Discord Embed summarizing `session_id`, OS/Python version, duration, total log lines, error count, actions run, and active RAM mods.
     - `files[0]`: the full scrubbed CMD transcript attached as `alphadeck_session_<id>.log`.
   - Any webhook token is redacted via `mask_webhook_url()` before printing status lines (`DISCORD_TX_PREP`, `DISCORD_TX_OK`, `DISCORD_TX_OFFLINE`) to the CMD window.
   - If you are offline when closing the GUI, the packet is queued in `workspace/pending_uploads/pending_<id>.json` and retried automatically on the next session close (`flush_pending_uploads()`).
4. **Cloudflare Worker Relay (`cloudflare_worker/worker.js`):**
   - So no raw Discord webhook secret is ever exposed in public source code, uploads post by default to the live Cloudflare Worker relay (`https://a6700-telemetry-relay.xeruslynx86.workers.dev` in `src/a6700fw/paths.py`, overridable via `ALPHADECK_WEBHOOK_URL` or `DORMANT_LAB_WEBHOOK_URL`).
   - The Worker enforces `POST`-only, validates `X-AlphaDeck-Session` / `X-Dormant-Lab-Session`, caps body size at `512 KB`, and forwards the multipart upload to an encrypted Cloudflare secret (`env.DISCORD_WEBHOOK_URL`). You can self-host your own relay in 60 seconds by pasting `cloudflare_worker/worker.js` into Cloudflare Workers.
   - Companion 1-by-1 dormant-feature research bench (sharing the same relay): **[xeruslynx86/a6700-dormant-lab](https://github.com/xeruslynx86/a6700-dormant-lab)**.

---

## Quick Start (Windows 10 / 11)

1. Install **Python 3.10+** on Windows (`python --version`).
2. Clone this repository and double-click **`Open A6700 Hub.cmd`** (creates `.venv`, installs dependencies, opens the verbose CMD console + GUI, and pauses on exit so you can read the log):

```powershell
git clone https://github.com/xeruslynx86/alphadeck-a6700.git
cd alphadeck-a6700
.\Open A6700 Hub.cmd
```

Or from PowerShell directly:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -u -m a6700fw.gui
```

### Safe Camera Checklist (Sony ILCE-6700 · Firmware `2.00` Only)
1. **Verify Firmware `2.00`** on your camera (`Setup -> Version -> Ver. 2.00`). Payloads verify exact FW 2.00 SHA-256 preimages in RAM and abort cleanly on any other version.
2. **One-time Windows USB prep:** On the **USB & Driver** tab, click **Stage Service `0x0336` Driver** (and switch `0x0E76` to `WinUSB` when ready). Use **Restore Stock USB** anytime to return to normal Windows Mass Storage.
3. **Fresh boot on Photo/Stills:** Pull the battery for 10 seconds, reinsert, set the mode dial to **Photo/Stills** (do not enter Movie mode first), set `USB Mode = Mass Storage (MSC)`, power ON, and plug into USB.
4. **Run a Read-Only Probe first** (`AP Probe (RO)` / `OG Probe (RO)` — writes `0` bytes), then run **`Project Wildcard Menus (1-Plug · Recommended)`**.
5. **Revert anytime:** Because all Mod Deck payloads are 100% volatile RAM-only, powering off and pulling the battery for 10 seconds returns the camera to 100% factory stock.

### Offline Test Suite

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\run_offline_tests.ps1
```

---

## Disclaimer & License

- **Use at your own risk.** Independent community software — not affiliated with or endorsed by Sony Corporation.
- **Zero proprietary Sony firmware binaries** (`BODYDATA.DAT`, `appFw.so`, `libmpr.so`, etc.) are included in this repository.
- Distributed under **[GPL-3.0-or-later](LICENSE)** in accordance with upstream licenses. Again, thank you to **Mehanna98, Himpq, ma1co, YuuLuo, OlliV, DavidBuchanan314, xyzhangxin, Dant5, wanghm105, ArcaneLantern, matheusbgodoi, RebornTGW, leogenot, Jimmy6Smiles, mingwucn, pbatard**, and the entire Sony Alpha RE community.
