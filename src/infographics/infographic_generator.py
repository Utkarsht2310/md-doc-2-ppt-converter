"""
Infographic Generator Module
Creates programmatic infographics: process flows, stat callouts, comparison grids.
Returns PNG image bytes for PPTX embedding.
Design: Serif editorial aesthetic — warm ivory, gold accents.
"""

import io
import math
from typing import Dict, List
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import numpy as np

# ── Design Tokens ─────────────────────────────────────────────────────────────
BG = '#FAFAF8'
GOLD = '#B8860B'
GOLD_LIGHT = '#D4A84B'
FG = '#1A1A1A'
MUTED = '#6B6B6B'
BORDER = '#E8E4DF'
WHITE = '#FFFFFF'
CARD = '#FFFFFF'


def generate_infographic(spec: Dict) -> bytes:
    kind = spec.get('type', 'stat')
    generators = {
        'stat': _stat_callout,
        'process': _process_flow,
        'timeline': _timeline,
        'comparison': _comparison_grid,
    }
    fn = generators.get(kind, _stat_callout)
    return fn(spec)


def _stat_callout(spec: Dict) -> bytes:
    """Large stat highlight — editorial style."""
    stat = spec.get('stat', '')
    label = spec.get('label', '')

    # Try to parse number from stat
    import re
    m = re.search(r'[\d,]+(?:\.\d+)?(?:\s*[%xkmb])?', stat, re.IGNORECASE)
    if m:
        number = m.group(0).strip()
        context = (stat[:m.start()] + stat[m.end():]).strip().strip(':—-').strip()
        label = label or context[:60]
    else:
        number = stat[:20]
        label = label or ''

    fig, ax = plt.subplots(figsize=(5, 2.5), dpi=100)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.axis('off')

    # Gold rule line at top
    ax.axhline(y=0.92, xmin=0.05, xmax=0.95, color=GOLD, linewidth=2)

    # Large number
    ax.text(0.5, 0.58, number, ha='center', va='center', transform=ax.transAxes,
            fontsize=48, color=GOLD, fontweight='bold',
            fontfamily='serif')

    # Label below
    if label:
        ax.text(0.5, 0.2, label, ha='center', va='center', transform=ax.transAxes,
                fontsize=11, color=MUTED, style='italic')

    # Bottom rule
    ax.axhline(y=0.08, xmin=0.05, xmax=0.95, color=BORDER, linewidth=1)

    fig.tight_layout(pad=0.5)
    return _fig_to_bytes(fig)


def _process_flow(spec: Dict) -> bytes:
    """Horizontal process flow with numbered steps."""
    steps = spec.get('steps', [])
    if not steps:
        steps = spec.get('items', [])
    if not steps:
        return _stat_callout({'stat': 'Process Flow', 'label': ''})

    n = min(len(steps), 6)
    steps = steps[:n]

    fig_w = max(8, n * 2.2)
    fig, ax = plt.subplots(figsize=(fig_w, 2.5), dpi=100)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.axis('off')
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    step_w = 1.0 / n
    arrow_gap = 0.02

    for i, step in enumerate(steps):
        cx = (i + 0.5) * step_w
        cy = 0.5

        # Circle with number
        circle = plt.Circle((cx, cy + 0.1), 0.07, color=GOLD, zorder=3, transform=ax.transAxes)
        ax.add_patch(circle)
        ax.text(cx, cy + 0.1, str(i + 1), ha='center', va='center',
                transform=ax.transAxes, fontsize=12, color=WHITE, fontweight='bold', zorder=4)

        # Step text
        text = step[:40]
        ax.text(cx, cy - 0.18, text, ha='center', va='top',
                transform=ax.transAxes, fontsize=8, color=FG,
                wrap=True, multialignment='center')

        # Arrow between steps
        if i < n - 1:
            x_start = (i + 1) * step_w - arrow_gap
            x_end = (i + 1) * step_w + arrow_gap
            ax.annotate('', xy=(x_end, cy + 0.1), xytext=(x_start, cy + 0.1),
                        xycoords='axes fraction', textcoords='axes fraction',
                        arrowprops=dict(arrowstyle='->', color=GOLD_LIGHT, lw=1.5))

    title = spec.get('title', '')
    if title:
        ax.text(0.5, 0.97, title, ha='center', va='top',
                transform=ax.transAxes, fontsize=11, color=FG, fontweight='bold')

    fig.tight_layout(pad=0.3)
    return _fig_to_bytes(fig)


