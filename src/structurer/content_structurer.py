"""
Content Structurer Module
Converts a ParsedDocument into a structured slide plan (list of SlideSpec dicts).
Responsible for deciding slide count, layout types, content distribution, and
generating chart/infographic specs from numerical/tabular data.
"""

import re
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional
from src.parser.md_parser import ParsedDocument, MDBlock, MDTable, MDList


@dataclass
class SlideSpec:
    """Specification for a single slide."""
    slide_type: str           # title, agenda, exec_summary, section_divider, content, chart, table, image, quote, conclusion
    title: str = ""
    subtitle: str = ""
    bullets: List[str] = field(default_factory=list)
    body_text: str = ""
    chart_spec: Optional[Dict] = None
    table_spec: Optional[Dict] = None
    infographic_spec: Optional[Dict] = None
    image_src: str = ""
    layout_hint: str = "default"  # default, two_column, image_left, big_stat, process


class ContentStructurer:
    """
    Takes a ParsedDocument and produces a list of SlideSpec objects (10-15 slides).
    Applies intelligent content distribution to avoid walls of text.
    """

    MIN_SLIDES = 10
    MAX_SLIDES = 15

    def __init__(self, target_slides: Optional[int] = None):
        self.target_slides = target_slides  # If None, auto-determine

    # ── Public API ─────────────────────────────────────────────────────────────

    def structure(self, doc: ParsedDocument) -> List[SlideSpec]:
        slides = []

        # 1. Title slide
        slides.append(SlideSpec(
            slide_type='title',
            title=doc.title,
            subtitle=doc.subtitle or self._generate_subtitle(doc),
        ))

        # 2. Agenda slide (if enough sections)
        agenda_items = self._build_agenda(doc)
        if len(agenda_items) >= 3:
            slides.append(SlideSpec(
                slide_type='agenda',
                title='Agenda',
                bullets=agenda_items,
            ))

        # 3. Executive Summary
        exec_summary = self._build_exec_summary(doc)
        if exec_summary:
            slides.append(SlideSpec(
                slide_type='exec_summary',
                title='Executive Summary',
                bullets=exec_summary,
                layout_hint='default',
            ))

        # 4. Section-wise content slides
        content_slides = self._build_content_slides(doc)
        slides.extend(content_slides)

        # 5. Chart slides from numeric data
        chart_slides = self._build_chart_slides(doc)
        slides.extend(chart_slides)

        # 6. Image slides from markdown visuals (including data:image)
        image_slides = self._build_image_slides(doc)
        slides.extend(image_slides)

        # 7. Conclusion / Key Takeaways
        conclusion = self._build_conclusion(doc)
        if conclusion:
            slides.append(conclusion)

        # 8. Fit into [10, 15] range
        slides = self._fit_slide_count(slides, doc)
        return slides

    # ── Step Builders ──────────────────────────────────────────────────────────

    def _generate_subtitle(self, doc: ParsedDocument) -> str:
        # Pick a short paragraph if available
        for block in doc.all_blocks[:10]:
            if block.kind == 'paragraph' and 20 < len(block.text) < 150:
                return block.text
        return ""

    def _build_agenda(self, doc: ParsedDocument) -> List[str]:
        items = []
        for sec in doc.sections:
            heading = sec['heading']
            if heading.lower() not in ('introduction', 'overview', 'abstract'):
                items.append(heading)
        return items[:8]

    def _build_exec_summary(self, doc: ParsedDocument) -> List[str]:
        """Extract up to 6 high-level bullet points for the Executive Summary slide.
        Prefers list items over paragraph sentences for scannability."""
        bullets = []

        # Look for an explicit executive summary / overview / introduction section
        EXEC_KW = ('summary', 'overview', 'abstract', 'introduction', 'executive')
        for sec in doc.sections:
            if any(kw in sec['heading'].lower() for kw in EXEC_KW):
                # Collect list items first (higher quality bullets)
                for block in sec['blocks']:
                    if block.kind == 'list':
                        bullets.extend(block.content.items)
                # Then paragraph sentences as fallback
                if not bullets:
                    for block in sec['blocks']:
                        if block.kind == 'paragraph':
                            sentences = re.split(r'(?<=[.!?])\s+', block.text)
                            bullets.extend([s.strip() for s in sentences if len(s.strip()) > 20])
                if bullets:
                    break

        # Fallback: grab first impactful sentence from each major section
        if not bullets:
            for sec in doc.sections[:6]:
                for block in sec['blocks']:
                    if block.kind == 'list' and block.content.items:
                        bullets.append(block.content.items[0][:110])
                        break
                    elif block.kind == 'paragraph' and len(block.text) > 30:
                        sentence = re.split(r'(?<=[.!?])\s+', block.text)[0]
                        bullets.append(sentence[:110])
                        break

        return self._trim_bullets(bullets, max_items=6, max_len=110)

    def _build_content_slides(self, doc: ParsedDocument) -> List[SlideSpec]:
        slides = []
        MAX_PER_SLIDE = 6

        for sec in doc.sections:
            heading = sec['heading']
            blocks = sec['blocks']

            if not blocks:
                continue

            # Skip sections absorbed into exec summary or conclusion
            SKIP_KW = (
                'summary', 'overview', 'abstract', 'executive',
                'conclusion', 'takeaway', 'key finding', 'next step', 'recommendation',
                'table of contents', 'references', 'source documentation'
            )
            if any(kw in heading.lower() for kw in SKIP_KW):
                continue

            # Premium narrative pacing: insert section divider for major sections.
            if sec.get('level', 2) <= 2 and len(heading.strip()) > 3:
                slides.append(SlideSpec(
                    slide_type='section_divider',
                    title=heading.strip(),
                    subtitle=self._section_divider_subtitle(blocks),
                ))

            tables       = [b for b in blocks if b.kind == 'table']
            lists_blocks = [b for b in blocks if b.kind == 'list']
            paras        = [b for b in blocks if b.kind == 'paragraph']
            quotes       = [b for b in blocks if b.kind == 'quote']

            # Skip H1 section if it only has 1 bullet — it's the intro already on title slide
            bullets = self._extract_bullets_all(paras, lists_blocks, all_blocks=blocks)
            body    = self._extract_body(paras)

            # Drop very thin intro sections (1 bullet, shallow content = already on title)
            if len(bullets) == 1 and not tables and not lists_blocks:
                # Only skip if heading matches the document title (H1)
                if sec.get('level', 2) == 1 or heading == doc.title if hasattr(doc, 'title') else False:
                    continue

            if bullets:
                chunks = self._chunk_bullets_for_slide(bullets, max_items=MAX_PER_SLIDE, max_chars=500)
                for idx, chunk in enumerate(chunks):
                    title = heading if len(chunks) == 1 else f"{heading} ({idx + 1}/{len(chunks)})"
                    layout = self._pick_layout(chunk, body, lists_blocks)
                    slides.append(SlideSpec(
                        slide_type='content',
                        title=title,
                        bullets=self._trim_bullets(chunk, max_items=MAX_PER_SLIDE, max_len=140),
                        body_text='',
                        layout_hint=layout,
                        infographic_spec=None,  # never overlay image when bullets present
                    ))
            elif body:
                # Convert paragraphs to sentence bullets
                sent_bullets = self._para_to_bullets(paras)
                if sent_bullets:
                    chunks = self._chunk_bullets_for_slide(sent_bullets, max_items=MAX_PER_SLIDE, max_chars=500)
                    for idx, chunk in enumerate(chunks):
                        title = heading if len(chunks) == 1 else f"{heading} ({idx + 1}/{len(chunks)})"
                        slides.append(SlideSpec(
                            slide_type='content',
                            title=title,
                            bullets=chunk,
                            body_text='',
                            layout_hint='default',
                            infographic_spec=None,
                        ))
                else:
                    slides.append(SlideSpec(
                        slide_type='content',
                        title=heading,
                        bullets=[],
                        body_text=body[:300],
                        layout_hint='big_stat',
                        infographic_spec=None,
                    ))

            # Table slides
            for table_block in tables:
                tspec = self._build_table_spec(table_block.content)
                slides.append(SlideSpec(
                    slide_type='table',
                    title=f"{heading} — Data",
                    table_spec=tspec,
                    layout_hint='default',
                ))

            # Quote slides (max 1 per section)
            for quote in quotes[:1]:
                if len(quote.text) > 40:
                    slides.append(SlideSpec(
                        slide_type='quote',
                        title='Key Insight',
                        body_text=quote.text,
                        layout_hint='big_stat',
                    ))

        return slides

    def _build_image_slides(self, doc: ParsedDocument) -> List[SlideSpec]:
        slides = []
        image_blocks = [b for b in doc.all_blocks if b.kind == 'image' and b.meta.get('src')]
        if not image_blocks:
            return slides

        # Keep visuals concise for polished decks.
        for idx, block in enumerate(image_blocks[:3]):
            alt = (block.text or "").strip()
            title = alt if alt else f"Visual Insight {idx + 1}"
            src = block.meta.get('src', '').strip()
            if not src:
                continue
            slides.append(SlideSpec(
                slide_type='image',
                title=title[:80],
                image_src=src,
                layout_hint='image_left',
            ))
        return slides

    def _build_chart_slides(self, doc: ParsedDocument) -> List[SlideSpec]:
        """Generate chart slides from numeric blocks not yet captured in tables."""
        slides = []
        seen_data = set()

        for block in doc.all_blocks:
            if block.kind == 'list' and block.has_numbers and block.content:
                key = tuple(block.content.items[:3])
                if key in seen_data:
                    continue
                seen_data.add(key)
                chart_spec = self._try_build_chart_from_list(block.content.items)
                if chart_spec:
                    chart_spec['title'] = self._polish_chart_title(chart_spec.get('title', 'Data Breakdown'))
                    slides.append(SlideSpec(
                        slide_type='chart',
                        title=chart_spec.get('title', 'Data Overview'),
                        chart_spec=chart_spec,
                    ))

        # Also scan tables for chart generation
        for block in doc.all_blocks:
            if block.kind == 'table' and block.is_numeric_table:
                chart_spec = self._try_build_chart_from_table(block.content)
                if chart_spec:
                    chart_spec['title'] = self._polish_chart_title(chart_spec.get('title', 'Trend Analysis'))
                    slides.append(SlideSpec(
                        slide_type='chart',
                        title=chart_spec.get('title', 'Trend Analysis'),
                        chart_spec=chart_spec,
                    ))
                    break  # One chart slide from tables is enough

        return slides[:2]  # Limit chart slides

    def _build_conclusion(self, doc: ParsedDocument) -> Optional[SlideSpec]:
        bullets = []

        # Priority 1: sections explicitly named conclusion/takeaway/next steps
        PRIORITY_KW = ('conclusion', 'takeaway', 'next step', 'recommendation', 'key finding')
        for sec in doc.sections:
            if any(kw in sec['heading'].lower() for kw in PRIORITY_KW):
                for block in sec['blocks']:
                    if block.kind == 'list':
                        bullets.extend(block.content.items[:6])
                    elif block.kind == 'paragraph':
                        sentences = re.split(r'(?<=[.!?])\s+', block.text)
                        bullets.extend([s for s in sentences if len(s) > 20][:3])
                if bullets:
                    break

        # Priority 2: last section of the document (often a wrap-up)
        if not bullets and doc.sections:
            last_sec = doc.sections[-1]
            for block in last_sec['blocks']:
                if block.kind == 'list':
                    bullets.extend(block.content.items[:6])
                elif block.kind == 'paragraph':
                    sentences = re.split(r'(?<=[.!?])\s+', block.text)
                    bullets.extend([s for s in sentences if len(s) > 20][:3])

        # Fallback: synthesize from section headings
        if not bullets:
            for sec in doc.sections[-3:]:
                if sec['blocks']:
                    for block in sec['blocks'][:1]:
                        if block.kind in ('paragraph', 'list'):
                            text = block.text if block.kind == 'paragraph' else block.content.items[0]
                            bullets.append(text[:100])

        if not bullets:
            return None

        return SlideSpec(
            slide_type='conclusion',
            title='Key Takeaways',
            bullets=self._trim_bullets(bullets, max_items=5),
            layout_hint='default',
        )

    def _section_divider_subtitle(self, blocks: List[MDBlock]) -> str:
        for b in blocks[:4]:
            if b.kind == 'paragraph' and len(b.text.strip()) > 20:
                return b.text.strip()[:120]
            if b.kind == 'list' and b.content and b.content.items:
                return b.content.items[0].strip()[:120]
        return "Focus area and key messages"

    # ── Helpers ────────────────────────────────────────────────────────────────

    def _extract_bullets_all(self, paras, list_blocks, all_blocks=None) -> List[str]:
        """Extract ALL bullets from lists, paragraphs, and H3 sub-headings.
        H3 headings are paired with their following paragraph to form rich bullets.
        No count cap — chunking into slides of 6 happens in _build_content_slides."""
        bullets = []

        # Priority 1: explicit list items
        for lb in list_blocks:
            bullets.extend([self._clean_bullet(i) for i in lb.content.items if not self._is_noise_bullet(i)])

        # Priority 2: if no list, walk all_blocks to pick up H3 headings + paragraphs
        if not bullets and all_blocks:
            i = 0
            while i < len(all_blocks):
                block = all_blocks[i]
                if block.kind == 'heading' and block.level >= 3:
                    # Combine heading label with the next paragraph if available
                    label = block.text
                    if i + 1 < len(all_blocks) and all_blocks[i + 1].kind == 'paragraph':
                        detail = all_blocks[i + 1].text[:100]
                        rich = f"{label}: {detail}"
                        if not self._is_noise_bullet(rich):
                            bullets.append(self._clean_bullet(rich))
                        i += 2
                    else:
                        if not self._is_noise_bullet(label):
                            bullets.append(self._clean_bullet(label))
                        i += 1
                elif block.kind == 'paragraph':
                    # Split long paragraphs into sentence bullets
                    sentences = re.split(r'(?<=[.!?])\s+', block.text)
                    for s in sentences:
                        s = s.strip()
                        if len(s) > 20 and not self._is_noise_bullet(s):
                            bullets.append(self._clean_bullet(s))
                    i += 1
                else:
                    i += 1

        # Priority 3: plain paragraph sentences if still empty
        if not bullets:
            for para in paras:
                sentences = re.split(r'(?<=[.!?])\s+', para.text)
                for s in sentences:
                    s = s.strip()
                    if len(s) > 20 and not self._is_noise_bullet(s):
                        bullets.append(self._clean_bullet(s))

        return bullets

    def _para_to_bullets(self, paras) -> List[str]:
        """Convert paragraphs into sentence-level bullets."""
        bullets = []
        for para in paras:
            sentences = re.split(r'(?<=[.!?])\s+', para.text)
            for s in sentences:
                s = s.strip()
                if len(s) > 20 and not self._is_noise_bullet(s):
                    bullets.append(self._clean_bullet(s))
        return bullets

    def _extract_bullets(self, paras, list_blocks) -> List[str]:
        """Legacy helper — kept for exec_summary / conclusion use."""
        bullets = []
        for lb in list_blocks:
            bullets.extend(lb.content.items)
        if not bullets:
            for para in paras[:3]:
                sentences = re.split(r'(?<=[.!?])\s+', para.text)
                bullets.extend([s for s in sentences if len(s) > 20][:2])
        return bullets

    def _extract_body(self, paras) -> str:
        if paras:
            return paras[0].text[:280]
        return ''

    def _trim_bullets(self, bullets: List[str], max_items: int = 6, max_len: int = 120) -> List[str]:
        result = []
        for b in bullets:
            b = self._clean_bullet(b)
            if b and len(b) > 5 and not self._is_noise_bullet(b):
                # Keep complete bullet text; renderer handles wrapping and fit.
                result.append(b)
        return result[:max_items]

    def _clean_bullet(self, text: str) -> str:
        text = re.sub(r'\s+', ' ', (text or '').strip())
        text = re.sub(r'^\d+(?:\.\d+)*\.\s*', '', text)
        return text.strip(' -:\u2022\t')

    def _is_noise_bullet(self, text: str) -> bool:
        t = (text or '').strip().lower()
        if not t:
            return True
        if len(t) < 8:
            return True
        if t.startswith('http://') or t.startswith('https://'):
            return True
        if t.startswith('data:image/'):
            return True
        # TOC-like markdown links and anchor references create ugly slides.
        if re.match(r'^\[[^\]]+\]\(#.+\)$', t):
            return True
        if 'table of contents' in t:
            return True
        return False

    def _chunk_bullets_for_slide(self, bullets: List[str], max_items: int = 6, max_chars: int = 500) -> List[List[str]]:
        chunks: List[List[str]] = []
        current: List[str] = []
        current_chars = 0

        for raw in bullets:
            b = self._clean_bullet(raw)
            if not b or self._is_noise_bullet(b):
                continue
            projected = current_chars + len(b)
            if current and (len(current) >= max_items or projected > max_chars):
                chunks.append(current)
                current = [b]
                current_chars = len(b)
            else:
                current.append(b)
                current_chars = projected

        if current:
            chunks.append(current)
        return chunks

    def _pick_layout(self, bullets, body, list_blocks) -> str:
        if len(bullets) >= 5:
            return 'default'
        if len(bullets) == 0 and body:
            return 'big_stat'
        if list_blocks and list_blocks[0].content.ordered:
            return 'process'
        return 'default'

    def _extract_big_stat(self, blocks: List[MDBlock]) -> Optional[str]:
        NUMBER_RE = re.compile(r'\b(\d[\d,.]*)(\s*(?:%|billion|million|trillion|x|k|m|b))?\b', re.IGNORECASE)
        for block in blocks:
            text = block.text if block.kind == 'paragraph' else ' '.join(
                block.content.items if block.kind == 'list' else []
            )
            m = NUMBER_RE.search(text)
            if m:
                num = m.group(0).strip()
                context = text[max(0, m.start() - 30):m.end() + 60].strip()
                if len(num) > 1:
                    return context[:80]
        return None

    def _build_table_spec(self, table: MDTable) -> Dict:
        return {
            'headers': table.headers,
            'rows': table.rows,
        }

    def _try_build_chart_from_list(self, items: List[str]) -> Optional[Dict]:
        """Try to extract label-value pairs from a list for chart generation."""
        NUMBER_RE = re.compile(r'([\d,]+(?:\.\d+)?)\s*(%|billion|million|trillion|k|m|b)?', re.IGNORECASE)
        data = []
        for item in items[:8]:
            m = NUMBER_RE.search(item)
            if m:
                num_str = m.group(1).replace(',', '')
                try:
                    val = float(num_str)
                    label = item[:m.start()].strip().strip(':—-').strip()
                    if not label:
                        label = item[m.end():].strip().strip(':—-').strip()
                    if label:
                        data.append({'label': label[:30], 'value': val})
                except ValueError:
                    pass

        if len(data) >= 2:
            # Decide chart type
            chart_type = 'bar'
            if len(data) <= 5 and all(d['value'] <= 100 for d in data):
                chart_type = 'pie'
            return {
                'type': chart_type,
                'title': 'Data Breakdown',
                'data': data,
            }
        return None

    def _try_build_chart_from_table(self, table: MDTable) -> Optional[Dict]:
        """Try to build a bar/line chart from a numeric table."""
        NUMBER_RE = re.compile(r'^[\d,.\s%$€£]+$')
        if len(table.headers) < 2:
            return None

        # Find label column and value columns
        label_col = 0
        value_cols = []
        for i, h in enumerate(table.headers):
            if i == 0:
                continue
            # Check if this column is numeric
            numeric_count = sum(1 for row in table.rows if NUMBER_RE.match(row[i].replace(',', '')) if i < len(row))
            if numeric_count / max(len(table.rows), 1) > 0.5:
                value_cols.append(i)

        if not value_cols:
            return None

        data = []
        for row in table.rows[:8]:
            if not row:
                continue
            label = row[label_col][:30] if row else ''
            try:
                val = float(row[value_cols[0]].replace(',', '').replace('%', '').strip())
                data.append({'label': label, 'value': val})
            except (ValueError, IndexError):
                pass

        if len(data) >= 2:
            series = []
            for vi in value_cols[:3]:
                series_data = []
                for row in table.rows[:8]:
                    try:
                        val = float(row[vi].replace(',', '').replace('%', '').strip())
                        series_data.append(val)
                    except (ValueError, IndexError):
                        series_data.append(0)
                series.append({'name': table.headers[vi], 'data': series_data})

            return {
                'type': 'bar' if len(value_cols) == 1 else 'grouped_bar',
                'title': f'{table.headers[value_cols[0]]} Analysis',
                'labels': [row[label_col][:20] for row in table.rows[:8] if row],
                'series': series,
                'data': data,
            }
        return None

    def _polish_chart_title(self, title: str) -> str:
        t = re.sub(r'\s+', ' ', (title or '').strip())
        t = re.sub(r'[_\-]+', ' ', t)
        t = re.sub(r'\b(?:chart|graph|table)\b', '', t, flags=re.IGNORECASE).strip()
        if not t:
            return "Data Trend Overview"
        # Keep title compact and presentation-friendly.
        if len(t) > 55:
            t = t[:55].rstrip(' ,;:') + "..."
        return t[0].upper() + t[1:]

    # ── Slide Count Fitting ────────────────────────────────────────────────────

    def _fit_slide_count(self, slides: List[SlideSpec], doc: ParsedDocument) -> List[SlideSpec]:
        target = self.target_slides or self._auto_target(doc)
        target = max(self.MIN_SLIDES, min(self.MAX_SLIDES, target))

        current = len(slides)

        if current < target:
            slides = self._expand_slides(slides, target, doc)
        elif current > target:
            slides = self._compress_slides(slides, target)

        # Hard padding: if content is truly sparse, repeat/pad with placeholder slides
        slides = self._hard_pad(slides, target)

        return slides


    def _hard_pad(self, slides: List[SlideSpec], target: int) -> List[SlideSpec]:
        """
        Last-resort padding: when content is genuinely sparse,
        insert generic supporting slides to always hit the minimum count.
        """
        PADDING_SLIDES = [
            SlideSpec(slide_type='content', title='Why This Matters',
                      bullets=['Understanding the broader context', 'Impact on stakeholders',
                               'Long-term strategic value', 'Immediate action items'],
                      layout_hint='default'),
            SlideSpec(slide_type='content', title='Implementation Approach',
                      bullets=['Define clear objectives and success metrics',
                               'Identify key stakeholders and responsibilities',
                               'Establish timelines and milestones',
                               'Plan for monitoring and iteration'],
                      layout_hint='process'),
            SlideSpec(slide_type='content', title='Success Metrics',
                      bullets=['Define measurable KPIs aligned to goals',
                               'Establish baseline measurements',
                               'Set realistic targets with clear timelines',
                               'Build feedback loops for continuous improvement'],
                      layout_hint='default'),
            SlideSpec(slide_type='content', title='Risks & Mitigations',
                      bullets=['Identify key risks early in the process',
                               'Develop contingency plans for critical paths',
                               'Assign clear ownership for risk monitoring',
                               'Review risk register regularly with stakeholders'],
                      layout_hint='default'),
            SlideSpec(slide_type='content', title='Next Steps',
                      bullets=['Prioritise highest-impact actions first',
                               'Assign owners and deadlines to each initiative',
                               'Schedule regular review checkpoints',
                               'Communicate progress transparently'],
                      layout_hint='default'),
        ]

        pad_idx = 0
        safety = 0
        used_titles = {s.title for s in slides}

        # Cycle through padding slides (with dedup) until we reach target count
        while len(slides) < target and safety < 50:
            pad = PADDING_SLIDES[pad_idx % len(PADDING_SLIDES)]
            pad_idx += 1

            # Avoid exact title duplicates; allow cycling with a suffix if needed
            insert_title = pad.title
            if insert_title in used_titles:
                # Try suffixed variant to allow reuse on very sparse docs
                suffixed = f"{insert_title} (cont.)"
                if suffixed in used_titles:
                    safety += 1
                    continue  # skip truly exhausted slides
                insert_title = suffixed

            used_titles.add(insert_title)

            # Create a copy with the (possibly suffixed) title
            import dataclasses as _dc
            pad_copy = _dc.replace(pad, title=insert_title)

            insert_pos = max(len(slides) - 1, 3)
            slides = slides[:insert_pos] + [pad_copy] + slides[insert_pos:]
            safety += 1

        return slides

    def _auto_target(self, doc: ParsedDocument) -> int:
        n_sections = len(doc.sections)
        n_blocks = len(doc.all_blocks)
        if n_sections <= 3 or n_blocks <= 20:
            return 10
        if n_sections >= 7 or n_blocks >= 60:
            return 15
        return 12

    def _expand_slides(self, slides: List[SlideSpec], target: int, doc: ParsedDocument) -> List[SlideSpec]:
        """
        Robustly expand slide list to reach target count using multiple strategies:
        1. Split content slides with 3+ bullets (primary)
        2. Expand exec_summary if it has many bullets
        3. Generate 'Section Highlights' transition slides
        4. Create 'Key Data Points' slides from numeric content
        Always terminates; never returns fewer than min(current, target) slides.
        """
        max_iters = 60
        iters = 0

        while len(slides) < target and iters < max_iters:
            iters += 1

            # Strategy 1: Split content slides that have 6+ bullets (never split smaller)
            split_done = False
            for i, s in enumerate(slides):
                if s.slide_type == "content" and len(s.bullets) >= 6:
                    mid = (len(s.bullets) + 1) // 2
                    # Strip existing part suffixes
                    import re as _re
                    base = _re.sub(r' \(\d+/\d+\)$', '', s.title)
                    base = base.replace(' (I)', '').replace(' (II)', '')
                    s1 = SlideSpec(
                        slide_type='content',
                        title=base + ' (1/2)',
                        bullets=s.bullets[:mid],
                        layout_hint=s.layout_hint,
                    )
                    s2 = SlideSpec(
                        slide_type='content',
                        title=base + ' (2/2)',
                        bullets=s.bullets[mid:],
                        layout_hint=s.layout_hint,
                    )
                    slides = slides[:i] + [s1, s2] + slides[i + 1:]
                    split_done = True
                    break
            if split_done:
                continue

            # Strategy 2: Split exec_summary if bulky
            for i, s in enumerate(slides):
                if s.slide_type == 'exec_summary' and len(s.bullets) >= 8:
                    mid = len(s.bullets) // 2
                    extra = SlideSpec(
                        slide_type='exec_summary',
                        title='Executive Summary (cont.)',
                        bullets=s.bullets[mid:],
                    )
                    s.bullets = s.bullets[:mid]
                    slides = slides[:i + 1] + [extra] + slides[i + 1:]
                    split_done = True
                    break
            if split_done:
                continue

            # Strategy 3: Insert a 'Key Highlights' summary slide — only once
            has_highlights = any(s.title == 'Section Highlights' for s in slides)
            content_slides = [s for s in slides if s.slide_type == 'content' and s.bullets]
            if content_slides and not has_highlights:
                bullets = [s.bullets[0][:110] for s in content_slides[:5]]
                highlight = SlideSpec(
                    slide_type='content',
                    title='Section Highlights',
                    bullets=bullets,
                    layout_hint='default',
                )
                insert_pos = max(len(slides) - 1, 3)
                slides = slides[:insert_pos] + [highlight] + slides[insert_pos:]
                continue

            # Strategy 4: Disabled — never steal bullets from conclusion
            # (conclusion stealing causes the final slide to look empty)
            pass

            # No more splits possible — break to avoid infinite loop
            break

        return slides[:target] if len(slides) > target else slides

    def _compress_slides(self, slides: List[SlideSpec], target: int) -> List[SlideSpec]:
        """Merge small adjacent content slides to stay within target count."""
        while len(slides) > target:
            # Find two adjacent content slides to merge
            merged = False
            for i in range(1, len(slides) - 1):
                if slides[i].slide_type == 'content' and slides[i - 1].slide_type == 'content':
                    combined = slides[i - 1]
                    combined.bullets = (combined.bullets + slides[i].bullets)[:6]
                    slides = slides[:i] + slides[i + 1:]
                    merged = True
                    break
            if not merged:
                # Force drop: remove the last non-critical slide before conclusion
                for i in range(len(slides) - 2, 0, -1):
                    if slides[i].slide_type not in ('title', 'conclusion', 'exec_summary'):
                        slides.pop(i)
                        break
                else:
                    break
        return slides
