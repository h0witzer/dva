# SPDX-License-Identifier: MIT OR Apache-2.0
"""Encodes the same drawings as DXF and as each candidate DVA architecture, and prints the sizes.

    python tools/size_model.py    # the tables quoted in docs/ARCHITECTURE.md

Every encoding is really written (bytes, not arithmetic), then deflated with zlib level 6 to show
what a later codec could win. DXF is the entity section only, written generously: six decimals,
trailing zeros dropped, LF line ends, no header or tables.
"""
import io
import json
import math
import os
import random
import sqlite3
import struct
import sys
import tempfile
import uuid
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dva  # noqa: E402

PX = 0.1  # mm per pixel of the traced image (254 dpi)


def fixed_doc(**kw):
    """A document with a fixed UUID, so every run writes the same bytes."""
    return dva.Doc(doc_uuid=uuid.UUID(int=1), **kw)


# ---- workloads ------------------------------------------------------------------------------
DELTA_NOTE = []


def traced_loops(w=675, h=480, seed=7):
    """A noisy photo-like bitmap, thresholded and traced pixel edge by pixel edge, collinear runs
    merged: the 'DXF that started as a raster image'. Loops are integer pixel corners, filled
    area on the left (outer loops CCW, holes CW)."""
    rnd = random.Random(seed)
    waves = [(rnd.uniform(0.01, 0.07), rnd.uniform(0.01, 0.07), rnd.uniform(0, 6.283), rnd.uniform(0.4, 1.0))
             for _ in range(6)]
    filled = bytearray(w * h)
    for j in range(h):
        for i in range(w):
            v = sum(a * math.sin(fx * i + fy * j + ph) for fx, fy, ph, a in waves)
            filled[j * w + i] = v + rnd.uniform(-0.7, 0.7) > 0.4

    def f(i, j):
        return 0 <= i < w and 0 <= j < h and filled[j * w + i]

    out = {}
    for j in range(h):
        for i in range(w):
            if not filled[j * w + i]:
                continue
            if not f(i, j - 1):
                out.setdefault((i, j), []).append((i + 1, j))
            if not f(i + 1, j):
                out.setdefault((i + 1, j), []).append((i + 1, j + 1))
            if not f(i, j + 1):
                out.setdefault((i + 1, j + 1), []).append((i, j + 1))
            if not f(i - 1, j):
                out.setdefault((i, j + 1), []).append((i, j))
    loops = []
    while out:
        start = next(iter(out))
        loop, prev, cur = [start], None, start
        while True:
            nexts = out[cur]
            nxt = nexts[0]
            if len(nexts) > 1 and prev is not None:  # saddle: take the left turn
                dx, dy = cur[0] - prev[0], cur[1] - prev[1]
                for cand in nexts:
                    if dx * (cand[1] - cur[1]) - dy * (cand[0] - cur[0]) > 0:
                        nxt = cand
            nexts.remove(nxt)
            if not nexts:
                del out[cur]
            prev, cur = cur, nxt
            if cur == start:
                break
            loop.append(cur)
        n = len(loop)
        corners = [loop[k] for k in range(n)
                   if (loop[k][0] - loop[k - 1][0]) * (loop[(k + 1) % n][1] - loop[k][1])
                   - (loop[k][1] - loop[k - 1][1]) * (loop[(k + 1) % n][0] - loop[k][0]) != 0]
        loops.append(corners)
    return loops


def stipple(n=200_000, seed=11):
    rnd = random.Random(seed)
    return [(round(rnd.uniform(0, 400), 3), round(rnd.uniform(0, 300), 3), round(rnd.uniform(0.1, 0.6), 3))
            for _ in range(n)]


PERF = dict(nu=300, nv=200, pitch=5.0, r=1.5, origin=(10.0, 10.0))


def perforation():
    """A 300 x 200 grid of 3 mm holes at 5 mm pitch, with two 5-column bands left solid for bends."""
    skip = {(i, j) for i in list(range(100, 105)) + list(range(200, 205)) for j in range(PERF["nv"])}
    ox, oy = PERF["origin"]
    holes = [(ox + i * PERF["pitch"], oy + j * PERF["pitch"], PERF["r"])
             for j in range(PERF["nv"]) for i in range(PERF["nu"]) if (i, j) not in skip]
    return holes, skip