def _timeline(spec: Dict) -> bytes:
    """Horizontal timeline infographic."""
    events = spec.get('events', [])
    if not events:
        items = spec.get('items', [])
        events = [{'year': str(i + 1), 'label': it} for i, it in enumerate(items)]

    if not events:
        return _stat_callout({'stat': 'Timeline', 'label': ''})

    n = min(len(events), 6)
    events = events[:n]

    fig, ax = plt.subplots(figsize=(10, 2.8), dpi=100)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.axis('off')
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)

    # Timeline baseline
    ax.axhline(y=0.55, xmin=0.05, xmax=0.95, color=GOLD, linewidth=2)

    xs = [0.05 + 0.9 * i / (n - 1) if n > 1 else 0.5 for i in range(n)]

    for i, (x, event) in enumerate(zip(xs, events)):
        # Dot
        circle = plt.Circle((x, 0.55), 0.035, color=GOLD, zorder=3, transform=ax.transAxes)
        ax.add_patch(circle)

        # Year/label above
        year = str(event.get('year', i + 1))
        ax.text(x, 0.72, year, ha='center', va='bottom',
                transform=ax.transAxes, fontsize=10, color=GOLD, fontweight='bold')

        # Description below
        label = str(event.get('label', ''))[:35]
        ax.text(x, 0.38, label, ha='center', va='top',
                transform=ax.transAxes, fontsize=8, color=FG, multialignment='center')

    title = spec.get('title', '')
    if title:
        ax.text(0.5, 0.97, title, ha='center', va='top',
                transform=ax.transAxes, fontsize=11, color=FG, fontweight='bold')

    fig.tight_layout(pad=0.3)
    return _fig_to_bytes(fig)


def _comparison_grid(spec: Dict) -> bytes:
    """Two-column comparison grid."""
    left = spec.get('left', [])
    right = spec.get('right', [])
    left_label = spec.get('left_label', 'Option A')
    right_label = spec.get('right_label', 'Option B')

    items = spec.get('items', [])
    if items and not left:
        mid = len(items) // 2
        left = items[:mid]
        right = items[mid:]

    n = max(len(left), len(right), 1)
    fig_h = max(2.5, n * 0.6 + 1.0)

    fig, axes = plt.subplots(1, 2, figsize=(8, fig_h), dpi=100)
    fig.patch.set_facecolor(BG)

    for ax, label, items_list, color in [
        (axes[0], left_label, left, GOLD),
        (axes[1], right_label, right, '#4A3728'),
    ]:
        ax.set_facecolor(BG)
        ax.axis('off')
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)

        # Header
        ax.text(0.5, 0.95, label, ha='center', va='top',
                transform=ax.transAxes, fontsize=12, color=color, fontweight='bold')
        ax.axhline(y=0.88, xmin=0.05, xmax=0.95, color=color, linewidth=1.5)

        # Items
        for j, item in enumerate(items_list[:6]):
            y = 0.82 - j * 0.13
            ax.text(0.08, y, '▸', ha='left', va='center',
                    transform=ax.transAxes, fontsize=8, color=color)
            ax.text(0.16, y, str(item)[:45], ha='left', va='center',
                    transform=ax.transAxes, fontsize=8, color=FG)

    # Center divider
    fig.text(0.5, 0.5, '│', ha='center', va='center', fontsize=20, color=BORDER)

    title = spec.get('title', '')
    if title:
        fig.suptitle(title, fontsize=11, color=FG, fontweight='bold', y=1.0)

    fig.tight_layout(pad=0.5)
    return _fig_to_bytes(fig)


def _fig_to_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=100, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf.read()
