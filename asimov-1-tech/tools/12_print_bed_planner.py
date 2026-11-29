#!/usr/bin/env python3
"""12 — Print-bed planner — LIVE (offline geometry, estimate)
Takes the 273-part teardown index (data/parts.json) and answers:
which printable parts fit a given printer bed (trying all 6 axis-aligned
orientations, flattest first), and how many plates each assembly needs
using a simple shelf packer on bounding-box footprints. Writes a PNG
preview of the plates (stdlib zlib PNG writer, no matplotlib).

Honest limits: sizes are bounding boxes of sim-mesh components, not the
real printable STEP geometry; parts flagged hardware=true are treated as
bought (motors, bearings, fasteners) and skipped; no rotation other than
90-degree swaps; plate count is an upper-bound estimate.
Stdlib only. Usage:
  12_print_bed_planner.py --bed 256 256 256 [--assembly left_leg] [--png out.png]
"""
import argparse, itertools, json, os, struct, sys, zlib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAP = 4.0  # mm spacing between parts on a plate

def load_parts(path=os.path.join(ROOT, "data", "parts.json")):
    with open(path) as f:
        return json.load(f)["parts"]

def best_orientation(size, bed):
    """Return (w, d, h) footprint that fits the bed, lowest height first, or None."""
    bx, by, bz = bed
    fits = []
    for w, d, h in set(itertools.permutations(size)):
        if w <= bx and d <= by and h <= bz:
            fits.append((h, -w * d, w, d))
        elif d <= bx and w <= by and h <= bz:
            fits.append((h, -w * d, d, w))
    if not fits:
        return None
    h, _, w, d = min(fits)
    return (w, d, h)

def pack(items, bed):
    """Shelf packing. items: list of (part_id, w, d). Returns list of plates,
    each a list of (part_id, x, y, w, d)."""
    bx, by = bed[0], bed[1]
    plates = []
    for pid, w, d in sorted(items, key=lambda t: (-t[2], -t[1])):
        placed = False
        for plate in plates:
            for shelf in plate["shelves"]:
                if shelf["x"] + w <= bx and d <= shelf["h"]:
                    plate["parts"].append((pid, shelf["x"], shelf["y"], w, d))
                    shelf["x"] += w + GAP; placed = True; break
            if not placed and plate["top"] + d <= by:
                plate["shelves"].append({"x": w + GAP, "y": plate["top"], "h": d})
                plate["parts"].append((pid, 0.0, plate["top"], w, d))
                plate["top"] += d + GAP; placed = True
            if placed:
                break
        if not placed:
            plates.append({"shelves": [{"x": w + GAP, "y": 0.0, "h": d}],
                           "parts": [(pid, 0.0, 0.0, w, d)], "top": d + GAP})
    return [p["parts"] for p in plates]

def plan(parts, bed, assembly=None):
    sel = [p for p in parts if assembly in (None, p["assembly"])]
    printable = [p for p in sel if not p["hardware"]]
    fit, too_big = [], []
    for p in printable:
        o = best_orientation(p["size_mm"], bed)
        (fit if o else too_big).append((p, o))
    by_asm = {}
    for p, o in fit:
        by_asm.setdefault(p["assembly"], []).append((p["id"], o[0], o[1]))
    plates = {a: pack(items, bed) for a, items in sorted(by_asm.items())}
    return {
        "bed_mm": list(bed), "assembly": assembly or "all",
        "parts_selected": len(sel), "hardware_skipped": len(sel) - len(printable),
        "printable_fit": len(fit), "too_big": [p["id"] for p, _ in too_big],
        "plates_per_assembly": {a: len(v) for a, v in plates.items()},
        "plates_total": sum(len(v) for v in plates.values()),
        "model": "ESTIMATE from sim-mesh bounding boxes; not real print geometry",
        "_plates": plates,
    }

def check_plates(plates, bed):
    """Every placed part inside the bed and no two overlap."""
    for plate in plates:
        for i, (_, x, y, w, d) in enumerate(plate):
            if x < 0 or y < 0 or x + w > bed[0] + 1e-6 or y + d > bed[1] + 1e-6:
                return False
            for (_, x2, y2, w2, d2) in plate[i + 1:]:
                if x < x2 + w2 and x2 < x + w and y < y2 + d2 and y2 < y + d:
                    return False
    return True

