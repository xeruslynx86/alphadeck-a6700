"""AlphaDeck precision dark cinema-instrument visual tokens & Qt stylesheet."""

BG = "#0c1015"
BG_ALT = "#10161e"
SURFACE = "#151c25"
SURFACE_HOVER = "#1b2430"
TEXT = "#edf2f7"
MUTED = "#8b98a9"
LINE = "#243040"
LINE_STRONG = "#334459"

AMBER = "#e69a38"
AMBER_HOVER = "#f0ad54"
AMBER_DIM = "#4a3316"
SKY = "#58a6ff"
EMERALD = "#3fb950"
CORAL = "#f07167"

# Backward-compatible aliases used by existing pages/widgets
ACCENT_DEEP = "#26384d"
ACCENT_BRIGHT = SKY
DANGER = CORAL

ALPHADECK_QSS = f"""
QWidget {{
    background-color: {BG};
    color: {TEXT};
    font-family: "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
}}
QLabel, QCheckBox {{ background: transparent; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background: transparent; border: none; }}
QToolTip {{
    background: {SURFACE};
    color: {TEXT};
    border: 1px solid {LINE_STRONG};
    padding: 5px 8px;
    border-radius: 4px;
}}

/* Left navigation rail */
#Rail {{
    background-color: #090d12;
    border-right: 1px solid {LINE};
}}
#BrandMark {{
    background-color: {AMBER};
    color: #0c1015;
    font-weight: 900;
    font-size: 12px;
    border-radius: 6px;
}}
#BrandTitle {{
    font-weight: 800;
    letter-spacing: 1.2px;
    font-size: 12px;
    color: {TEXT};
}}
#BrandSub {{
    color: {MUTED};
    font-size: 10px;
    letter-spacing: 0.6px;
}}
QListWidget#Nav {{
    background: transparent;
    border: none;
    outline: none;
}}
QListWidget#Nav::item {{
    color: {MUTED};
    padding: 11px 18px;
    margin: 2px 8px;
    border-radius: 6px;
    font-weight: 600;
}}
QListWidget#Nav::item:hover {{
    color: {TEXT};
    background-color: rgba(255, 255, 255, 0.04);
}}
QListWidget#Nav::item:selected {{
    color: {TEXT};
    background-color: rgba(230, 154, 56, 0.14);
    border-left: 3px solid {AMBER};
}}
#RailStatus {{
    background-color: {SURFACE};
    border: 1px solid {LINE};
    border-radius: 8px;
    padding: 10px;
}}
#RailFoot {{
    color: {MUTED};
    font-size: 11px;
}}

/* Top header bar */
#TopBar {{
    background-color: {BG_ALT};
    border-bottom: 1px solid {LINE};
}}
#PageTitle {{
    font-size: 22px;
    font-weight: 800;
    letter-spacing: -0.3px;
}}
#PageLede {{
    color: {MUTED};
    font-size: 12px;
}}
#Busy {{
    color: {AMBER};
    font-weight: 700;
    font-size: 12px;
}}
#SectionTitle {{
    font-size: 14px;
    font-weight: 800;
    letter-spacing: 0.5px;
    color: {TEXT};
    margin-top: 12px;
}}
#Muted {{ color: {MUTED}; }}
#Warn {{ color: {CORAL}; font-weight: 600; }}
#Accent {{ color: {SKY}; font-weight: 600; }}
#Good {{ color: {EMERALD}; font-weight: 700; }}
#Mono {{
    font-family: "Cascadia Mono", Consolas, monospace;
    font-size: 11.5px;
    color: {MUTED};
}}

/* Cards & panels */
QFrame#Card, QFrame#SourceRow, QFrame#ModCard, QFrame#VaultCard {{
    background-color: {SURFACE};
    border: 1px solid {LINE};
    border-radius: 8px;
}}
QFrame#ComboCard {{
    background-color: #161f2b;
    border: 1px solid {AMBER_DIM};
    border-radius: 8px;
}}
QFrame#HeroBanner {{
    background-color: rgba(63, 185, 80, 0.07);
    border: 1px solid rgba(63, 185, 80, 0.35);
    border-radius: 8px;
}}
QFrame#NextPanel {{
    background-color: rgba(230, 154, 56, 0.08);
    border: 1px solid {AMBER_DIM};
    border-radius: 8px;
}}
QFrame#WarnBox {{
    background-color: rgba(240, 113, 103, 0.08);
    border: 1px solid rgba(240, 113, 103, 0.45);
    border-radius: 8px;
}}
#WarnText {{
    color: {CORAL};
}}
#CardValue {{
    font-size: 19px;
    font-weight: 800;
    color: {TEXT};
}}
#CardValueGood {{
    font-size: 19px;
    font-weight: 800;
    color: {EMERALD};
}}
#CardValueWarn {{
    font-size: 19px;
    font-weight: 800;
    color: {CORAL};
}}
#CardLabel {{
    color: {MUTED};
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.6px;
}}
#CardSub {{
    color: {MUTED};
    font-size: 11.5px;
}}
#ModTitle {{
    font-size: 14px;
    font-weight: 700;
    color: {TEXT};
}}

/* Pills */
#PillAmber, #PillGood, #PillAccent, #PillWarn, #PillMuted {{
    padding: 2px 8px;
    font-size: 10.5px;
    font-weight: 700;
    border-radius: 4px;
    letter-spacing: 0.4px;
}}
#PillAmber {{ color: {AMBER}; background: rgba(230, 154, 56, 0.14); border: 1px solid rgba(230, 154, 56, 0.45); }}
#PillGood {{ color: {EMERALD}; background: rgba(63, 185, 80, 0.14); border: 1px solid rgba(63, 185, 80, 0.45); }}
#PillAccent {{ color: {SKY}; background: rgba(88, 166, 255, 0.14); border: 1px solid rgba(88, 166, 255, 0.45); }}
#PillWarn {{ color: {CORAL}; background: rgba(240, 113, 103, 0.14); border: 1px solid rgba(240, 113, 103, 0.45); }}
#PillMuted {{ color: {MUTED}; background: rgba(139, 152, 169, 0.10); border: 1px solid {LINE}; }}

/* Buttons */
QPushButton#PrimaryBtn {{
    background-color: {AMBER};
    color: #0c1015;
    border: none;
    border-radius: 6px;
    font-weight: 700;
    padding: 7px 14px;
    min-height: 20px;
}}
QPushButton#PrimaryBtn:hover {{ background-color: {AMBER_HOVER}; }}
QPushButton#PrimaryBtn:disabled {{ background-color: {AMBER_DIM}; color: {MUTED}; }}

QPushButton#SkyBtn {{
    background-color: rgba(88, 166, 255, 0.16);
    color: {SKY};
    border: 1px solid rgba(88, 166, 255, 0.45);
    border-radius: 6px;
    font-weight: 700;
    padding: 7px 13px;
    min-height: 20px;
}}
QPushButton#SkyBtn:hover {{ background-color: rgba(88, 166, 255, 0.25); color: {TEXT}; }}

QPushButton#DangerBtn {{
    background-color: rgba(240, 113, 103, 0.12);
    color: {CORAL};
    border: 1px solid rgba(240, 113, 103, 0.45);
    border-radius: 6px;
    font-weight: 700;
    padding: 7px 13px;
    min-height: 20px;
}}
QPushButton#DangerBtn:hover {{ background-color: rgba(240, 113, 103, 0.22); color: {TEXT}; }}

QPushButton#GhostBtn {{
    background: transparent;
    color: {TEXT};
    border: 1px solid {LINE_STRONG};
    border-radius: 6px;
    font-weight: 600;
    padding: 7px 13px;
    min-height: 20px;
}}
QPushButton#GhostBtn:hover {{ border-color: {AMBER}; color: {AMBER}; }}
QPushButton#GhostBtn:disabled {{ color: {LINE_STRONG}; border-color: {LINE}; }}

QLineEdit, QComboBox, QPlainTextEdit#Input {{
    background: {SURFACE};
    border: 1px solid {LINE};
    border-radius: 5px;
    padding: 6px 8px;
}}
QLineEdit:focus, QComboBox:focus {{ border-color: {AMBER}; }}
QComboBox QAbstractItemView {{ background: {SURFACE}; selection-background-color: {ACCENT_DEEP}; }}

QTableWidget {{
    background: {SURFACE};
    border: 1px solid {LINE};
    border-radius: 6px;
    gridline-color: {LINE};
    selection-background-color: rgba(230, 154, 56, 0.18);
}}
QHeaderView::section {{
    background: {BG_ALT};
    color: {MUTED};
    border: none;
    border-bottom: 1px solid {LINE};
    padding: 7px 8px;
    font-weight: 700;
    font-size: 11.5px;
}}

/* Console drawer */
#LogBar {{
    background-color: #090d12;
    border-top: 1px solid {LINE};
}}
QPlainTextEdit#Log {{
    border: none;
    background-color: #080b0f;
    font-family: "Cascadia Mono", Consolas, monospace;
    font-size: 11.5px;
    color: #b4c0cf;
    padding: 6px 12px;
}}

QScrollBar:vertical {{ background: {BG}; width: 9px; }}
QScrollBar::handle:vertical {{ background: {LINE_STRONG}; border-radius: 4px; min-height: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QScrollBar:horizontal {{ background: {BG}; height: 9px; }}
QScrollBar::handle:horizontal {{ background: {LINE_STRONG}; border-radius: 4px; min-width: 28px; }}
"""

