# Compares two images pixel by pixel.
"""Usage: python scripts/compare.py <reference.png> <other.png>

Prints the number of differing pixels and the largest difference.
Exit code: 0 identical, 1 different, 2 error (missing file, different size).
Needs Pillow (pip install pillow).
"""
import sys

from PIL import Image, ImageChops


def load_gray(path):
    with Image.open(path) as image:
        return image.convert("L") if image.mode != "L" else image.copy()


def main():
    if len(sys.argv) != 3:
        print("usage: python scripts/compare.py <reference.png> <other.png>")
        return 2

    try:
        a = load_gray(sys.argv[1])
        b = load_gray(sys.argv[2])
    except OSError as e:
        print(f"error: {e}")
        return 2

    if a.size != b.size:
        print(f"error: size differs: {a.size[0]}x{a.size[1]} vs {b.size[0]}x{b.size[1]}")
        return 2

    # Pixel-wise |a - b|; histogram()[0] counts the pixels that are equal.
    diff = ImageChops.difference(a, b)
    histogram = diff.histogram()
    total = a.size[0] * a.size[1]
    differing = total - histogram[0]
    max_diff = max(v for v in range(256) if histogram[v] > 0)

    if differing == 0:
        print(f"identical: 0 of {total} pixels differ ({a.size[0]}x{a.size[1]})")
        return 0

    # First differing pixel in reading order: the top row of the difference's bounding box.
    left, top, right, _ = diff.getbbox()
    row = diff.crop((left, top, right, top + 1)).tobytes()
    x = left + next(i for i, v in enumerate(row) if v)
    y = top
    va, vb = a.getpixel((x, y)), b.getpixel((x, y))
    print(f"DIFFERENT: {differing} of {total} pixels differ ({100.0 * differing / total:.4f}%), "
          f"max difference {max_diff}, first at x={x} y={y} ({va} vs {vb})")
    return 1


if __name__ == "__main__":
    sys.exit(main())
