#!/usr/bin/env python3
"""
MD2PPTX - Markdown to PowerPoint Converter
Main entry point: accepts a .md file and generates a structured .pptx presentation.
"""

import argparse
import sys
import os
from pathlib import Path

from src.parser.md_parser import MarkdownParser
from src.structurer.content_structurer import ContentStructurer
from src.renderer.pptx_renderer import PPTXRenderer


def main():
    parser = argparse.ArgumentParser(
        description="Convert a Markdown file to a structured, visually appealing .pptx presentation."
    )
    parser.add_argument("input", help="Path to the input Markdown (.md) file")
    parser.add_argument(
        "-o", "--output", help="Output .pptx file path (default: same name as input)", default=None
    )
    parser.add_argument(
        "--slides", type=int, default=None,
        help="Target slide count (10-15). Auto-determined if not provided."
    )
    parser.add_argument(
        "--theme", default="serif",
        choices=["serif"],
        help="Visual theme to use (default: serif)"
    )
    args = parser.parse_args()

    input_path = Path(args.input)
    if not input_path.exists():
        print(f"Error: File not found: {input_path}", file=sys.stderr)
        sys.exit(1)
    if input_path.suffix.lower() != ".md":
        print(f"Warning: Input file does not have .md extension: {input_path}")

    # Check file size (max 5 MB)
    file_size = input_path.stat().st_size
    if file_size > 5 * 1024 * 1024:
        print(f"Error: Input file exceeds 5 MB limit ({file_size / 1024 / 1024:.2f} MB)", file=sys.stderr)
        sys.exit(1)

    output_path = Path(args.output) if args.output else input_path.with_suffix(".pptx")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Validate slide count
    slide_count = args.slides
    if slide_count is not None and not (10 <= slide_count <= 15):
        print(f"Warning: Slide count {slide_count} out of range [10-15]. Clamping.")
        slide_count = max(10, min(15, slide_count))

    print(f"[1/4] Parsing Markdown: {input_path}")
    md_parser = MarkdownParser()
    parsed = md_parser.parse(input_path.read_text(encoding="utf-8"))

    print(f"[2/4] Structuring content into slide plan...")
    structurer = ContentStructurer(target_slides=slide_count)
    slide_plan = structurer.structure(parsed)

    print(f"[3/4] Rendering {len(slide_plan)} slides...")
    renderer = PPTXRenderer(theme=args.theme)
    prs = renderer.render(slide_plan)

    print(f"[4/4] Saving to: {output_path}")
    prs.save(str(output_path))
    print(f"\n✅ Done! Presentation saved: {output_path}")
    print(f"   Slides: {len(slide_plan)} | Input: {file_size / 1024:.1f} KB")


if __name__ == "__main__":
    main()
