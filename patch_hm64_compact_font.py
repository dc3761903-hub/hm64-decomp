#!/usr/bin/env python3
"""Add Spanish glyphs and compact Latin glyph artwork in HM64's 14x14 font cells.

Run after `make extract` from the hm64-decomp repository root:
    python3 patch_hm64_compact_font.py assets/font/fontTexture.ci2

The 14x14 cell geometry and 64-byte records remain unchanged. Only the visible
Latin/Spanish pixel artwork is reduced to 12x12 and centered in each 14x14 cell.
A one-time .original backup makes the operation repeatable without cumulative
resizing. No font binaries are distributed by this patch kit.
"""
from __future__ import annotations
import argparse
from pathlib import Path

BYTES_PER_GLYPH = 0x40
GLYPH_COUNT = 700
FONT_BYTES = BYTES_PER_GLYPH * GLYPH_COUNT
CELL = 14
TARGET_SIZE = 12

# Original game's character codes that are Latin letters, digits and punctuation.
# Runtime glyph index is character code - 0x0B.
COMPACT_CODES = set(range(0xAC, 0xED))
COMPACT_CODES.update(range(0xEF, 0xF2))  # comma, period, slash
COMPACT_CODES.update(range(0x101, 0x109))
COMPACT_CODES.update((0x10B, 0x10C, 0x10D, 0x10E, 0x112, 0x113, 0x114))
COMPACT_CODES.update(range(0x2A2, 0x2B4))  # á é í ó ú ñ Á É Í Ó Ú Ñ ü Ü ¿ ¡

SPANISH_TARGETS = {
    "á": (0x2A2, 0xC6 - 0x0B, "acute_lower"),
    "é": (0x2A3, 0xCA - 0x0B, "acute_lower"),
    "í": (0x2A4, 0xCE - 0x0B, "acute_i"),
    "ó": (0x2A5, 0xD4 - 0x0B, "acute_lower"),
    "ú": (0x2A6, 0xDA - 0x0B, "acute_lower"),
    "ñ": (0x2A7, 0xD3 - 0x0B, "tilde_lower"),
    "Á": (0x2A8, 0xAC - 0x0B, "acute_upper"),
    "É": (0x2A9, 0xB0 - 0x0B, "acute_upper"),
    "Í": (0x2AA, 0xB4 - 0x0B, "acute_upper"),
    "Ó": (0x2AB, 0xBA - 0x0B, "acute_upper"),
    "Ú": (0x2AC, 0xC0 - 0x0B, "acute_upper"),
    "Ñ": (0x2AD, 0xB9 - 0x0B, "tilde_upper"),
    "ü": (0x2AE, 0xDA - 0x0B, "diaeresis_lower"),
    "Ü": (0x2AF, 0xC0 - 0x0B, "diaeresis_upper"),
    "¿": (0x2B0, 0xEA - 0x0B, "rotate180"),
    "¡": (0x2B1, 0xEB - 0x0B, "rotate180"),
    "«": (0x2B2, None, "guillemet_left"),
    "»": (0x2B3, None, "guillemet_right"),
}


def swap_top(v: int) -> int:
    return ((v & 0xC0) >> 2) | ((v & 0x30) >> 4)


def swap_bottom(v: int) -> int:
    return ((v & 0x0C) << 2) | (v & 0x03)


def unpack_glyph(data: bytes | bytearray, glyph_index: int) -> list[list[int]]:
    if not 0 <= glyph_index < GLYPH_COUNT:
        raise ValueError(f"Glyph index out of range: {glyph_index}")
    base = glyph_index * BYTES_PER_GLYPH
    offset = 3
    unpacked: list[int] = []
    for _ in range(CELL):
        source = data[base + offset]
        unpacked.extend([swap_top(source), swap_bottom(source)])
        offset -= 1
        source = data[base + offset]
        unpacked.extend([swap_top(source), swap_bottom(source)])
        offset -= 1
        source = data[base + offset]
        unpacked.extend([swap_top(source), swap_bottom(source)])
        offset -= 1
        source = data[base + offset]
        unpacked.append(swap_top(source))
        offset += 7
        unpacked.append(0)
    return [
        [pixel for packed in unpacked[y * 8:y * 8 + 7]
         for pixel in ((packed >> 4) & 0x03, packed & 0x03)][:CELL]
        for y in range(CELL)
    ]


def pack_glyph(matrix: list[list[int]]) -> bytes:
    if len(matrix) != CELL or any(len(row) != CELL for row in matrix):
        raise ValueError("Glyph matrix must be 14x14")
    out = bytearray()
    for row in matrix:
        px = [max(0, min(3, int(v))) for v in row]
        groups = [px[0:4], px[4:8], px[8:12], px[12:14] + [0, 0]]
        packed = [sum((g[i] & 3) << (6 - 2 * i) for i in range(4)) for g in groups]
        out.extend([packed[3], packed[2], packed[1], packed[0]])
    if len(out) != 56:
        raise AssertionError(len(out))
    return bytes(out)


