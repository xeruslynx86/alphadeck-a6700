"""Structured catalog of all open-source Sony a6700 / FX30 mods.

Includes all 20 verified Project Wildcard RAM-only payloads + read-only diagnostics,
1-plug combos, and ecosystem mods that require Pilot AP/CP hooks, optional flash, or remain in research.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ModItem:
    id: str
    title: str
    subtitle: str
    mode: str  # "read_only" | "ram_only" | "requires_cp_flash" | "requires_ap_pilot" | "flash_optional" | "research"
    category: str  # "diagnostic" | "cinema" | "video" | "looks" | "recovery" | "ecosystem"
    target_body: str  # "a6700_2.00" | "fx30_6.01"
    payload_file: str | None  # bundled .so filename in assets/payloads/ if directly executable
    upstream_repo: str
    camera_prep: str
    revert_note: str
    verified_summary: str


@dataclass(frozen=True)
class ComboPreset:
    id: str
    title: str
    subtitle: str
    mod_ids: tuple[str, ...]
    estimated_seconds: int
    camera_prep: str
    revert_note: str


MOD_CATALOG: tuple[ModItem, ...] = (
    # --- Read-only diagnostics (0 writes) ---
    ModItem(
        id="probe_ro",
        title="AP Firmware Fingerprint Probe",
        subtitle="100% read-only check of appFw.so SHA-256 and runtime memory map.",
        mode="read_only",
        category="diagnostic",
        target_body="a6700_2.00",
        payload_file="a6700_probe_ro.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700",
        camera_prep="Mode dial on Photo/Stills, USB Mode = MSC, camera ON.",
        revert_note="Writes 0 bytes to RAM or flash.",
        verified_summary="ELF64/AArch64 · SHA-256 pinned · 0 flash paths",
    ),
    ModItem(
        id="og_probe_ro",
        title="Open Gate CP-RAM & av-cam Probe",
        subtitle="100% read-only check of CP DMM tables, scaler slots, and av-cam.bin.",
        mode="read_only",
        category="diagnostic",
        target_body="a6700_2.00",
        payload_file="a6700_og_probe_ro.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700",
        camera_prep="Fresh boot on Photo/Stills (do not switch to Movie before plugging in).",
        revert_note="Writes 0 bytes to RAM or flash.",
        verified_summary="Read-only /dev/mem probe · safe pre-check before Open Gate",
    ),
    ModItem(
        id="pb_log_ro",
        title="Playback Diagnostic Probe",
        subtitle="100% read-only diagnostic logger for in-camera playback state.",
        mode="read_only",
        category="diagnostic",
        target_body="a6700_2.00",
        payload_file="a6700_pb_log_ro.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard)",
        camera_prep="USB Mode = MSC, camera ON.",
        revert_note="Writes 0 bytes to RAM or flash.",
        verified_summary="Read-only /dev/mem probe · SHA-256 pinned",
    ),
    ModItem(
        id="desq_probe_ro",
        title="De-Squeeze CP VDF & AF Rect Probe",
        subtitle="100% read-only check of CP VDF De-Squeeze singletons (LCD/EVF/HDMI), DISP shadow, and AF/Tracking rect guards.",
        mode="read_only",
        category="diagnostic",
        target_body="a6700_2.00",
        payload_file="a6700_desq_probe_ro.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard v1.3)",
        camera_prep="USB Mode = MSC, camera ON.",
        revert_note="Writes 0 bytes to RAM or flash (PROT_READ only, DMA dir=0).",
        verified_summary="14.8 KB · v1.3 · Read-only /dev/mem probe · SHA-256 pinned",
    ),
    # --- Built-in Pure RAM-Only Mods (0 flash writes) ---
    ModItem(
        id="wildcard_menus",
        title="Wildcard Native In-Camera Menus (RAM)",
        subtitle="Installs 3 native Sony menus in RAM: Wildcard (Open Gate, 3:2 playback, SD bypass, Shutter Cover, Cine EI), Creative Looks switcher, and Red #4 Shooting Mode -> De-Squeeze Display (1.3x).",
        mode="ram_only",
        category="cinema",
        target_body="a6700_2.00",
        payload_file="a6700_og_menu_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard v1.3)",
        camera_prep="Best run via 'Project Wildcard 1-Plug' combo (loads Creative Looks Pack first). Fresh boot on Photo/Stills.",
        revert_note="100% RAM-only (0 flash writes). Pull battery for 10s to restore stock.",
        verified_summary="65.3 KB · v1.3 · 3 native menus · 0 flash writes",
    ),
    ModItem(
        id="looks_pack",
        title="Creative Looks Pack Loader (Stock / FX2 / Fuji 8-Sim)",
        subtitle="Stages Stock + FX2 (FL2/FL3) + Fujifilm 8-Sim (v4.1 Lmat, full 10-bit Acros/Astia highlights + on-camera two-line Rec WB Kelvin & shift notes) ISP tables in RAM; defaults to Sony Stock on load.",
        mode="ram_only",
        category="looks",
        target_body="a6700_2.00",
        payload_file="a6700_looks_pack_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard v1.3)",
        camera_prep="USB = MSC, camera ON. Paired automatically with Wildcard Menus in the 1-Plug preset.",
        revert_note="Volatile RAM only. Use Restore Stock Looks before normal shutdown if desired, then pull battery 10s.",
        verified_summary="48.2 KB · v1.3 · Fuji WB notes + CP RAM color tables · 0 flash writes",
    ),
    ModItem(
        id="open_gate_4k",
        title="Open Gate 4K ON (3840x2560 · 3:2)",
        subtitle="Full-sensor 3:2 10-bit 4:2:2 across XAVC HS 4K, XAVC S 4K & XAVC S-I 4K All-Intra (24p/25p) + native MP4 headers.",
        mode="ram_only",
        category="video",
        target_body="a6700_2.00",
        payload_file="a6700_og_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard)",
        camera_prep="Fresh battery boot, mode dial on Photo/Stills, USB = MSC. Switch to Movie after unplugging.",
        revert_note="Volatile RAM only. Use 'Open Gate 4K OFF' or pull battery 10s to restore stock.",
        verified_summary="CP data RAM + av-cam + libmpr · 0 flash writes",
    ),
    ModItem(
        id="open_gate_4k_off",
        title="Open Gate 4K OFF (Live RAM Revert)",
        subtitle="Reverts Open Gate 4K back to stock 16:9 in live RAM without rebooting or pulling the battery.",
        mode="ram_only",
        category="recovery",
        target_body="a6700_2.00",
        payload_file="a6700_og_off_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard)",
        camera_prep="Switch dial to Photo/Stills, plug USB MSC, run to restore stock 16:9.",
        revert_note="Cleanly restores stock Open Gate tables in RAM.",
        verified_summary="Built-in live rollback payload · SHA-256 pinned",
    ),
    ModItem(
        id="desqueeze_13x",
        title="Hardware 1.3x Anamorphic De-Squeeze ON",
        subtitle="Real-time hardware 1.3x (2.31:1) anamorphic de-squeeze across LCD, EVF & HDMI with synced AF/Eye-AF/Touch Tracking boxes — zero CP code patches, zero flash writes.",
        mode="ram_only",
        category="video",
        target_body="a6700_2.00",
        payload_file="a6700_desq_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard v1.3)",
        camera_prep="USB = MSC, camera ON. Toggles cleanly alongside Open Gate 4K (3:2) in any order.",
        revert_note="Volatile RAM only (native VDF IPC + CP data cells). Use De-Squeeze OFF or pull battery 10s.",
        verified_summary="18.9 KB · v1.3 · Native VDF IPC + AF sync · 0 CP code patches",
    ),
    ModItem(
        id="desqueeze_13x_off",
        title="Hardware 1.3x Anamorphic De-Squeeze OFF (Live RAM Revert)",
        subtitle="Disables 1.3x De-Squeeze in live RAM and auto-restores stock 16:9 or active Open Gate 3:2 AF/Tracking rects.",
        mode="ram_only",
        category="recovery",
        target_body="a6700_2.00",
        payload_file="a6700_desq_off_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard v1.3)",
        camera_prep="USB = MSC, camera ON.",
        revert_note="Cleanly restores stock De-Squeeze & AF rect state in RAM.",
        verified_summary="19.3 KB · v1.3 live rollback payload · SHA-256 pinned",
    ),
    ModItem(
        id="sd_bypass",
        title="SD Card Speed-Class Bypass ON",
        subtitle="Bypasses Sony's SD speed-class lockout in RAM so V30/V60 cards can record high-bitrate 120p & All-Intra.",
        mode="ram_only",
        category="video",
        target_body="a6700_2.00",
        payload_file="a6700_sd_bypass_ram.so",
        upstream_repo="Himpq/FireHydrant + Mehanna98/Project-Wildcard-a6700",
        camera_prep="USB = MSC, camera ON. Ensure your SD card can actually sustain the bitrate you shoot.",
        revert_note="Volatile RAM only (libmpr.so+0x0E3F0C verified vs your FW 2.00). Use SD Bypass OFF or pull battery.",
        verified_summary="libmpr.so SHA-256 verified · 20B RAM patch · 0 flash writes",
    ),
    ModItem(
        id="sd_bypass_off",
        title="SD Card Speed-Class Bypass OFF",
        subtitle="Restores Sony's stock SD speed-class check in live RAM without rebooting.",
        mode="ram_only",
        category="recovery",
        target_body="a6700_2.00",
        payload_file="a6700_sd_bypass_off_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard)",
        camera_prep="USB = MSC, camera ON.",
        revert_note="Restores stock RateCheck::GetMediaTransferRateInh bytes in RAM.",
        verified_summary="Built-in live rollback payload · SHA-256 pinned",
    ),
    ModItem(
        id="cine_ei",
        title="Cine EI & Cine EI Quick",
        subtitle="Unlocks FX30-style Log Shooting with Base ISO 800 / 2500 switching, EI dial, and LUT support.",
        mode="ram_only",
        category="cinema",
        target_body="a6700_2.00",
        payload_file="a6700_cine_ei_ram.so",
        upstream_repo="Himpq/FireHydrant + Mehanna98/Project-Wildcard-a6700",
        camera_prep="USB = MSC, camera ON. Before powering off later, switch Log Shooting back to Off/Flexible ISO.",
        revert_note="Volatile RAM only (81/81 FW 2.00 appFw.so sites verified). Power cycle reverts.",
        verified_summary="81/81 appFw.so sites verified against your FW 2.00",
    ),
    ModItem(
        id="shutter_when_power_off",
        title="Shutter When Power Off (Sensor Cover)",
        subtitle="Closes the mechanical shutter curtain on power-off to protect the sensor during lens swaps (+ Silent-Mode link).",
        mode="ram_only",
        category="cinema",
        target_body="a6700_2.00",
        payload_file="a6700_shutter_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (from Powerful6700 Pro Pack)",
        camera_prep="USB = MSC, camera ON. Enable under Setup -> Setup Option -> Anti-dust Function -> Shutter When Pwr OFF.",
        revert_note="Volatile RAM only. For permanent dust protection across battery swaps, see Powerful6700 flash option.",
        verified_summary="Part of 115/115 verified appFw.so feature set",
    ),
    ModItem(
        id="flexible_exposure",
        title="Flexible Exposure Mode",
        subtitle="Unlocks FX30-style Flexible Exposure (independent Auto/Manual ISO, Shutter Speed, and Aperture in movie mode).",
        mode="ram_only",
        category="cinema",
        target_body="a6700_2.00",
        payload_file="a6700_exposure_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700",
        camera_prep="USB = MSC, camera ON.",
        revert_note="Volatile RAM only. Power off + battery pull reverts.",
        verified_summary="Part of 115/115 verified appFw.so feature set",
    ),
    ModItem(
        id="ftp_transfer",
        title="Native FTP Transfer + Playback FTP",
        subtitle="Enables Sony pro FTP Transfer menus and playback custom-key FTP upload action in RAM.",
        mode="ram_only",
        category="cinema",
        target_body="a6700_2.00",
        payload_file="a6700_ftp_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700",
        camera_prep="USB = MSC, camera ON.",
        revert_note="Volatile RAM only. Power off + battery pull reverts.",
        verified_summary="Part of 115/115 verified appFw.so feature set",
    ),
    ModItem(
        id="features_bundle",
        title="Pro Pack Bundle (Shutter Cover + Exposure + FTP)",
        subtitle="Enables Shutter When Power Off + Flexible Exposure + Native FTP Transfer together in one RAM write.",
        mode="ram_only",
        category="cinema",
        target_body="a6700_2.00",
        payload_file="a6700_features_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700",
        camera_prep="USB = MSC, camera ON.",
        revert_note="Volatile RAM only (115/115 FW 2.00 appFw.so sites verified). Power cycle reverts.",
        verified_summary="115/115 appFw.so sites verified against your FW 2.00",
    ),
    ModItem(
        id="fl23_looks",
        title="FX2 Creative Looks (FL2 & FL3)",
        subtitle="Loads Sony FX2 FL2 (onto slot IN) and FL3 (onto slot SH) color tables into CP RAM.",
        mode="ram_only",
        category="looks",
        target_body="a6700_2.00",
        payload_file="a6700_fl23_ram.so",
        upstream_repo="Himpq/FireHydrant + Mehanna98/Project-Wildcard-a6700",
        camera_prep="USB = MSC, camera ON. Run 'Restore Stock Looks' before shutdown if you want stock cache restored.",
        revert_note="Run Restore Stock Looks, power off cleanly, then pull battery for 10s.",
        verified_summary="CP RAM color tables · 0 flash writes",
    ),
    ModItem(
        id="fuji_8sim",
        title="Fujifilm 8-Sim Hardware Pack (v4.1 Lmat)",
        subtitle="Upgraded 8-sim ISP pack (Provia, Astia, Velvia, Classic Neg., Classic Chrome, Eterna, Acros, Reala Ace) with v4.1 full 10-bit Acros/Astia highlights & live camera UI names.",
        mode="ram_only",
        category="looks",
        target_body="a6700_2.00",
        payload_file="a6700_fuji_ram.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard v1.0.1)",
        camera_prep="USB = MSC, camera ON. Works standalone or switchable live via Project Wildcard Menus.",
        revert_note="Run Restore Stock Looks, power off cleanly, then pull battery for 10s.",
        verified_summary="44.2 KB · v1.0.1 Lmat · full 10-bit highlights · 0 flash writes",
    ),
    ModItem(
        id="restore_stock_looks",
        title="Restore Stock Creative Looks",
        subtitle="Restores factory Creative Look RAM tables & native Sony names (reverses FL2/FL3 or Fujifilm 8-Sim v4.1 cleanly).",
        mode="ram_only",
        category="recovery",
        target_body="a6700_2.00",
        payload_file="a6700_cc_restore_stock.so",
        upstream_repo="Mehanna98/Project-Wildcard-a6700 (Project Wildcard v1.0.1)",
        camera_prep="USB = MSC, camera ON. After completion: unplug, power OFF normally once, then pull battery 10s.",
        revert_note="Cleanly resets Creative Look cache to factory stock.",
        verified_summary="15.9 KB · v1.0.1 rollback payload · SHA-256 pinned",
    ),
    # --- Other Open-Source Ecosystem Mods (Transparent Status — Never Silently Flashed) ---
    ModItem(
        id="arcane_576k_og",
        title="5.76K Open Gate + 50p OG + In-Camera Playback",
        subtitle="ArcaneLantern RAM-only designs: 5760x3840 3:2 Open Gate, 4K Open Gate 50p, and in-camera 3:2 playback fix.",
        mode="ram_only",
        category="ecosystem",
        target_body="a6700_2.00",
        payload_file=None,
        upstream_repo="ArcaneLantern/a6700-open-gate-test",
        camera_prep="All 1,214/1,214 static bytes & 52/52 guards verified vs your FW 2.00 (mirrored in tools/sources). Includes Android OTG app.",
        revert_note="RAM-only design; high bitrate/thermal profile on 5.76K — use V90 SD card.",
        verified_summary="1,214/1,214 bytes + 7/7 ID verified vs your FW 2.00",
    ),
    ModItem(
        id="pilot_desqueeze",
        title="Anamorphic DeSqueeze (7 Ratios · LCD/EVF/HDMI)",
        subtitle="1.30x / 1.33x / 1.50x / 1.60x / 1.80x / 2.00x Crop & Full for 16:9 & 3:2 Open Gate + photo protection + AF box scaling.",
        mode="requires_cp_flash",
        category="ecosystem",
        target_body="a6700_2.00",
        payload_file=None,
        upstream_repo="Himpq/Pilot (modules/desqueeze v0.1.0)",
        camera_prep="Requires Pilot CP UIPC v3/v4 flash hook (patches CP Thumb .text & needs CP-side I-cache flush).",
        revert_note="Not pure RAM-only today; Unicorn verified 14/14 ratio modes against your FW 2.00.",
        verified_summary="Unicorn 14/14 PASS vs your FW 2.00 · Needs Pilot CP UIPC",
    ),
    ModItem(
        id="pilot_canvas_waveform",
        title="Live Waveform (LUMA / RGBW) & Pilot Canvas",
        subtitle="Real-time Live View native overlay engine with LUMA/RGBW waveform scopes and shutter-gated focus distance / status widgets.",
        mode="requires_ap_pilot",
        category="ecosystem",
        target_body="a6700_2.00",
        payload_file=None,
        upstream_repo="Himpq/Pilot (pilot_canvas v0.3.0)",
        camera_prep="Requires Pilot AP loader on camera (SD card /pilot/pilot_canvas.so). Does not require CP flash.",
        revert_note="Remove module from SD /pilot/ or uninstall Pilot.",
        verified_summary="Mirrored locally in tools/downloads/Himpq__Pilot",
    ),
    ModItem(
        id="pilot_6k_video_modes",
        title="6K 16:9 (24-50p), 2K Open Gate & 1080p 6K-Oversampled",
        subtitle="Pilot VideoModes v0.1.2: 5760x3240 6K (24-50p), 1920x1280 2K OG (24-60p), and 5952x3348->1080p OS (24-60p).",
        mode="requires_cp_flash",
        category="ecosystem",
        target_body="a6700_2.00",
        payload_file=None,
        upstream_repo="Himpq/Pilot (video-modes v0.1.2 & 6k v0.1.0)",
        camera_prep="6K 16:9 needs Pilot AP loader only; 2K Open Gate & 1080p 6K-OS also require Pilot CP UIPC v4.",
        revert_note="Switch back to Stock inside Pilot Menu UI or uninstall Pilot.",
        verified_summary="Mirrored locally in tools/downloads/Himpq__Pilot",
    ),
    ModItem(
        id="pilot_menu_ui",
        title="Pilot In-Camera Menu UI",
        subtitle="Adds a native Pilot menu entry inside Sony's Setup menu to inspect/toggle SD-card modules without a PC.",
        mode="requires_ap_pilot",
        category="ecosystem",
        target_body="a6700_2.00",
        payload_file=None,
        upstream_repo="Himpq/Pilot (menu-ui v0.3.1)",
        camera_prep="Requires Pilot AP boot hook; stores module config on SD card (/pilot/config.txt).",
        revert_note="Remove /pilot/pilot_menu_ui.so from SD card.",
        verified_summary="Mirrored locally in tools/downloads/Himpq__Pilot",
    ),
    ModItem(
        id="powerful_flash_pack",
        title="Persistent Flash Unlocks + English Menu + Custom Shutter Sounds",
        subtitle="Boot-persistent Shutter Cover, Flexible Exposure, Native English menu unlock, Shooting/Playback FTP custom keys, FL2/FL3 + localized names, Electronic Shutter Sound, and 10 custom WAV shutter sounds.",
        mode="flash_optional",
        category="ecosystem",
        target_body="a6700_2.00",
        payload_file=None,
        upstream_repo="xyzhangxin/sony-a6700-powerful (v0.5.4)",
        camera_prep="Writes flash/NVRAM so features survive battery pull (useful for Shutter When Power Off, English menu unlock, & Custom WAV Shutter Sounds).",
        revert_note="Reversible via Powerful6700 close/untick flow (switch back to Simplified Chinese before closing English menu); never touched by AlphaDeck's RAM Deck.",
        verified_summary="Unicorn 579 passed · Read-only live check passed on your a6700",
    ),
    ModItem(
        id="research_only_mods",
        title="In-Development / Research Only (Not Released on a6700)",
        subtitle="Dynamic Active Stabilization (locked in Powerful6700), Pixel Shift Multi Shoot (FX30 6.01 probe only), FX30 8K Video, and Shutter Angle (no a6700 mod yet).",
        mode="research",
        category="ecosystem",
        target_body="fx30_6.01",
        payload_file=None,
        upstream_repo="OlliV/fx30_fw + xyzhangxin/sony-a6700-powerful + leogenot",
        camera_prep="Not yet safe or released as working a6700 mods; tracked here + in Firmware Vault (FX30 FW 6.01 reference).",
        revert_note="Informational only — cannot be executed.",
        verified_summary="Tracked across FX30 6.01 reference vault & GitHub Radar",
    ),
)

COMBO_PRESETS: tuple[ComboPreset, ...] = (
    ComboPreset(
        id="combo_wildcard",
        title="Project Wildcard Menus (1-Plug · Recommended)",
        subtitle="Installs 3 native in-camera menus: Wildcard (Open Gate, SD Bypass, Shutter Cover, Cine EI), Creative Looks (Stock / FX2 / Fuji 8-Sim + WB notes), and Red #4 De-Squeeze Display (1.3x)!",
        mod_ids=("looks_pack", "wildcard_menus"),
        estimated_seconds=10,
        camera_prep="Fresh boot on Photo/Stills, USB = MSC. Unplug after completion and toggle everything right on the camera!",
        revert_note="100% RAM-only, zero flash. Pulling the battery for 10s restores 100% factory stock.",
    ),
    ComboPreset(
        id="combo_cinema_fl23",
        title="Direct Cinema Pack (1-Plug · FL2/FL3)",
        subtitle="Direct RAM apply: Open Gate 4K 3:2 + Cine EI (800/2500) + FX2 FL2/FL3 Looks in one USB session.",
        mod_ids=("open_gate_4k", "cine_ei", "fl23_looks"),
        estimated_seconds=17,
        camera_prep="Fresh battery boot, mode dial on Photo/Stills, USB = MSC. Do not unplug until all 3 finish.",
        revert_note="100% RAM-only. Power off + 10s battery pull reverts all 3.",
    ),
    ComboPreset(
        id="combo_cinema_fuji",
        title="Direct Fuji 8-Sim Cinema Pack (1-Plug)",
        subtitle="Direct RAM apply: Open Gate 4K 3:2 + Cine EI (800/2500) + Fujifilm 8-Sim Pack in one USB session.",
        mod_ids=("open_gate_4k", "cine_ei", "fuji_8sim"),
        estimated_seconds=17,
        camera_prep="Fresh battery boot, mode dial on Photo/Stills, USB = MSC. Do not unplug until all 3 finish.",
        revert_note="100% RAM-only. Power off + 10s battery pull reverts all 3.",
    ),
    ComboPreset(
        id="combo_full_deck",
        title="Full Pro Deck (1-Plug · 4 Mods)",
        subtitle="Open Gate 4K + Cine EI + Pro Pack (Shutter Cover / Exposure / FTP) + FL2/FL3 in one USB session.",
        mod_ids=("open_gate_4k", "cine_ei", "features_bundle", "fl23_looks"),
        estimated_seconds=22,
        camera_prep="Fresh battery boot, mode dial on Photo/Stills, USB = MSC. Do not unplug until all 4 finish.",
        revert_note="100% RAM-only. Switch Log Shooting off before shutdown, then pull battery 10s.",
    ),
)


def get_mod(mod_id: str) -> ModItem:
    for item in MOD_CATALOG:
        if item.id == mod_id:
            return item
    raise KeyError(f"Unknown mod_id: {mod_id}")


def get_combo(combo_id: str) -> ComboPreset:
    for preset in COMBO_PRESETS:
        if preset.id == combo_id:
            return preset
    raise KeyError(f"Unknown combo_id: {combo_id}")


def executable_mods() -> list[ModItem]:
    return [m for m in MOD_CATALOG if m.payload_file is not None]
