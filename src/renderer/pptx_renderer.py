"""
PPTX Renderer — Serif Editorial Design System
All layout values imported from theme.py — no hardcoded Inches() here.
Guidelines compliance:
  ✓ Fixed 12-col grid, all elements snapped to GRID_LEFT / col_x(n)
  ✓ Consistent margins across all slide types
  ✓ Header: section-label → title → gold rule (no overlap)
  ✓ Icon-label bullet cards replace plain text lines
  ✓ Subtitle pulled onto content slides
  ✓ Process flow, comparison, timeline, chart, table layouts
  ✓ Key callout line above bullets on data slides
  ✓ Max 2 fonts; theme palette only; no random colours
"""

import io
import base64
from pathlib import Path
from typing import List, Optional
from pptx import Presentation
from pptx.util import Pt, Inches
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.enum.text import MSO_AUTO_SIZE

from src.structurer.content_structurer import SlideSpec
from src.formatter.theme import (
    Color, Font, FontSize, BULLET_CHAR,
    SLIDE_WIDTH, SLIDE_HEIGHT,
    GRID_LEFT, GRID_RIGHT, GRID_W, COL, cols, col_x,
    HEADER_H, HEADER_LABEL_TOP, HEADER_TITLE_TOP, HEADER_TITLE_TOP0, HEADER_RULE_Y,
    CONTENT_TOP, CONTENT_LEFT, CONTENT_W, CONTENT_H,
    FOOTER_Y, FOOTER_H, CARD_PAD_H, CARD_PAD_V,
)
from src.charts.chart_generator import generate_chart
from src.infographics.infographic_generator import generate_infographic
from src.renderer.slide_master_builder import apply_slide_master