# ---- DXF ------------------------------------------------------------------------------------
def num(v):
    s = ("%.6f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


class Dxf:
    def __init__(self):
        self.out, self.h = [], 0x100

    def g(self, code, val):
        self.out.append("%3d\n%s\n" % (code, val))

    def ent(self, kind, sub, layer):
        self.h += 1
        for c, v in ((0, kind), (5, "%X" % self.h), (330, "1F"), (100, "AcDbEntity"), (8, layer), (100, sub)):
            self.g(c, v)

    def line(self, x0, y0, x1, y1, layer="0"):
        self.ent("LINE", "AcDbLine", layer)
        for c, v in ((10, x0), (20, y0), (30, 0), (11, x1), (21, y1), (31, 0)):
            self.g(c, num(v))

    def circle(self, x, y, r, layer="0"):
        self.ent("CIRCLE", "AcDbCircle", layer)
        for c, v in ((10, x), (20, y), (30, 0), (40, r)):
            self.g(c, num(v))

    def lwpoly(self, pts, closed, bulges=None, layer="0"):
        self.ent("LWPOLYLINE", "AcDbPolyline", layer)
        self.g(90, len(pts))
        self.g(70, 1 if closed else 0)
        for k, (x, y) in enumerate(pts):
            self.g(10, num(x))
            self.g(20, num(y))
            if bulges and bulges[k]:
                self.g(42, num(bulges[k]))

    def bytes(self):
        return ("  0\nSECTION\n  2\nENTITIES\n" + "".join(self.out) + "  0\nENDSEC\n  0\nEOF\n").encode()


# ---- architecture A: one variable-length record per entity (the 0.1 concept as written) ------
REC_LINE, REC_CIRCLE, REC_ARC, REC_VERTEX, REC_EDGE, REC_WIRE = 1, 2, 3, 10, 11, 12


class Rec:
    """type u32, record length u32, id u64, payload. File header and one chunk header added."""

    def __init__(self):
        self.buf, self.id = bytearray(), 0

    def rec(self, rtype, payload):
        self.id += 1
        self.buf += struct.pack("<IIQ", rtype, 16 + len(payload), self.id) + payload
        return self.id

    def line(self, x0, y0, x1, y1):
        return self.rec(REC_LINE, struct.pack("<4d", x0, y0, x1, y1))

    def circle(self, x, y, r):
        return self.rec(REC_CIRCLE, struct.pack("<3d", x, y, r))

    def arc(self, cx, cy, r, a0, a1):
        return self.rec(REC_ARC, struct.pack("<5d", cx, cy, r, a0, a1))

    def bytes(self, chunks=1):
        return bytes(16 + 32 * chunks) + bytes(self.buf)


def rec_loops(loops, scale, topo):
    r = Rec()
    for lp in loops:
        n = len(lp)
        pts = [(x * scale, y * scale) for x, y in lp]
        geo = [r.line(*pts[k], *pts[(k + 1) % n]) for k in range(n)]
        if topo:
            vs = [r.rec(REC_VERTEX, struct.pack("<2d", *p)) for p in pts]
            edges = [r.rec(REC_EDGE, struct.pack("<3Q", geo[k], vs[k], vs[(k + 1) % n])) for k in range(n)]
            r.rec(REC_WIRE, struct.pack("<Q%dQ" % n, n, *edges))
    return r.bytes(2 if topo else 1)


# ---- architecture C: glTF-style JSON manifest + binary buffer (GLB framing) ------------------
def glb(manifest, buffer):
    js = json.dumps(manifest, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    buffer += bytes(-len(buffer) % 4)
    total = 12 + 8 + len(js) + 8 + len(buffer)
    return (struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
            + struct.pack("<II", len(buffer), 0x004E4942) + buffer)


# ---- architecture D: SQLite (GeoPackage-style) -----------------------------------------------
def sqlite_file(schema, inserts):
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "m.sqlite")
        c = sqlite3.connect(path)
        c.execute("PRAGMA page_size=4096")
        c.executescript(schema)
        for sql, rows in inserts:
            c.executemany(sql, rows)
        c.commit()
        c.execute("VACUUM")
        c.close()
        with open(path, "rb") as f:
            return f.read()


def bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


# ---- the measurements -----------------------------------------------------------------------
def measure_traced(rows):
    loops = traced_loops()
    nseg = sum(len(lp) for lp in loops)
    label = f"Traced raster ({nseg:,} segments, {len(loops):,} loops)"

    d = Dxf()
    for lp in loops:
        n = len(lp)
        for k in range(n):
            (x0, y0), (x1, y1) = lp[k], lp[(k + 1) % n]
            d.line(x0 * PX, y0 * PX, x1 * PX, y1 * PX)
    rows.append((label, "DXF, one LINE per segment", nseg, d.bytes()))
    d = Dxf()
    for lp in loops:
        d.lwpoly([(x * PX, y * PX) for x, y in lp], True)
    rows.append((label, "DXF, one LWPOLYLINE per loop", nseg, d.bytes()))

    rows.append((label, "A  record per entity (0.1 as written)", nseg, rec_loops(loops, PX, False)))
    rows.append((label, "A  + TOPO vertices/edges/wires", nseg, rec_loops(loops, PX, True)))

    for name, grid, ids in (("B  one chain entity per loop, f64", False, False),
                            ("B  one chain entity per loop, f64 + segment IDs", False, True)):
        doc = fixed_doc()
        for lp in loops:
            doc.chain([(x * PX, y * PX) for x, y in lp], closed=True, segment_ids=ids)
        rows.append((label, name, nseg, doc.to_bytes()))
    for name, grid in (("B  one path set, f64", False), ("B  one path set, grid (i32)", True)):
        doc = fixed_doc(grid_quantum=PX if grid else 0.0)
        doc.path_set(loops if grid else [[(x * PX, y * PX) for x, y in lp] for lp in loops],
                     grid=grid, oriented=True)
        rows.append((label, name, nseg, doc.to_bytes()))
    deltas = []
    for lp in loops:
        px, py = 0, 0
        for x, y in lp:
            deltas += (x - px, y - py)
            px, py = x, y
    DELTA_NOTE.append(f"Traced raster, path set on the grid with each vertex stored as the difference "
                      f"from the previous one, then zlib -6: "
                      f"{len(zlib.compress(struct.pack('<%di' % len(deltas), *deltas), 6)):,} bytes of "
                      f"vertex data.")

    ents, buf, first = [], bytearray(), 0
    for k, lp in enumerate(loops):
        ents.append({"id": k + 1, "chain": [first, len(lp)], "closed": 1})
        buf += struct.pack("<%dd" % (2 * len(lp)), *[c * PX for p in lp for c in p])
        first += len(lp)
    rows.append((label, "C  JSON manifest + binary buffer", nseg,
                 glb({"dva": "0.1", "units": "mm", "entities": ents}, buf)))

    blobs = [(k + 1, 1, struct.pack("<%dd" % (2 * len(lp)), *[c * PX for p in lp for c in p]))
             for k, lp in enumerate(loops)]
    rows.append((label, "D  SQLite, one row per loop", nseg,
                 sqlite_file("CREATE TABLE chain(id INTEGER PRIMARY KEY, flags INTEGER, verts BLOB);",
                             [("INSERT INTO chain VALUES (?,?,?)", blobs)])))
    idx = [(k + 1, *[c * PX for c in bbox(lp)]) for k, lp in enumerate(loops)]
    rows.append((label, "D  SQLite + R-tree index", nseg,
                 sqlite_file("CREATE TABLE chain(id INTEGER PRIMARY KEY, flags INTEGER, verts BLOB);"
                             "CREATE VIRTUAL TABLE chain_idx USING rtree(id, minx, maxx, miny, maxy);",
                             [("INSERT INTO chain VALUES (?,?,?)", blobs),
                              ("INSERT INTO chain_idx VALUES (?,?,?,?,?)", idx)])))


def measure_stipple(rows):
    dots = stipple()
    label = f"Stipple ({len(dots):,} dots)"
    d = Dxf()
    for c in dots:
        d.circle(*c)
    rows.append((label, "DXF, one CIRCLE per dot", len(dots), d.bytes()))
    r = Rec()
    for c in dots:
        r.circle(*c)
    rows.append((label, "A  record per entity (0.1 as written)", len(dots), r.bytes()))
    for name, ids in (("B  one circle set", False), ("B  one circle set + member IDs", True)):
        doc = fixed_doc()
        doc.circles(dots, member_ids=ids)
        rows.append((label, name, len(dots), doc.to_bytes()))
    rows.append((label, "C  JSON manifest + binary buffer", len(dots),
                 glb({"dva": "0.1", "units": "mm", "entities": [{"id": 1, "circles": [0, len(dots)]}]},
                     bytearray(struct.pack("<%dd" % (3 * len(dots)), *[v for c in dots for v in c])))))
    rows.append((label, "D  SQLite, one row per dot", len(dots),
                 sqlite_file("CREATE TABLE dot(id INTEGER PRIMARY KEY, x REAL, y REAL, r REAL);",
                             [("INSERT INTO dot VALUES (?,?,?,?)", [(k + 1, *c) for k, c in enumerate(dots)])])))


def measure_perforation(rows):
    holes, skip = perforation()
    label = f"Perforation ({len(holes):,} holes on a grid)"
    d = Dxf()
    for c in holes:
        d.circle(*c)
    rows.append((label, "DXF, one CIRCLE per hole", len(holes), d.bytes()))
    r = Rec()
    for c in holes:
        r.circle(*c)
    rows.append((label, "A  record per entity (0.1 as written)", len(holes), r.bytes()))
    doc = fixed_doc()
    doc.circles(holes)
    rows.append((label, "B  one circle set", len(holes), doc.to_bytes()))
    doc = fixed_doc()
    hole = doc.circles([(0.0, 0.0, PERF["r"])], def_member=True)
    hdef = doc.define("hole 3 mm", [hole])
    ox, oy = PERF["origin"]
    doc.grid_pattern(hdef, PERF["nu"], PERF["nv"], (1.0, 0.0, ox, oy), (PERF["pitch"], 0.0),
                     (0.0, PERF["pitch"]), skip)
    rows.append((label, "B  grid pattern + skip mask", len(holes), doc.to_bytes()))


from fixtures import HOLES, OUTLINE, OUTLINE_BULGES, SLOT, SLOT_BULGES, bracket_doc  # noqa: E402


def measure_bracket(rows):
    label = "Mechanical bracket (13 curves, 2 bends)"
    d = Dxf()
    d.lwpoly(OUTLINE, True, OUTLINE_BULGES, "CUT")
    for x, y in HOLES:
        d.circle(x, y, 3.3, "CUT")
    d.lwpoly(SLOT, True, SLOT_BULGES, "CUT")
    for y in (20, 60):
        d.line(0, y, 120, y, "BEND_UP")
    rows.append((label, "DXF entities (layers carry the intent)", 13, d.bytes()))
    r = Rec()
    for k, (cx, cy) in zip(range(0, 8, 2), ((115, 5), (115, 75), (5, 75), (5, 5))):
        r.line(*OUTLINE[k], *OUTLINE[k + 1])
        a0 = (k // 2 - 1) * math.pi / 2
        r.arc(cx, cy, 5, a0, a0 + math.pi / 2)
    for x, y in HOLES:
        r.circle(x, y, 3.3)
    r.line(45, 36, 75, 36), r.arc(75, 40, 4, -math.pi / 2, math.pi / 2)
    r.line(75, 44, 45, 44), r.arc(45, 40, 4, math.pi / 2, 3 * math.pi / 2)
    r.line(0, 20, 120, 20), r.line(0, 60, 120, 60)
    rows.append((label, "A  record per entity, geometry only", 13, r.bytes()))
    rows.append((label, "B  tables, geometry + region + part + stock + op + bends + fit", 13, bracket_doc().to_bytes()))
    rows.append((label, "D  SQLite, geometry only", 13, sqlite_file(
        "CREATE TABLE chain(id INTEGER PRIMARY KEY, verts BLOB, bulges BLOB);"
        "CREATE TABLE circle(id INTEGER PRIMARY KEY, x REAL, y REAL, r REAL);"
        "CREATE TABLE line(id INTEGER PRIMARY KEY, x0 REAL, y0 REAL, x1 REAL, y1 REAL);",
        [("INSERT INTO chain VALUES (?,?,?)",
          [(1, struct.pack("<16d", *[c for p in OUTLINE for c in p]), struct.pack("<8d", *OUTLINE_BULGES)),
           (2, struct.pack("<8d", *[c for p in SLOT for c in p]), struct.pack("<4d", *SLOT_BULGES))]),
         ("INSERT INTO circle VALUES (?,?,?,?)", [(k + 3, x, y, 3.3) for k, (x, y) in enumerate(HOLES)]),
         ("INSERT INTO line VALUES (?,?,?,?,?)", [(7, 0, 20, 120, 20), (8, 0, 60, 120, 60)])])))


def report(rows):
    out = io.StringIO()
    current = None
    for label, name, n, data in rows:
        if label != current:
            if current is not None:
                out.write("\n")
            current = label
            base = len(data)
            out.write(f"**{label}**\n\n| Encoding | Bytes | Bytes per element | vs DXF | zlib -6 |\n"
                      "|---|---:|---:|---:|---:|\n")
        z = len(zlib.compress(data, 6))
        out.write(f"| {name} | {len(data):,} | {len(data) / n:,.1f} | {len(data) / base:.2f}x | {z:,} |\n")
    return out.getvalue()


def main():
    rows = []
    measure_traced(rows)
    measure_stipple(rows)
    measure_perforation(rows)
    measure_bracket(rows)
    print(report(rows))
    for note in DELTA_NOTE:
        print(note)


if __name__ == "__main__":
    main()
