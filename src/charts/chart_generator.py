"""
Chart Generator Module
Creates programmatic charts (bar, pie, line, area, grouped_bar) using matplotlib.
Returns PNG image bytes for embedding in PPTX slides.
Design: Serif editorial aesthetic — warm ivory palette, gold accents, Playfair-inspired.
"""

import io
import math
from typing import Dict, List, Optional, Tuple
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch
import numpy as np


# ── Design Tokens ─────────────────────────────────────────────────────────────
PALETTE = {
    'background': '#FAFAF8',
    'card': '#FFFFFF',
    'foreground': '#1A1A1A',
    'muted': '#F5F3F0',
    'muted_fg': '#6B6B6B',
    'gold': '#B8860B',
    'gold_light': '#D4A84B',
    'border': '#E8E4DF',
    'text': '#1A1A1A',
}

# Editorial color sequence (gold + warm tones)
SERIES_COLORS = [
    '#B8860B',  # gold
    '#8B6914',  # dark gold
    '#D4A84B',  # light gold
    '#6B5B2E',  # bronze
    '#C4A96B',  # sand
    '#4A3728',  # espresso
    '#9C7B3C',  # amber
    '#E8C97A',  # pale gold
]

def _clean_chart_title(title: str) -> str:
    t = ' '.join((title or '').split()).strip()
    if not t:
        return "Data Trend Overview"
    if len(t) > 58:
        t = t[:58].rstrip(' ,;:') + "..."
    return t

def _short_label(label: str, max_len: int = 22) -> str:
    s = ' '.join((label or '').split()).strip()
    if len(s) <= max_len:
        return s
    return s[:max_len - 3].rstrip() + "..."


def _apply_editorial_style(fig, ax):
    """Apply warm editorial styling to a matplotlib figure."""
    fig.patch.set_facecolor(PALETTE['background'])
    ax.set_facecolor(PALETTE['background'])

    ax.spines['top'].set_visible(False)
    ax.spines['right'].set_visible(False)
    ax.spines['left'].set_color(PALETTE['border'])
    ax.spines['bottom'].set_color(PALETTE['border'])

    ax.tick_params(colors=PALETTE['muted_fg'], labelsize=9)
    ax.xaxis.label.set_color(PALETTE['muted_fg'])
    ax.yaxis.label.set_color(PALETTE['muted_fg'])
    ax.grid(axis='y', color=PALETTE['border'], linewidth=0.8, linestyle='--', alpha=0.7)
    ax.set_axisbelow(True)


def generate_chart(spec: Dict, width_px: int = 800, height_px: int = 450) -> bytes:
    """
    Generate a chart image from a spec dict.
    Returns PNG bytes.
    """
    chart_type = spec.get('type', 'bar')

    generators = {
        'bar': _bar_chart,
        'pie': _pie_chart,
        'line': _line_chart,
        'area': _area_chart,
        'grouped_bar': _grouped_bar_chart,
    }

    fn = generators.get(chart_type, _bar_chart)
    return fn(spec, width_px, height_px)


def _bar_chart(spec: Dict, w: int, h: int) -> bytes:
    data = spec.get('data', [])
    if not data:
        return _placeholder_chart("No data", w, h)

    labels = [_short_label(d['label']) for d in data]
    values = [d['value'] for d in data]
    n = len(labels)

    fig, ax = plt.subplots(figsize=(w / 100, h / 100), dpi=100)
    _apply_editorial_style(fig, ax)

    colors = [SERIES_COLORS[i % len(SERIES_COLORS)] for i in range(n)]
    bars = ax.bar(range(n), values, color=colors, width=0.6, edgecolor='white', linewidth=1.2)

    # Value labels on top
    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + max(values) * 0.01,
            f'{val:,.1f}' if val != int(val) else f'{int(val):,}',
            ha='center', va='bottom', fontsize=9,
            color=PALETTE['foreground'], fontweight='medium'
        )

    ax.set_xticks(range(n))
    ax.set_xticklabels(labels, rotation=20 if n > 5 else 0, ha='right' if n > 5 else 'center', fontsize=9)

    title = _clean_chart_title(spec.get('title', ''))
    if title:
        ax.set_title(title, color=PALETTE['foreground'], fontsize=13, fontweight='bold',
                     pad=15, loc='left')

    # Gold accent line under title
    fig.tight_layout(pad=1.5)
    return _fig_to_bytes(fig)


def _pie_chart(spec: Dict, w: int, h: int) -> bytes:
    data = spec.get('data', [])
    if not data:
        return _placeholder_chart("No data", w, h)

    labels = [_short_label(d['label']) for d in data]
    values = [d['value'] for d in data]
    n = len(labels)
    colors = [SERIES_COLORS[i % len(SERIES_COLORS)] for i in range(n)]

    fig, ax = plt.subplots(figsize=(w / 100, h / 100), dpi=100)
    fig.patch.set_facecolor(PALETTE['background'])
    ax.set_facecolor(PALETTE['background'])

    wedges, texts, autotexts = ax.pie(
        values,
        labels=labels,
        autopct='%1.1f%%',
        colors=colors,
        startangle=90,
        pctdistance=0.82,
        wedgeprops=dict(edgecolor='white', linewidth=2),
    )
    for t in texts:
        t.set_color(PALETTE['muted_fg'])
        t.set_fontsize(9)
    for at in autotexts:
        at.set_color('white')
        at.set_fontsize(8)
        at.set_fontweight('bold')

    title = _clean_chart_title(spec.get('title', ''))
    if title:
        ax.set_title(title, color=PALETTE['foreground'], fontsize=13, fontweight='bold',
                     pad=15, loc='center')

    fig.tight_layout(pad=1.5)
    return _fig_to_bytes(fig)


