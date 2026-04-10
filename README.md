# MD2PPTX — Markdown to PowerPoint Converter

Convert any Markdown (`.md`) file into a structured, visually polished `.pptx` presentation using an intelligent multi-stage pipeline with an editorial serif design system.

---

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Convert a markdown file
python main.py report.md

# Custom output path
python main.py report.md -o slides/output.pptx

# Target slide count (10–15)
python main.py report.md --slides 12

# Run test suite (50 tests)
python -m pytest tests/test_all.py -v
```

---

## System Architecture

The pipeline has four cleanly separated stages:

```
Input .md file
      │
      ▼
┌──────────────────────────────────┐
│  1. PARSER  (src/parser/)        │
│  MarkdownParser                  │
│  Tokenizes headings, lists,      │
│  tables, code, blockquotes.      │
│  Detects numeric content.        │
│  → ParsedDocument                │
└─────────────────┬────────────────┘
                  │
                  ▼
┌──────────────────────────────────┐
│  2. STRUCTURER (src/structurer/) │
│  ContentStructurer               │
│  Groups sections, picks layouts, │
│  assigns slide types, extracts   │
│  chart/table/infographic specs.  │
│  → List[SlideSpec]               │
└────────┬─────────────┬───────────┘
         │             │
         ▼             ▼
  ┌────────────┐  ┌──────────────────┐
  │  CHARTS    │  │  INFOGRAPHICS    │
  │ bar/pie/   │  │ stat callouts    │
  │ line/area/ │  │ process flows    │
  │ grouped bar│  │ timelines        │
  │ → PNG bytes│  │ → PNG bytes      │
  └─────┬──────┘  └───────┬──────────┘
        └────────┬─────────┘
                 ▼
┌──────────────────────────────────┐
│  3. RENDERER  (src/renderer/)    │
│  PPTXRenderer + SlideMasterBuilder│
│  Applies editorial theme,        │
│  renders each SlideSpec,         │
│  embeds all images.              │
│  → Presentation object           │
└─────────────────┬────────────────┘
                  │
                  ▼
           Output .pptx
```

### Module Map

| Module | File | Responsibility |
|--------|------|----------------|
| Parser | `src/parser/md_parser.py` | Markdown → ParsedDocument IR |
| Structurer | `src/structurer/content_structurer.py` | IR → List[SlideSpec] |
| Theme | `src/formatter/theme.py` | Design tokens (colors, fonts, sizes) |
| Chart Generator | `src/charts/chart_generator.py` | Numeric data → matplotlib PNG |
| Infographic Generator | `src/infographics/infographic_generator.py` | Spec → matplotlib PNG |
| Slide Master Builder | `src/renderer/slide_master_builder.py` | Injects theme into PPTX master XML |
| PPTX Renderer | `src/renderer/pptx_renderer.py` | SlideSpec → python-pptx slide |
| Entry Point | `main.py` | CLI + orchestration |

---

## Slide Flow

Every presentation follows this structured narrative:

```
Title Slide → Agenda → Executive Summary
→ Section Content Slides (one or more per section)
→ Chart / Data Slides (auto-generated from numeric content)
→ Key Takeaways / Conclusion
```

Slide count is always **10–15**. The system expands by splitting large sections or compresses by merging small ones to hit the target.

---

## Design System — Serif Editorial

Inspired by premium editorial publications (literary magazines, luxury brand books).

| Token | Value | Usage |
|-------|-------|-------|
| Background | `#FAFAF8` | Warm ivory canvas |
| Foreground | `#1A1A1A` | Rich black text |
| Gold Accent | `#B8860B` | Bullets, rule lines, number badges |
| Gold Light | `#D4A84B` | Subtitles, hover indicators |
| Border | `#E8E4DF` | Thin separator lines |
| Espresso | `#4A3728` | Title & conclusion slide backgrounds |
| Muted | `#F5F3F0` | Alternating table rows, quote bg |

**Typography:** Georgia (headings) + Calibri (body) + Courier New (labels)

**Signature elements:** left gold bar, small-caps section labels, `▸` gold bullets, thin rule lines, process flow cards, pull-quote slides.

---

## Key Design Decisions

### 1. Intelligent Layout Selection
The structurer reads content characteristics and picks the best layout:
- **Ordered list with ≥3 items** → horizontal numbered process-flow cards
- **Single bold statement, no bullets** → pull-quote/large-statement layout
- **Bullets + infographic spec** → two-column layout
- **Default** → editorial bullet list

### 2. Automatic Chart Detection
- MD tables with ≥40% numeric cells → bar chart or grouped bar chart slide
- Lists with `Label: number` patterns → bar or pie chart (pie chosen when ≤5 items and values suggest %)
- All charts styled with the editorial gold palette — no copyrighted images

### 3. Slide Count Fitting
```
auto_target = f(section_count, block_count)  # clamped [10, 15]
if too few slides → split content slides with ≥4 bullets
if too many slides → merge adjacent content slides
```

### 4. Slide Master XML Injection
The `SlideMasterBuilder` directly modifies the theme's `<a:clrScheme>` and `<a:fontScheme>` XML nodes so all slides inherit the editorial palette at the master level — ensuring consistency even for slides rendered by third-party tools.

### 5. Graceful Fallbacks
Every chart/infographic call is wrapped in try/except. On failure, a text placeholder is shown so the presentation always completes successfully regardless of data quality.

---

## Project Structure

```
md2pptx/
├── main.py                           # CLI entry point
├── requirements.txt
├── README.md
│
├── src/
│   ├── parser/
│   │   └── md_parser.py              # Markdown tokenizer
│   ├── structurer/
│   │   └── content_structurer.py     # Slide plan builder
│   ├── formatter/
│   │   └── theme.py                  # Design tokens
│   ├── charts/
│   │   └── chart_generator.py        # Chart image generation
│   ├── infographics/
│   │   └── infographic_generator.py  # Infographic image generation
│   └── renderer/
│       ├── pptx_renderer.py          # Slide-by-slide renderer
│       └── slide_master_builder.py   # PPTX master theme injection
│
├── tests/
│   ├── test_all.py                   # 50-test pytest suite
│   ├── sample_ai_report.md           # Test: AI/business content
│   ├── sample_climate_report.md      # Test: data-heavy content
│   └── sample_edge_cases.md          # Test: irregular/edge-case input
│
└── output/                           # Generated presentations
```

---

## Constraints Satisfied

| Requirement | Status |
|------------|--------|
| Max input size 5 MB | Enforced in CLI |
| Slide count 10–15 | Always enforced |
| Valid .pptx (PowerPoint/Slides/Impress) | Yes |
| No copyrighted images | All graphics generated programmatically |
| Bar/Pie/Line/Area charts | Yes |
| Tables with header row styling | Yes |
| Process flow infographics | Yes |
| Slide master utilization | Yes — theme XML injection |
| Structured flow (Title→Agenda→…→Conclusion) | Yes |
| Graceful edge-case handling | Yes — 50 passing tests |
