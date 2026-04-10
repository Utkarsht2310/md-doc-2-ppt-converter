"""
Markdown Parser Module
Parses raw Markdown text into a structured intermediate representation (IR).
Handles headings, paragraphs, lists, tables, code blocks, and detects numeric data.
"""

import re
from dataclasses import dataclass, field
from typing import List, Optional, Any, Dict


@dataclass
class MDTable:
    headers: List[str]
    rows: List[List[str]]


@dataclass
class MDList:
    items: List[str]
    ordered: bool = False


@dataclass
class MDBlock:
    """A content block parsed from Markdown."""
    kind: str  # heading, paragraph, list, table, code, hr, image
    level: int = 0          # heading level (1-6)
    text: str = ""          # primary text
    content: Any = None     # MDList, MDTable, or raw string
    meta: Dict = field(default_factory=dict)
    # Detected data characteristics
    has_numbers: bool = False
    is_numeric_table: bool = False


@dataclass
class ParsedDocument:
    title: str
    subtitle: str
    sections: List[Dict]  # [{heading, level, blocks: [MDBlock]}]
    all_blocks: List[MDBlock]
    metadata: Dict = field(default_factory=dict)


class MarkdownParser:
    """
    Parses a Markdown string into a ParsedDocument.
    Robust to irregular formatting, missing elements, and large inputs.
    """

    NUMBER_RE = re.compile(r'\b\d+(?:[.,]\d+)*\s*(?:%|billion|million|trillion|k|m|b|x)?\b', re.IGNORECASE)

    def parse(self, text: str) -> ParsedDocument:
        text = self._normalize(text)
        lines = text.split('\n')
        blocks = self._parse_blocks(lines)
        sections = self._group_into_sections(blocks)
        title, subtitle = self._extract_title_subtitle(blocks)
        return ParsedDocument(
            title=title,
            subtitle=subtitle,
            sections=sections,
            all_blocks=blocks,
        )

    # ── Normalization ──────────────────────────────────────────────────────────

    def _normalize(self, text: str) -> str:
        # Normalize line endings
        text = text.replace('\r\n', '\n').replace('\r', '\n')
        # Remove BOM
        text = text.lstrip('\ufeff')
        # Collapse 3+ blank lines to 2
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text

    # ── Block Parsing ──────────────────────────────────────────────────────────

    def _parse_blocks(self, lines: List[str]) -> List[MDBlock]:
        blocks = []
        i = 0
        while i < len(lines):
            line = lines[i]

            # Heading
            m = re.match(r'^(#{1,6})\s+(.*)', line)
            if m:
                level = len(m.group(1))
                text = self._strip_inline(m.group(2).strip())
                blocks.append(MDBlock(kind='heading', level=level, text=text))
                i += 1
                continue

            # Setext heading (underline style)
            if i + 1 < len(lines):
                next_line = lines[i + 1]
                if re.match(r'^=+\s*$', next_line) and line.strip():
                    blocks.append(MDBlock(kind='heading', level=1, text=self._strip_inline(line.strip())))
                    i += 2
                    continue
                if re.match(r'^-+\s*$', next_line) and line.strip() and not re.match(r'^\s*[-*+]\s', line):
                    blocks.append(MDBlock(kind='heading', level=2, text=self._strip_inline(line.strip())))
                    i += 2
                    continue

            # Horizontal rule
            if re.match(r'^(\s*[-*_]){3,}\s*$', line):
                blocks.append(MDBlock(kind='hr'))
                i += 1
                continue

            # Fenced code block
            if re.match(r'^```', line) or re.match(r'^~~~', line):
                fence = line[:3]
                lang = line[3:].strip()
                code_lines = []
                i += 1
                while i < len(lines) and not lines[i].startswith(fence):
                    code_lines.append(lines[i])
                    i += 1
                i += 1  # skip closing fence
                blocks.append(MDBlock(kind='code', text='\n'.join(code_lines), meta={'lang': lang}))
                continue

            # Table
            if '|' in line and i + 1 < len(lines) and re.match(r'^[\s|:-]+$', lines[i + 1]):
                table, consumed = self._parse_table(lines, i)
                if table:
                    is_numeric = self._table_is_numeric(table)
                    blocks.append(MDBlock(
                        kind='table', content=table, has_numbers=is_numeric, is_numeric_table=is_numeric
                    ))
                    i += consumed
                    continue

            # Ordered list
            if re.match(r'^\s*\d+[.)]\s+', line):
                items, consumed = self._parse_list(lines, i, ordered=True)
                text = ' '.join(items[:2])
                blocks.append(MDBlock(
                    kind='list', content=MDList(items=items, ordered=True),
                    text=text, has_numbers=bool(self.NUMBER_RE.search(' '.join(items)))
                ))
                i += consumed
                continue

            # Unordered list
            if re.match(r'^\s*[-*+]\s+', line):
                items, consumed = self._parse_list(lines, i, ordered=False)
                text = ' '.join(items[:2])
                blocks.append(MDBlock(
                    kind='list', content=MDList(items=items, ordered=False),
                    text=text, has_numbers=bool(self.NUMBER_RE.search(' '.join(items)))
                ))
                i += consumed
                continue

            # Blockquote
            if line.startswith('>'):
                quote_lines = []
                while i < len(lines) and lines[i].startswith('>'):
                    quote_lines.append(lines[i].lstrip('> ').strip())
                    i += 1
                text = ' '.join(quote_lines)
                blocks.append(MDBlock(kind='quote', text=self._strip_inline(text)))
                continue

            # Image
            m = re.match(r'!\[([^\]]*)\]\(([^)]+)\)', line.strip())
            if m:
                blocks.append(MDBlock(kind='image', text=m.group(1), meta={'src': m.group(2)}))
                i += 1
                continue

            # Paragraph / blank line
            if line.strip():
                para_lines = []
                while i < len(lines) and lines[i].strip() and not self._is_block_start(lines[i]):
                    para_lines.append(lines[i].strip())
                    i += 1
                text = ' '.join(para_lines)
                text_clean = self._strip_inline(text)
                has_numbers = bool(self.NUMBER_RE.search(text_clean))
                blocks.append(MDBlock(kind='paragraph', text=text_clean, has_numbers=has_numbers))
                continue

            i += 1

        return blocks

    def _is_block_start(self, line: str) -> bool:
        return bool(
            re.match(r'^#{1,6}\s', line) or
            re.match(r'^(\s*[-*+]|\d+[.)])\s', line) or
            re.match(r'^```', line) or
            re.match(r'^~~~', line) or
            re.match(r'^(\s*[-*_]){3,}\s*$', line) or
            re.match(r'^>', line) or
            ('|' in line)
        )

    def _parse_list(self, lines, start, ordered=False):
        items = []
        i = start
        pattern = r'^\s*(\d+[.)]\s+|[-*+]\s+)'
        while i < len(lines):
            line = lines[i]
            m = re.match(pattern, line)
            if m:
                item_text = line[m.end():].strip()
                # Handle continuation lines (indented)
                while i + 1 < len(lines) and lines[i + 1].startswith('  ') and not re.match(pattern, lines[i + 1]):
                    i += 1
                    item_text += ' ' + lines[i].strip()
                items.append(self._strip_inline(item_text))
                i += 1
            elif line.strip() == '':
                # Allow one blank line inside list
                if i + 1 < len(lines) and re.match(pattern, lines[i + 1]):
                    i += 1
                    continue
                break
            else:
                break
        return items, i - start

    def _parse_table(self, lines, start):
        header_line = lines[start]
        if not header_line.strip().startswith('|'):
            return None, 0
        headers = [c.strip() for c in header_line.strip().strip('|').split('|')]
        sep_line = lines[start + 1] if start + 1 < len(lines) else ''
        if not re.match(r'^[\s|:-]+$', sep_line):
            return None, 0
        rows = []
        i = start + 2
        while i < len(lines) and '|' in lines[i]:
            row = [c.strip() for c in lines[i].strip().strip('|').split('|')]
            # Pad to header length
            while len(row) < len(headers):
                row.append('')
            rows.append(row[:len(headers)])
            i += 1
        table = MDTable(headers=headers, rows=rows)
        return table, i - start

    def _table_is_numeric(self, table: MDTable) -> bool:
        numeric_cells = 0
        total = 0
        for row in table.rows:
            for cell in row:
                total += 1
                if re.search(r'\d', cell):
                    numeric_cells += 1
        return total > 0 and numeric_cells / total > 0.4

    # ── Inline Stripping ───────────────────────────────────────────────────────

    def _strip_inline(self, text: str) -> str:
        # Remove bold/italic markers
        text = re.sub(r'\*\*\*(.+?)\*\*\*', r'\1', text)
        text = re.sub(r'\*\*(.+?)\*\*', r'\1', text)
        text = re.sub(r'\*(.+?)\*', r'\1', text)
        text = re.sub(r'___(.+?)___', r'\1', text)
        text = re.sub(r'__(.+?)__', r'\1', text)
        text = re.sub(r'_(.+?)_', r'\1', text)
        # Remove links but keep text
        text = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', text)
        # Remove inline code
        text = re.sub(r'`([^`]+)`', r'\1', text)
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', '', text)
        # Remove strikethrough
        text = re.sub(r'~~(.+?)~~', r'\1', text)
        return text.strip()

    # ── Section Grouping ───────────────────────────────────────────────────────

    def _group_into_sections(self, blocks: List[MDBlock]) -> List[Dict]:
        sections = []
        current_section = None

        for block in blocks:
            if block.kind == 'heading' and block.level <= 2:
                if current_section:
                    sections.append(current_section)
                current_section = {
                    'heading': block.text,
                    'level': block.level,
                    'blocks': [],
                }
            elif current_section is not None:
                current_section['blocks'].append(block)
            else:
                # Content before any heading — create intro section
                if not sections and block.kind not in ('hr',):
                    current_section = {
                        'heading': 'Introduction',
                        'level': 2,
                        'blocks': [block],
                    }
                    continue

        if current_section:
            sections.append(current_section)

        # Merge tiny sections
        return self._merge_tiny_sections(sections)

    def _merge_tiny_sections(self, sections: List[Dict]) -> List[Dict]:
        """Merge sections with very little content into adjacent ones."""
        if len(sections) <= 2:
            return sections
        merged = []
        for sec in sections:
            if merged and len(sec['blocks']) == 0 and len(merged[-1]['blocks']) < 5:
                # Merge empty section label into previous
                merged[-1]['heading'] += f" / {sec['heading']}"
            else:
                merged.append(sec)
        return merged

    # ── Title/Subtitle Extraction ──────────────────────────────────────────────

    def _extract_title_subtitle(self, blocks: List[MDBlock]):
        title = "Presentation"
        subtitle = ""
        for block in blocks:
            if block.kind == 'heading' and block.level == 1:
                title = block.text
                break
        # Look for a subtitle (paragraph right after the H1, or H2 early on)
        found_h1 = False
        for block in blocks:
            if block.kind == 'heading' and block.level == 1:
                found_h1 = True
                continue
            if found_h1:
                if block.kind == 'paragraph' and len(block.text) < 200:
                    subtitle = block.text
                    break
                if block.kind == 'heading' and block.level == 2:
                    subtitle = block.text
                    break
                break
        return title, subtitle
