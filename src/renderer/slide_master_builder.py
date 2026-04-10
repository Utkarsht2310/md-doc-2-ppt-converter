"""
Slide Master Builder Module
Programmatically builds a slide master into the presentation applying:
- Editorial Serif design language (warm ivory, gold accents, serif headings)
- Custom slide layouts for different content types
- Consistent fonts, colors, and spacing across all slides
"""

from pptx import Presentation
from pptx.util import Pt, Inches, Emu
from pptx.dml.color import RGBColor
from pptx.oxml.ns import qn, nsmap
from pptx.oxml import parse_xml
from lxml import etree
import copy

from src.formatter.theme import Color, Font, FontSize, SLIDE_WIDTH, SLIDE_HEIGHT


def apply_slide_master(prs: Presentation) -> Presentation:
    """
    Apply editorial design system to the presentation's slide master.
    Modifies fonts, colors, and theme settings at the master level so all slides inherit them.
    """
    _set_theme_colors(prs)
    _set_master_fonts(prs)
    _set_master_background(prs)
    return prs


def _set_theme_colors(prs: Presentation):
    """Inject warm editorial color palette into the theme XML."""
    slide_master = prs.slide_master
    theme_elem = slide_master.element.find('.//' + qn('a:theme'))
    if theme_elem is None:
        return

    # Find or create the color scheme
    fmt_scheme = theme_elem.find('.//' + qn('a:fmtScheme'))
    clr_scheme = theme_elem.find('.//' + qn('a:clrScheme'))

    if clr_scheme is None:
        return

    # Map our palette to theme color slots
    COLOR_MAP = {
        'dk1': '1A1A1A',   # Dark 1 → Rich Black (text)
        'lt1': 'FAFAF8',   # Light 1 → Ivory (background)
        'dk2': '4A3728',   # Dark 2 → Espresso
        'lt2': 'F5F3F0',   # Light 2 → Muted surface
        'accent1': 'B8860B',  # Accent 1 → Burnished Gold
        'accent2': 'D4A84B',  # Accent 2 → Light Gold
        'accent3': '8B6914',  # Accent 3 → Dark Gold
        'accent4': '6B5B2E',  # Accent 4 → Bronze
        'accent5': 'E8E4DF',  # Accent 5 → Border
        'accent6': '6B6B6B',  # Accent 6 → Warm Gray
        'hlink':   'B8860B',  # Hyperlink → Gold
        'folHlink':'8B6914',  # Followed hyperlink → Dark Gold
    }

    for slot_name, hex_val in COLOR_MAP.items():
        slot = clr_scheme.find(qn(f'a:{slot_name}'))
        if slot is not None:
            # Clear and set srgbClr
            for child in list(slot):
                slot.remove(child)
            srgb = etree.SubElement(slot, qn('a:srgbClr'))
            srgb.set('val', hex_val)


def _set_master_fonts(prs: Presentation):
    """Set the major/minor font pair at the slide master level."""
    slide_master = prs.slide_master
    theme_elem = slide_master.element.find('.//' + qn('a:theme'))
    if theme_elem is None:
        return

    font_scheme = theme_elem.find('.//' + qn('a:fontScheme'))
    if font_scheme is None:
        return

    # Major font (headings) → Georgia (serif)
    major_font = font_scheme.find(qn('a:majorFont'))
    if major_font is not None:
        latin = major_font.find(qn('a:latin'))
        if latin is not None:
            latin.set('typeface', 'Georgia')
        else:
            latin = etree.SubElement(major_font, qn('a:latin'))
            latin.set('typeface', 'Georgia')

    # Minor font (body) → Calibri (clean sans-serif)
    minor_font = font_scheme.find(qn('a:minorFont'))
    if minor_font is not None:
        latin = minor_font.find(qn('a:latin'))
        if latin is not None:
            latin.set('typeface', 'Calibri')
        else:
            latin = etree.SubElement(minor_font, qn('a:latin'))
            latin.set('typeface', 'Calibri')


def _set_master_background(prs: Presentation):
    """Set the slide master background to warm ivory."""
    slide_master = prs.slide_master
    bg = slide_master.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = Color.BACKGROUND
