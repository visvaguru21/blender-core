#!/usr/bin/env python3
"""Compare two UI screenshots using the implementation plan's 0.5% limit."""
from __future__ import annotations

import sys

from PIL import Image, ImageChops


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: assert_screenshot_diff.py FIRST.png SECOND.png")
    first, second = (Image.open(path).convert("RGB") for path in sys.argv[1:])
    if first.size != second.size:
        print(f"image dimensions differ: {first.size} != {second.size}")
        return 1
    differences = ImageChops.difference(first, second)
    changed_channels = [channel.point(lambda value: 255 if value > 2 else 0) for channel in differences.split()]
    changed = ImageChops.lighter(ImageChops.lighter(changed_channels[0], changed_channels[1]), changed_channels[2])
    changed_pixels = sum(changed.histogram()[1:])
    total_pixels = first.width * first.height
    percent = 100 * changed_pixels / total_pixels
    max_delta = max(channel.getextrema()[1] for channel in differences.split())
    print(f"{changed_pixels}/{total_pixels} pixels ({percent:.4f}%), max channel delta {max_delta}")
    return 0 if percent <= 0.5 else 1


if __name__ == "__main__":
    raise SystemExit(main())