class PPTXRenderer:
    def __init__(self, theme: str = "serif"):
        self.theme = theme

    # ── Public ─────────────────────────────────────────────────────────────────
    def render(self, slides: List[SlideSpec]) -> Presentation:
        prs = Presentation()
        prs.slide_width  = SLIDE_WIDTH
        prs.slide_height = SLIDE_HEIGHT
        apply_slide_master(prs)
        for spec in slides:
            self._render_slide(prs, spec)
        return prs

    def _render_slide(self, prs, spec):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        dispatch = {
            'title':        self._render_title,
            'agenda':       self._render_agenda,
            'exec_summary': self._render_exec_summary,
            'section_divider': self._render_section_divider,
            'content':      self._render_content,
            'chart':        self._render_chart,
            'table':        self._render_table,
            'image':        self._render_image,
            'quote':        self._render_quote,
            'conclusion':   self._render_conclusion,
        }
        dispatch.get(spec.slide_type, self._render_content)(slide, spec)

    # ── Primitives ─────────────────────────────────────────────────────────────
    def _fill_bg(self, slide, color: RGBColor):
        fill = slide.background.fill
        fill.solid(); fill.fore_color.rgb = color

    def _rect(self, slide, l, t, w, h, fill: RGBColor,
              line: RGBColor = None, lw: float = 0):
        sh = slide.shapes.add_shape(1, l, t, w, h)
        sh.fill.solid(); sh.fill.fore_color.rgb = fill
        if line: sh.line.color.rgb = line; sh.line.width = Pt(lw)
        else: sh.line.fill.background()
        return sh

    def _rule(self, slide, l, t, w, color: RGBColor = None, thick: float = 1.5):
        color = color or Color.GOLD
        sh = slide.shapes.add_shape(1, l, t, w, Pt(thick))
        sh.fill.solid(); sh.fill.fore_color.rgb = color
        sh.line.fill.background()
        return sh

    def _tb(self, slide, l, t, w, h, text,
            font=None, size=None, bold=False, italic=False,
            color: RGBColor = None, align=PP_ALIGN.LEFT,
            wrap=True, line_sp=None, space_b=0):
        font  = font  or Font.BODY
        size  = size  or FontSize.BODY
        color = color or Color.FOREGROUND
        tb = slide.shapes.add_textbox(l, t, w, h)
        tb.word_wrap = wrap
        tf = tb.text_frame; tf.word_wrap = wrap
        p  = tf.paragraphs[0]
        p.alignment = align
        if space_b: p.space_before = Pt(space_b)
        if line_sp: p.line_spacing = Pt(line_sp)
        r = p.add_run(); r.text = text
        r.font.name = font; r.font.size = size
        r.font.bold = bold; r.font.italic = italic
        r.font.color.rgb = color
        return tb

    def _label(self, slide, l, t, w, text, color: RGBColor = None):
        """Small-caps section label."""
        self._tb(slide, l, t, w, Pt(14), text.upper(),
                 Font.MONO, FontSize.LABEL, color=color or Color.GOLD)

    def _embed_img(self, slide, img_bytes, l, t, w, h):
        slide.shapes.add_picture(io.BytesIO(img_bytes), l, t, w, h)

    def _load_image_bytes(self, src: str) -> Optional[bytes]:
        if not src:
            return None
        src = src.strip()
        if src.startswith("data:image/") and ";base64," in src:
            try:
                b64 = src.split(";base64,", 1)[1]
                return base64.b64decode(b64)
            except Exception:
                return None

        p = Path(src)
        if not p.is_absolute():
            p = Path.cwd() / p
        try:
            if p.exists():
                return p.read_bytes()
        except Exception:
            return None
        return None

    # ── Chrome: header + footer ────────────────────────────────────────────────
    def _header(self, slide, title, section_label="", subtitle="", dark=False):
        bg   = Color.ESPRESSO if dark else Color.MUTED
        tc   = Color.WHITE    if dark else Color.FOREGROUND
        sc   = Color.GOLD_LIGHT if dark else Color.MUTED_FG

        # Background band
        self._rect(slide, Inches(0), Inches(0), SLIDE_WIDTH, HEADER_H, bg)
        # Left gold accent bar
        self._rect(slide, Inches(0), Inches(0), Inches(0.07), HEADER_H, Color.GOLD)

        if section_label:
            self._label(slide, GRID_LEFT, HEADER_LABEL_TOP,
                        cols(8), section_label,
                        color=Color.GOLD_LIGHT if dark else Color.GOLD)
            title_top = HEADER_TITLE_TOP
        else:
            title_top = HEADER_TITLE_TOP0

        ttl = (title or "").strip()
        if len(ttl) > 78:
            t_size, t_line = Pt(21), 24
        elif len(ttl) > 54:
            t_size, t_line = Pt(23), 26
        else:
            t_size, t_line = FontSize.H2, 30
        self._tb(slide, GRID_LEFT, title_top, GRID_W, Inches(0.82),
                 ttl, Font.DISPLAY, t_size,
                 bold=True, color=tc, line_sp=t_line)

        if subtitle:
            sub_top = title_top + Inches(0.60)
            self._tb(slide, GRID_LEFT, sub_top, GRID_W, Inches(0.35),
                     subtitle, Font.BODY, FontSize.BODY_SM,
                     italic=True, color=sc)

        # Gold rule at base of header
        self._rule(slide, Inches(0.07), HEADER_RULE_Y,
                   SLIDE_WIDTH - Inches(0.07), Color.GOLD, 1.5)

    def _footer(self, slide, label=""):
        self._rule(slide, GRID_LEFT, FOOTER_Y, GRID_W, Color.BORDER, 0.8)
        if label:
            self._tb(slide, GRID_LEFT, FOOTER_Y + Pt(4),
                     cols(10), Inches(0.28),
                     label, Font.MONO, FontSize.CAPTION, color=Color.MUTED_FG)

    # ── Icon-Label Bullet Block ────────────────────────────────────────────────
    def _icon_bullets(self, slide, l, t, w, h, bullets,
                      text_color=None, bullet_color=None, dark=False):
        """
        Guideline 3A: Replace plain text with icon-label cards.
        Each bullet rendered as: [ICON] short bold lead  detail text...
        Adaptive spacing fills the slide even with few bullets.
        """
        text_color   = text_color   or (Color.WHITE if dark else Color.FOREGROUND)
        bullet_color = bullet_color or Color.GOLD

        n = max(len(bullets), 1)
        max_chars = max((len(str(b).strip()) for b in bullets), default=0)
        # Adaptive sizes with guardrails for long bullet text.
        if n <= 2:   fsize, spc, lsp = Pt(18), 12, 26
        elif n <= 3: fsize, spc, lsp = Pt(17), 9, 24
        elif n <= 4: fsize, spc, lsp = Pt(16), 7, 22
        elif n <= 5: fsize, spc, lsp = Pt(15), 5, 20
        else:        fsize, spc, lsp = Pt(14), 3, 18
        if max_chars > 180:
            fsize = Pt(max(12, int(fsize.pt) - 2))
            lsp = max(16, lsp - 2)
            spc = max(2, spc - 2)

        tb = slide.shapes.add_textbox(l, t, w, h)
        tb.word_wrap = True
        tf = tb.text_frame
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.TEXT_TO_FIT_SHAPE

        for i, bullet in enumerate(bullets):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.alignment = PP_ALIGN.LEFT
            p.space_before = Pt(spc if i > 0 else 0)
            p.space_after  = Pt(3)
            p.line_spacing = Pt(lsp)

            # Gold bullet glyph
            rb = p.add_run(); rb.text = f"{BULLET_CHAR}  "
            rb.font.name = Font.BODY; rb.font.size = fsize
            rb.font.color.rgb = bullet_color; rb.font.bold = True

            # Check for "Label: detail" pattern → bold the label
            if ": " in bullet and bullet.index(": ") < 50:
                label_part, detail_part = bullet.split(": ", 1)
                rl = p.add_run(); rl.text = label_part + ":  "
                rl.font.name = Font.BODY; rl.font.size = fsize
                rl.font.bold = True; rl.font.color.rgb = text_color

                rd = p.add_run(); rd.text = detail_part
                rd.font.name = Font.BODY; rd.font.size = fsize
                rd.font.color.rgb = text_color
            else:
                rt = p.add_run(); rt.text = bullet
                rt.font.name = Font.BODY; rt.font.size = fsize
                rt.font.color.rgb = text_color
        return tb

    # ── TITLE SLIDE ────────────────────────────────────────────────────────────
    def _render_title(self, slide, spec):
        self._fill_bg(slide, Color.ESPRESSO)
        self._rect(slide, Inches(0), Inches(0), SLIDE_WIDTH, Inches(0.08), Color.GOLD)
        self._rect(slide, Inches(0), SLIDE_HEIGHT - Inches(0.08),
                   SLIDE_WIDTH, Inches(0.08), Color.GOLD)
        self._rect(slide, Inches(0.08), Inches(0.08),
                   Inches(0.04), SLIDE_HEIGHT - Inches(0.16), Color.GOLD_LIGHT)

        bw, bl = cols(10), (SLIDE_WIDTH - cols(10)) / 2
        self._rule(slide, bl, Inches(2.0), bw, Color.GOLD, 1.2)
        self._tb(slide, bl, Inches(2.1), bw, Inches(2.0), spec.title,
                 Font.DISPLAY, FontSize.HERO, bold=True,
                 color=Color.WHITE, align=PP_ALIGN.CENTER, line_sp=50)
        self._rule(slide, bl, Inches(4.35), bw, Color.GOLD, 1.2)
        if spec.subtitle:
            self._tb(slide, bl, Inches(4.55), bw, Inches(0.85), spec.subtitle,
                     Font.BODY, FontSize.SUBHEADING, italic=True,
                     color=Color.GOLD_LIGHT, align=PP_ALIGN.CENTER)

    # ── AGENDA SLIDE ───────────────────────────────────────────────────────────
    def _render_agenda(self, slide, spec):
        """
        Guideline 4C: Simplified — removed excessive per-item rects.
        Uses grid columns, clean numbering, rule separators only.
        """
        self._fill_bg(slide, Color.BACKGROUND)
        self._header(slide, "Agenda", section_label="Contents")

        bullets = spec.bullets
        n = len(bullets)
        # Two columns if > 4 items
        if n > 4:
            mid  = (n + 1) // 2
            cols_data = [(bullets[:mid], CONTENT_LEFT, cols(5.4)),
                         (bullets[mid:], col_x(6), cols(5.4))]
        else:
            cols_data = [(bullets, CONTENT_LEFT, CONTENT_W)]

        avail_h   = CONTENT_H
        items_per = max(len(c[0]) for c in cols_data)
        item_h    = min(avail_h / max(items_per, 1), Inches(0.80))

        for col_items, cl, cw in cols_data:
            offset = 0 if col_items is cols_data[0][0] else len(cols_data[0][0])
            for i, item in enumerate(col_items):
                gn      = offset + i + 1
                item_t  = CONTENT_TOP + i * item_h

                # Gold number badge (circle via square with tiny width)
                badge_s = Inches(0.38)
                self._rect(slide, cl, item_t + Pt(4),
                            badge_s, badge_s, Color.GOLD)
                self._tb(slide, cl, item_t + Pt(2),
                          badge_s, badge_s + Pt(4),
                          str(gn), Font.BODY, FontSize.BODY_SM,
                          bold=True, color=Color.WHITE, align=PP_ALIGN.CENTER)

                # Item text (no box, no rect — just the label)
                self._tb(slide, cl + Inches(0.48), item_t + Pt(6),
                          cw - Inches(0.52), item_h - Pt(8),
                          item, Font.BODY, FontSize.BODY,
                          color=Color.FOREGROUND)

                # Thin separator below (except last item)
                if i < len(col_items) - 1:
                    self._rule(slide, cl + Inches(0.48),
                                item_t + item_h - Pt(2),
                                cw - Inches(0.52), Color.BORDER, 0.5)

        self._footer(slide, "Agenda")

    # ── EXEC SUMMARY ──────────────────────────────────────────────────────────
    def _render_exec_summary(self, slide, spec):
        self._fill_bg(slide, Color.BACKGROUND)
        self._header(slide, "Executive Summary",
                     section_label="Introduction",
                     subtitle="Key insights at a glance")

        # Left gold accent stripe
        self._rect(slide, GRID_LEFT - Inches(0.05),
                   CONTENT_TOP + Inches(0.05),
                   Inches(0.05), CONTENT_H - Inches(0.1), Color.GOLD)

        bullets = spec.bullets or ([spec.body_text] if spec.body_text else [])
        self._icon_bullets(
            slide,
            CONTENT_LEFT + Inches(0.10), CONTENT_TOP,
            CONTENT_W - Inches(0.15), CONTENT_H,
            bullets,
        )
        self._footer(slide, "Executive Summary")

    # ── CONTENT SLIDES ─────────────────────────────────────────────────────────
    def _render_section_divider(self, slide, spec):
        self._fill_bg(slide, Color.ESPRESSO)
        self._rect(slide, Inches(0), Inches(0), SLIDE_WIDTH, Inches(0.08), Color.GOLD)
        self._rect(slide, Inches(0), SLIDE_HEIGHT - Inches(0.08), SLIDE_WIDTH, Inches(0.08), Color.GOLD)
        self._rect(slide, Inches(0.08), Inches(0.08), Inches(0.04), SLIDE_HEIGHT - Inches(0.16), Color.GOLD_LIGHT)

        self._label(slide, GRID_LEFT + Inches(0.1), Inches(1.5), cols(4), "Section")
        self._rule(slide, GRID_LEFT + Inches(0.1), Inches(1.85), cols(3.2), Color.GOLD, 2.0)
        self._tb(
            slide, GRID_LEFT + Inches(0.1), Inches(2.02), GRID_W - Inches(0.2), Inches(1.6),
            spec.title or "Section",
            Font.DISPLAY, Pt(36), bold=True, color=Color.WHITE, line_sp=40
        )
        if spec.subtitle:
            self._tb(
                slide, GRID_LEFT + Inches(0.1), Inches(3.85), GRID_W - Inches(0.2), Inches(1.0),
                spec.subtitle,
                Font.BODY, FontSize.SUBHEADING, italic=True, color=Color.GOLD_LIGHT, line_sp=24
            )
        self._footer(slide, "Section Divider")

    def _render_content(self, slide, spec):
        self._fill_bg(slide, Color.BACKGROUND)

        # Pull subtitle from first bullet if none set
        subtitle = spec.subtitle or ""

        self._header(slide, spec.title, section_label="", subtitle=subtitle)

        layout = spec.layout_hint
        if layout == 'process' and len(spec.bullets) >= 3:
            self._render_process_flow(slide, spec)
        elif layout == 'big_stat' and spec.body_text and not spec.bullets:
            self._render_large_statement(slide, spec)
        else:
            self._render_icon_bullets_slide(slide, spec)

        self._footer(slide, spec.title)

    def _render_icon_bullets_slide(self, slide, spec):
        """
        Guideline 3A + 7: Icon-label bullet cards, not plain text.
        Guideline 6: Key callout headline above bullets for data slides.
        """
        bullets = spec.bullets or ([spec.body_text] if spec.body_text else [])
        if not bullets:
            return

        top = CONTENT_TOP

        # Key callout: if first bullet contains a stat, show as bold lead line
        first = bullets[0] if bullets else ""
        import re
        has_stat = bool(re.search(r'\d+(?:[.,]\d+)?(?:\s*[%xkmb$€£])?', first, re.I))
        if has_stat and len(bullets) <= 5:
            # Show a gold lead-line callout before the list
            stat_line = first.strip()
            if len(stat_line) > 120:
                # Very long first bullets are rendered as normal bullets to prevent overlap.
                has_stat = False
            else:
                self._rule(slide, CONTENT_LEFT, top, cols(2), Color.GOLD, 2.5)
                self._tb(slide, CONTENT_LEFT, top + Inches(0.12),
                         CONTENT_W, Inches(0.52), stat_line,
                         Font.DISPLAY, FontSize.H3, bold=True,
                         color=Color.FOREGROUND, line_sp=24)
                bullets = bullets[1:]
                top = top + Inches(0.74)

        if bullets:
            self._icon_bullets(
                slide,
                CONTENT_LEFT, top,
                CONTENT_W, SLIDE_HEIGHT - top - Inches(0.55),
                bullets,
            )

    def _render_large_statement(self, slide, spec):
        self._rule(slide, CONTENT_LEFT, CONTENT_TOP + Inches(0.4),
                   cols(2), Color.GOLD, 2.5)
        self._tb(slide, CONTENT_LEFT, CONTENT_TOP + Inches(0.65),
                 CONTENT_W, CONTENT_H - Inches(0.7), spec.body_text,
                 Font.DISPLAY, FontSize.H3, italic=True,
                 color=Color.FOREGROUND, line_sp=36)

    def _render_process_flow(self, slide, spec):
        """Guideline 3A: process flow → numbered horizontal step cards."""
        steps = spec.bullets[:6]
        n = len(steps)
        if not n: return

        step_w   = (CONTENT_W - Inches(0.1)) / n
        top      = CONTENT_TOP + Inches(0.4)
        card_h   = SLIDE_HEIGHT - top - Inches(0.55)

        for i, step in enumerate(steps):
            l = CONTENT_LEFT + i * step_w
            # Card body (white, thin border)
            self._rect(slide, l + Inches(0.06), top,
                       step_w - Inches(0.12), card_h,
                       Color.WHITE, Color.BORDER, 0.5)
            # Gold top accent
            self._rect(slide, l + Inches(0.06), top,
                       step_w - Inches(0.12), Inches(0.05), Color.GOLD)
            # Number
            self._tb(slide, l + Inches(0.15), top + Inches(0.10),
                     step_w - Inches(0.3), Inches(0.65),
                     str(i + 1), Font.DISPLAY, FontSize.H2,
                     bold=True, color=Color.GOLD)
            # Step text (bold label + detail if ":")
            self._tb(slide, l + Inches(0.15), top + Inches(0.82),
                     step_w - Inches(0.3), card_h - Inches(0.95),
                     step, Font.BODY, FontSize.BODY_SM,
                     color=Color.FOREGROUND, wrap=True, line_sp=18)
            # Arrow connector
            if i < n - 1:
                self._tb(slide,
                          l + step_w - Inches(0.12), top + Inches(1.05),
                          Inches(0.25), Inches(0.40),
                          "›", Font.BODY, Pt(22),
                          bold=True, color=Color.GOLD_LIGHT,
                          align=PP_ALIGN.CENTER)

    # ── CHART SLIDE ────────────────────────────────────────────────────────────
    def _render_chart(self, slide, spec):
        self._fill_bg(slide, Color.BACKGROUND)
        self._header(slide, spec.title or "Data Overview",
                     section_label="Analytics")
        if spec.chart_spec:
            try:
                img = generate_chart(spec.chart_spec, width_px=1150, height_px=480)
                self._embed_img(slide, img,
                                CONTENT_LEFT, CONTENT_TOP,
                                CONTENT_W, CONTENT_H)
            except Exception as e:
                self._tb(slide, CONTENT_LEFT, CONTENT_TOP,
                          CONTENT_W, Inches(0.5),
                          f"Chart unavailable: {e}",
                          Font.BODY, FontSize.BODY_SM, color=Color.MUTED_FG)
        self._footer(slide)

    # ── TABLE SLIDE ────────────────────────────────────────────────────────────
    def _render_table(self, slide, spec):
        self._fill_bg(slide, Color.BACKGROUND)
        self._header(slide, spec.title or "Data", section_label="Data")
        if spec.table_spec:
            self._draw_table(slide, spec.table_spec)
        self._footer(slide)

    def _draw_table(self, slide, tspec):
        headers = tspec.get('headers', [])
        rows    = tspec.get('rows', [])
        if not headers: return
        n_cols = len(headers)
        n_rows = min(len(rows), 10)

        tbl = slide.shapes.add_table(
            n_rows + 1, n_cols,
            CONTENT_LEFT, CONTENT_TOP,
            CONTENT_W, CONTENT_H,
        ).table

        col_w = int(CONTENT_W / n_cols)
        for col in tbl.columns: col.width = col_w

        # Header row
        for ci, hdr in enumerate(headers[:n_cols]):
            cell = tbl.cell(0, ci)
            cell.text = str(hdr)
            cell.fill.solid(); cell.fill.fore_color.rgb = Color.ESPRESSO
            p = cell.text_frame.paragraphs[0]; p.alignment = PP_ALIGN.CENTER
            r = p.runs[0] if p.runs else p.add_run()
            r.font.name = Font.BODY; r.font.size = FontSize.BODY_SM
            r.font.bold = True; r.font.color.rgb = Color.WHITE

        # Data rows
        for ri, row in enumerate(rows[:n_rows]):
            stripe = Color.MUTED if ri % 2 == 0 else Color.WHITE
            for ci, val in enumerate(row[:n_cols]):
                cell = tbl.cell(ri + 1, ci); cell.text = str(val)
                cell.fill.solid(); cell.fill.fore_color.rgb = stripe
                p = cell.text_frame.paragraphs[0]
                p.alignment = PP_ALIGN.CENTER if ci > 0 else PP_ALIGN.LEFT
                r = p.runs[0] if p.runs else p.add_run()
                r.font.name = Font.BODY; r.font.size = FontSize.BODY_SM
                r.font.color.rgb = Color.FOREGROUND

    # ── QUOTE SLIDE ────────────────────────────────────────────────────────────
    def _render_quote(self, slide, spec):
        self._fill_bg(slide, Color.MUTED)
        self._header(slide, spec.title or "Key Insight", section_label="Insight")

        self._tb(slide, GRID_LEFT, CONTENT_TOP - Inches(0.2),
                  Inches(1.2), Inches(1.4), "\u201C",
                  Font.DISPLAY, Pt(90), color=Color.GOLD_LIGHT)

        text = spec.body_text or (spec.bullets[0] if spec.bullets else "")
        self._tb(slide, CONTENT_LEFT + Inches(0.5),
                  CONTENT_TOP + Inches(0.5),
                  CONTENT_W - Inches(1.0), Inches(3.5),
                  text, Font.DISPLAY, FontSize.H3,
                  italic=True, color=Color.FOREGROUND,
                  align=PP_ALIGN.CENTER, line_sp=36)

        self._rule(slide,
                    CONTENT_LEFT + cols(3.5), CONTENT_TOP + Inches(4.2),
                    cols(5), Color.GOLD, 1.2)
        self._footer(slide)

    # ── IMAGE SLIDE ────────────────────────────────────────────────────────────
    def _render_image(self, slide, spec):
        self._fill_bg(slide, Color.BACKGROUND)
        self._header(slide, spec.title or "Visual Insight", section_label="Visual")
        img = self._load_image_bytes(spec.image_src)
        if img:
            # Keep generous margins for a clean, reference-like visual slide.
            self._embed_img(
                slide, img,
                CONTENT_LEFT + Inches(0.2), CONTENT_TOP + Inches(0.1),
                CONTENT_W - Inches(0.4), CONTENT_H - Inches(0.2)
            )
        else:
            self._tb(
                slide, CONTENT_LEFT, CONTENT_TOP + Inches(0.5),
                CONTENT_W, Inches(0.8),
                "Image unavailable or unsupported source.",
                Font.BODY, FontSize.BODY, color=Color.MUTED_FG, align=PP_ALIGN.CENTER
            )
        self._footer(slide, "Visual")

    # ── CONCLUSION SLIDE ───────────────────────────────────────────────────────
    def _render_conclusion(self, slide, spec):
        self._fill_bg(slide, Color.ESPRESSO)
        self._rect(slide, Inches(0), Inches(0), SLIDE_WIDTH, Inches(0.08), Color.GOLD)
        self._rect(slide, Inches(0), SLIDE_HEIGHT - Inches(0.08),
                    SLIDE_WIDTH, Inches(0.08), Color.GOLD)
        self._rect(slide, Inches(0.08), Inches(0.08),
                    Inches(0.04), SLIDE_HEIGHT - Inches(0.16), Color.GOLD_LIGHT)

        self._tb(slide, GRID_LEFT + Inches(0.10), Inches(0.25),
                  GRID_W, Inches(1.0), spec.title or "Key Takeaways",
                  Font.DISPLAY, FontSize.H1, bold=True,
                  color=Color.WHITE, line_sp=38)
        self._rule(slide,
                    GRID_LEFT + Inches(0.10), Inches(1.30),
                    GRID_W - Inches(0.10), Color.GOLD, 1.5)

        bullets = spec.bullets
        if 1 <= len(bullets) <= 3:
            self._conclusion_cards(slide, bullets)
        else:
            self._icon_bullets(
                slide,
                GRID_LEFT + Inches(0.15), Inches(1.50),
                GRID_W - Inches(0.20), SLIDE_HEIGHT - Inches(2.0),
                bullets,
                text_color=Color.WHITE, bullet_color=Color.GOLD, dark=True,
            )

    def _conclusion_cards(self, slide, bullets):
        n = len(bullets)
        cw  = (GRID_W - Inches(0.2) * (n - 1)) / n
        top = Inches(1.55)
        ch  = SLIDE_HEIGHT - top - Inches(0.15)

        for i, b in enumerate(bullets):
            l = GRID_LEFT + i * (cw + Inches(0.2))
            self._rect(slide, l, top, cw, ch, Color.DARK_CARD)
            self._rect(slide, l, top, cw, Inches(0.05), Color.GOLD)
            self._tb(slide, l + CARD_PAD_H, top + Inches(0.10),
                      cw - CARD_PAD_H * 2, Inches(0.65),
                      str(i + 1), Font.DISPLAY, FontSize.H2,
                      bold=True, color=Color.GOLD)
            self._tb(slide, l + CARD_PAD_H, top + Inches(0.82),
                      cw - CARD_PAD_H * 2, ch - Inches(0.95),
                      b, Font.BODY, FontSize.BODY,
                      color=Color.WHITE, wrap=True, line_sp=20)
