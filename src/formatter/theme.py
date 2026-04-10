"""
Design Theme Module — Serif Editorial System
All layout constants live here. Every renderer must import from this module —
no hardcoded Inches() values in the renderer.
"""

from pptx.util import Pt, Inches
from pptx.dml.color import RGBColor

# ── Slide Canvas ───────────────────────────────────────────────────────────────
SLIDE_WIDTH  = Inches(13.333)
SLIDE_HEIGHT = Inches(7.5)

# ── Fixed 12-Column Grid ───────────────────────────────────────────────────────
# All horizontal positions are derived from these constants.
# Column width = (SLIDE_WIDTH - 2*MARGIN_H) / 12
MARGIN_H     = Inches(0.70)      # left & right slide margin
MARGIN_V_TOP = Inches(0.40)      # top margin (inside header)
MARGIN_V_BOT = Inches(0.35)      # bottom margin (footer zone)

GRID_LEFT    = MARGIN_H                          # 0.70"
GRID_RIGHT   = SLIDE_WIDTH - MARGIN_H            # 12.633"
GRID_W       = GRID_RIGHT - GRID_LEFT            # 11.933" usable width
COL          = GRID_W / 12                       # one grid column ≈ 0.994"

# Derived column helpers
def cols(n):    return COL * n          # n columns wide
def col_x(n):   return GRID_LEFT + COL * n  # x-start at column n (0-indexed)

# ── Header Band ────────────────────────────────────────────────────────────────
HEADER_H          = Inches(1.30)        # height of the top header band
HEADER_LABEL_TOP  = Inches(0.18)        # small-caps section label y-pos
HEADER_TITLE_TOP  = Inches(0.42)        # main slide title y-pos (label present)
HEADER_TITLE_TOP0 = Inches(0.30)        # main slide title y-pos (no label)
HEADER_RULE_Y     = HEADER_H - Pt(2)   # gold rule at base of header

# ── Content Zone ───────────────────────────────────────────────────────────────
CONTENT_TOP  = HEADER_H + Inches(0.18)  # 1.48" — content starts here
CONTENT_LEFT = GRID_LEFT                # 0.70" — aligned to grid
CONTENT_W    = GRID_W                   # 11.933" full usable width
CONTENT_H    = SLIDE_HEIGHT - CONTENT_TOP - Inches(0.50)  # ≈ 5.52"

# ── Footer Zone ────────────────────────────────────────────────────────────────
FOOTER_Y     = SLIDE_HEIGHT - Inches(0.42)  # footer rule y-position
FOOTER_H     = Inches(0.35)

# ── Icon Strip (for icon-label bullet cards) ───────────────────────────────────
CARD_RADIUS  = Inches(0.06)   # consistent rounded corner for all cards
CARD_PAD_H   = Inches(0.18)   # horizontal padding inside cards
CARD_PAD_V   = Inches(0.14)   # vertical padding inside cards

# ── Color Palette ──────────────────────────────────────────────────────────────
class Color:
    BACKGROUND  = RGBColor(0xFA, 0xFA, 0xF8)  # warm ivory canvas
    FOREGROUND  = RGBColor(0x1A, 0x1A, 0x1A)  # rich black
    MUTED       = RGBColor(0xF0, 0xEE, 0xEB)  # muted surface (header bg)
    MUTED_DEEP  = RGBColor(0xE8, 0xE4, 0xDF)  # deeper muted
    MUTED_FG    = RGBColor(0x6B, 0x6B, 0x6B)  # warm gray text
    GOLD        = RGBColor(0xB8, 0x86, 0x0B)  # burnished gold accent
    GOLD_LIGHT  = RGBColor(0xD4, 0xA8, 0x4B)  # lighter gold
    GOLD_SUBTLE = RGBColor(0xF5, 0xEC, 0xD0)  # very faint gold tint
    BORDER      = RGBColor(0xE8, 0xE4, 0xDF)  # warm rule line color
    WHITE       = RGBColor(0xFF, 0xFF, 0xFF)
    ESPRESSO    = RGBColor(0x4A, 0x37, 0x28)  # dark slide bg
    DARK_CARD   = RGBColor(0x5A, 0x47, 0x38)  # card on espresso bg

# ── Typography ─────────────────────────────────────────────────────────────────
class Font:
    DISPLAY = "Georgia"      # serif — all headings and display text
    BODY    = "Calibri"      # sans-serif — bullets, labels, captions
    MONO    = "Courier New"  # small-caps labels

class FontSize:
    HERO       = Pt(44)
    H1         = Pt(34)
    H2         = Pt(26)   # slide title
    H3         = Pt(20)
    SUBHEADING = Pt(17)
    BODY       = Pt(16)
    BULLET     = Pt(16)
    BODY_SM    = Pt(14)
    LABEL      = Pt(10)
    CAPTION    = Pt(9)

# ── Bullet Character ──────────────────────────────────────────────────────────
BULLET_CHAR = "▸"

# Icons for bullet card types (unicode — no external dependency)
SECTION_ICONS = {
    'default':    "◆",
    'challenge':  "⚠",
    'benefit':    "✓",
    'data':       "▣",
    'process':    "→",
    'people':     "◉",
    'tech':       "◈",
    'finance':    "$",
    'time':       "◷",
}