def add_mark(base: list[list[int]], kind: str) -> list[list[int]]:
    m = [row[:] for row in base]
    def setp(points):
        for y, x in points:
            if 0 <= y < CELL and 0 <= x < CELL:
                m[y][x] = 3
    if kind == "acute_lower":
        setp([(2, 8), (3, 7), (4, 6)])
    elif kind == "acute_i":
        for y in (2, 3):
            for x in (6, 7):
                m[y][x] = 0
        setp([(0, 8), (1, 7), (2, 6)])
    elif kind == "acute_upper":
        setp([(0, 10), (1, 9), (2, 8)])
    elif kind == "tilde_lower":
        setp([(2, 4), (2, 5), (3, 6), (3, 7), (2, 8), (2, 9)])
    elif kind == "tilde_upper":
        setp([(0, 4), (0, 5), (1, 6), (1, 7), (0, 8), (0, 9)])
    elif kind == "diaeresis_lower":
        setp([(2, 4), (2, 5), (2, 8), (2, 9)])
    elif kind == "diaeresis_upper":
        setp([(1, 4), (1, 5), (1, 8), (1, 9)])
    elif kind == "rotate180":
        m = [list(reversed(row)) for row in reversed(m)]
    elif kind in ("guillemet_left", "guillemet_right"):
        m = [[0] * CELL for _ in range(CELL)]
        # Draw two compact chevrons in the center of the 14x14 cell.
        base_points = [(4, 4), (5, 3), (6, 2), (7, 1),
                       (8, 2), (9, 3), (10, 4)]
        if kind == "guillemet_left":
            point_sets = [[(y, x + offset) for y, x in base_points]
                          for offset in (0, 5)]
        else:
            point_sets = [
                [(y, 9 - x) for y, x in base_points],
                [(y, 14 - x) for y, x in base_points],
            ]
        for points in point_sets:
            for y, x in points:
                for dy, dx in ((0, 0), (0, 1)):
                    if 0 <= y + dy < CELL and 0 <= x + dx < CELL:
                        m[y + dy][x + dx] = 3
    else:
        raise ValueError(kind)
    return m


def shrink_center(matrix: list[list[int]]) -> list[list[int]]:
    """Nearest-neighbour 14x14 -> 12x12, centered in the original cell."""
    if len(matrix) != CELL or any(len(r) != CELL for r in matrix):
        raise ValueError("Expected a 14x14 source glyph")
    out = [[0] * CELL for _ in range(CELL)]
    for y in range(TARGET_SIZE):
        sy = round(y * (CELL - 1) / (TARGET_SIZE - 1))
        for x in range(TARGET_SIZE):
            sx = round(x * (CELL - 1) / (TARGET_SIZE - 1))
            out[y + 1][x + 1] = matrix[sy][sx]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("font_texture", nargs="?", default="assets/font/fontTexture.ci2")
    ap.add_argument("--size", type=int, choices=(12, 13, 14), default=12,
                    help="visible artwork size inside each 14x14 cell (default: 12)")
    ap.add_argument("--no-backup", action="store_true",
                    help="do not create the .original backup (not recommended)")
    args = ap.parse_args()

    path = Path(args.font_texture)
    if not path.is_file():
        raise SystemExit(f"Font texture not found: {path}. Run `make extract` first.")
    current = path.read_bytes()
    if len(current) != FONT_BYTES:
        raise SystemExit(f"Expected {FONT_BYTES} bytes, found {len(current)}")

    backup = path.with_name(path.name + ".original")
    if backup.exists():
        original = backup.read_bytes()
        if len(original) != FONT_BYTES:
            raise SystemExit(f"Invalid backup size: {backup}")
    else:
        original = current
        if not args.no_backup:
            backup.write_bytes(original)

    data = bytearray(original)
    matrices = {i: unpack_glyph(original, i) for i in range(GLYPH_COUNT)}

    # Create accented and guillemet glyphs from pristine originals, then resize
    # the full Latin/Spanish/quotation set.
    for char, (code, base_index, kind) in SPANISH_TARGETS.items():
        glyph_index = code - 0x0B
        if not 663 <= glyph_index <= 680:
            raise AssertionError((char, glyph_index))
        if kind.startswith("guillemet_"):
            matrices[glyph_index] = add_mark([[0] * CELL for _ in range(CELL)], kind)
        else:
            matrices[glyph_index] = add_mark(matrices[base_index], kind)

    glyph_indices = {code - 0x0B for code in COMPACT_CODES}
    for char, (code, _base_index, _kind) in SPANISH_TARGETS.items():
        glyph_indices.add(code - 0x0B)

    # For size 12 or 13 the scaled drawing is centered in the unchanged 14x14 cell.
    for idx in sorted(glyph_indices):
        if args.size == 14:
            resized = matrices[idx]
        else:
            size = args.size
            resized = [[0] * CELL for _ in range(CELL)]
            for y in range(size):
                sy = round(y * (CELL - 1) / (size - 1))
                for x in range(size):
                    sx = round(x * (CELL - 1) / (size - 1))
                    pad = (CELL - size) // 2
                    resized[y + pad][x + pad] = matrices[idx][sy][sx]
        start = idx * BYTES_PER_GLYPH
        encoded = pack_glyph(resized)
        data[start:start + len(encoded)] = encoded
        if unpack_glyph(data, idx) != resized:
            raise SystemExit(f"Glyph round-trip failed at index {idx}")

    if len(data) != FONT_BYTES:
        raise AssertionError("Font texture byte length changed")
    path.write_bytes(data)
    print(f"Prepared {len(glyph_indices)} compact Latin/Spanish/quotation glyphs ({args.size}x{args.size} visible) in {path}")
    print(f"Cell records remain 14x14 / 64 bytes; total texture remains {FONT_BYTES} bytes.")
    if not args.no_backup:
        print(f"Original font backup: {backup}")


if __name__ == "__main__":
    main()