def _line_chart(spec: Dict, w: int, h: int) -> bytes:
    labels = [_short_label(x) for x in spec.get('labels', [])]
    series = spec.get('series', [])
    data = spec.get('data', [])

    # Fallback: convert data list to series
    if not series and data:
        labels = [_short_label(d['label']) for d in data]
        series = [{'name': spec.get('title', 'Value'), 'data': [d['value'] for d in data]}]

    if not series or not labels:
        return _placeholder_chart("No data", w, h)

    fig, ax = plt.subplots(figsize=(w / 100, h / 100), dpi=100)
    _apply_editorial_style(fig, ax)

    x = range(len(labels))
    for i, s in enumerate(series[:4]):
        color = SERIES_COLORS[i % len(SERIES_COLORS)]
        ax.plot(x, s['data'], color=color, linewidth=2.5, marker='o',
                markersize=6, label=s['name'], zorder=3)
        # Subtle area fill
        ax.fill_between(x, s['data'], alpha=0.08, color=color)

    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, rotation=20 if len(labels) > 6 else 0,
                       ha='right' if len(labels) > 6 else 'center', fontsize=9)

    if len(series) > 1:
        ax.legend(fontsize=8, framealpha=0.8, edgecolor=PALETTE['border'])

    title = _clean_chart_title(spec.get('title', ''))
    if title:
        ax.set_title(title, color=PALETTE['foreground'], fontsize=13, fontweight='bold',
                     pad=15, loc='left')

    fig.tight_layout(pad=1.5)
    return _fig_to_bytes(fig)


def _area_chart(spec: Dict, w: int, h: int) -> bytes:
    labels = [_short_label(x) for x in spec.get('labels', [])]
    series = spec.get('series', [])
    data = spec.get('data', [])

    if not series and data:
        labels = [_short_label(d['label']) for d in data]
        series = [{'name': spec.get('title', 'Value'), 'data': [d['value'] for d in data]}]

    if not series or not labels:
        return _placeholder_chart("No data", w, h)

    fig, ax = plt.subplots(figsize=(w / 100, h / 100), dpi=100)
    _apply_editorial_style(fig, ax)

    x = range(len(labels))
    for i, s in enumerate(series[:3]):
        color = SERIES_COLORS[i % len(SERIES_COLORS)]
        ax.fill_between(x, s['data'], alpha=0.25, color=color)
        ax.plot(x, s['data'], color=color, linewidth=2, label=s['name'])

    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, rotation=20 if len(labels) > 6 else 0,
                       ha='right' if len(labels) > 6 else 'center', fontsize=9)

    if len(series) > 1:
        ax.legend(fontsize=8, framealpha=0.8, edgecolor=PALETTE['border'])

    title = _clean_chart_title(spec.get('title', ''))
    if title:
        ax.set_title(title, color=PALETTE['foreground'], fontsize=13, fontweight='bold',
                     pad=15, loc='left')

    fig.tight_layout(pad=1.5)
    return _fig_to_bytes(fig)


def _grouped_bar_chart(spec: Dict, w: int, h: int) -> bytes:
    labels = [_short_label(x) for x in spec.get('labels', [])]
    series = spec.get('series', [])

    if not series or not labels:
        return _bar_chart(spec, w, h)

    n_groups = len(labels)
    n_series = len(series)
    x = np.arange(n_groups)
    width = 0.7 / n_series

    fig, ax = plt.subplots(figsize=(w / 100, h / 100), dpi=100)
    _apply_editorial_style(fig, ax)

    for i, s in enumerate(series[:4]):
        offset = (i - n_series / 2 + 0.5) * width
        color = SERIES_COLORS[i % len(SERIES_COLORS)]
        bars = ax.bar(x + offset, s['data'][:n_groups], width * 0.9,
                      label=s['name'], color=color, edgecolor='white', linewidth=0.8)

    ax.set_xticks(x)
    ax.set_xticklabels(labels, rotation=20 if n_groups > 5 else 0,
                       ha='right' if n_groups > 5 else 'center', fontsize=9)
    ax.legend(fontsize=8, framealpha=0.8, edgecolor=PALETTE['border'])

    title = _clean_chart_title(spec.get('title', ''))
    if title:
        ax.set_title(title, color=PALETTE['foreground'], fontsize=13, fontweight='bold',
                     pad=15, loc='left')

    fig.tight_layout(pad=1.5)
    return _fig_to_bytes(fig)


def _placeholder_chart(msg: str, w: int, h: int) -> bytes:
    fig, ax = plt.subplots(figsize=(w / 100, h / 100), dpi=100)
    fig.patch.set_facecolor(PALETTE['background'])
    ax.set_facecolor(PALETTE['background'])
    ax.text(0.5, 0.5, msg, ha='center', va='center', transform=ax.transAxes,
            color=PALETTE['muted_fg'], fontsize=14)
    ax.axis('off')
    fig.tight_layout()
    return _fig_to_bytes(fig)


def _fig_to_bytes(fig) -> bytes:
    buf = io.BytesIO()
    fig.savefig(buf, format='png', dpi=100, bbox_inches='tight',
                facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    return buf.read()