def write_png(path, plates, bed, max_plates=8, scale=1.0):
    pw, ph = int(bed[0] * scale), int(bed[1] * scale)
    cols = min(4, max(1, len(plates[:max_plates])))
    rows = (min(len(plates), max_plates) + cols - 1) // cols or 1
    pad = 10
    W, H = cols * (pw + pad) + pad, rows * (ph + pad) + pad
    img = bytearray(b"\x1e\x22\x28" * (W * H))
    def rect(x0, y0, x1, y1, c, fill=True):
        for yy in range(max(0, y0), min(H, y1)):
            for xx in range(max(0, x0), min(W, x1)):
                if fill or yy in (y0, y1 - 1) or xx in (x0, x1 - 1):
                    img[(yy * W + xx) * 3:(yy * W + xx) * 3 + 3] = c
    palette = [b"\xf0\x8a\x24", b"\x4c\xb8\x7a", b"\x5a\x9b\xe0", b"\xd9\x5f\x8b", b"\xe8\xd1\x4a"]
    for n, plate in enumerate(plates[:max_plates]):
        ox, oy = pad + (n % cols) * (pw + pad), pad + (n // cols) * (ph + pad)
        rect(ox, oy, ox + pw, oy + ph, b"\x3a\x40\x4a")
        for (pid, x, y, w, d) in plate:
            x0, y0 = ox + int(x * scale), oy + int(y * scale)
            x1, y1 = x0 + max(1, int(w * scale)), y0 + max(1, int(d * scale))
            rect(x0, y0, x1, y1, palette[pid % len(palette)])
            rect(x0, y0, x1, y1, b"\x10\x10\x10", fill=False)
    raw = b"".join(b"\x00" + bytes(img[r * W * 3:(r + 1) * W * 3]) for r in range(H))
    def chunk(t, data):
        return struct.pack(">I", len(data)) + t + data + struct.pack(">I", zlib.crc32(t + data) & 0xffffffff)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    return W, H

def self_test():
    parts = load_parts(); ok = 0; n = 0
    n += 1; ok += best_orientation([10, 300, 5], (256, 256, 256)) is None          # 300 too long
    n += 1; ok += best_orientation([200, 10, 100], (256, 256, 256)) [2] == 10  # lay flat
    big = plan(parts, (256, 256, 256))
    n += 1; ok += big["printable_fit"] + len(big["too_big"]) + big["hardware_skipped"] == len(parts)
    n += 1; ok += all(check_plates(v, (256, 256, 256)) for v in big["_plates"].values())
    small = plan(parts, (180, 180, 180))
    n += 1; ok += small["printable_fit"] <= big["printable_fit"] and small["plates_total"] >= 1
    n += 1; ok += all(check_plates(v, (180, 180, 180)) for v in small["_plates"].values())
    n += 1; ok += plan(parts, (256, 256, 256), "left_leg")["parts_selected"] > 0
    print(f"12 self-test: {ok}/{n} passed; 256mm bed: {big['printable_fit']} parts fit on "
          f"{big['plates_total']} plates, {len(big['too_big'])} too big")
    return 0 if ok == n else 1

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--bed", type=float, nargs=3, default=[256, 256, 256], metavar=("X", "Y", "Z"))
    p.add_argument("--assembly"); p.add_argument("--png")
    p.add_argument("--self-test", action="store_true"); a = p.parse_args()
    if a.self_test:
        return self_test()
    if min(a.bed) <= 0:
        print(json.dumps({"error": "bed dimensions must be > 0"})); return 1
    r = plan(load_parts(), tuple(a.bed), a.assembly)
    if a.png:
        allp = [pl for v in r["_plates"].values() for pl in v]
        r["png"] = a.png; r["png_px"] = write_png(a.png, allp, a.bed) if allp else None
    r.pop("_plates"); print(json.dumps(r, indent=1)); return 0

if __name__ == "__main__":
    sys.exit(main())
