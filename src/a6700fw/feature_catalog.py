"""Strings and tokens associated with α6700 feature-unlock research (offline preflight)."""

# If these exist in the official FW 2.00 image, USB/NVRAM unlock tools have firmware assets to enable.
PREFLIGHT_NEEDLES: dict[str, list[str]] = {
    "shutter_when_power_off": [
        "Shutter When Power Off",
        "shutter_when_power_off",
        "shutter_close_at_power_off",
        "PRM_setting_shutter_close_at_power_off",
        "BKID_APP_setting_shutter_close",
    ],
    "flexible_exposure": [
        "Flexible Exposure",
        "flexible_exposure",
        "flexible_exposure_mode",
        "flexible",
    ],
    "fl2_fl3_creative_look": [
        "FL2",
        "FL3",
        "Creative Look",
        "PRM_setting_creative_look",
    ],
    "ftp_transfer": [
        "FTP",
        "ftp_transfer",
        "STRID_MENU_FTP",
    ],
    "electronic_shutter_sound": [
        "Electronic Shutter Sound",
        "shutter_sound",
        "electronic_shutter",
        "e_shutter",
    ],
    "cine_ei_research_only": [
        "Cine EI",
        "cine_ei",
        "Base ISO",
    ],
    "open_gate_risky": [
        "Open Gate",
        "open_gate",
        "STRID_FUNC_MOVIE",
    ],
}