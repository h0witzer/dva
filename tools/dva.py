# SPDX-License-Identifier: MIT OR Apache-2.0
"""DVA (Declared Vector Archive) 0.1 draft: reference writer and framing dumper.

Writes the container, DOCS, GEOM, DEFS and MFGI tables exactly as docs/BINARY-LAYOUT.md lays
them out, so the layout is tested by code rather than only described. Standard library only.

`dump` checks framing (magic, CRC, alignment, bounds, row sizes, DEND count); it is not the
geometry validator the spec calls for.

    python tools/dva.py dump fixtures/bracket.dva
"""
import struct
import sys
import uuid
import zlib

MAGIC = b"DVA\x00"
MAJOR, MINOR = 0, 1
HEADER_LEN = 16
NONE = 0xFFFF_FFFF_FFFF_FFFF
REQUIRED = 1

MM, INCH = 1, 2

# Entity flags (GEOM). Bit 31 on every entity table: placed only through DEFS.
CLOSED = 1 << 0
ENC_POLY, ENC_BULGE, ENC_MIXED = 0 << 1, 1 << 1, 2 << 1
GRID = 1 << 3
ORIENTED = 1 << 4  # PSET: closed paths bound a compound region, material (or fill) on the left
DEF_MEMBER = 1 << 31

LOOP_OUTER, LOOP_HOLE = 1, 2
OREF_REVERSED = 1

# MFGI
OP_CUT, OP_ENGRAVE_LINE, OP_ENGRAVE_FILL, OP_ENGRAVE_RASTER, OP_SCORE = 1, 2, 3, 4, 5
OP_DRILL, OP_POCKET, OP_MARK, OP_REFERENCE = 6, 7, 8, 9
GEOM_NA, GEOM_NOMINAL, GEOM_COMPENSATED, GEOM_CENTERLINE = 0, 1, 2, 3
OPF_HAS_DEPTH, OPF_MATERIAL_LEFT, OPF_MATERIAL_RIGHT, OPF_FROM_BOTTOM = 1, 2, 4, 8
BEND_UNSPECIFIED, BEND_K_FACTOR, BEND_ALLOWANCE, BEND_DEDUCTION = 0, 1, 2, 3
STK_HAS_THICKNESS, STK_DIRECTIONAL, STK_FINISHED_TOP, STK_DEFAULT = 1, 2, 4, 8
PART_MAY_FLIP = 1
ROT_FREE, ROT_GRAIN_AXIS, ROT_FIXED, ROT_RIGHT_ANGLES = 0, 1, 2, 3
FIT_CLEARANCE, FIT_TRANSITION, FIT_INTERFERENCE = 1, 2, 3

# DOCS disclosures
DISC_EXPORTER_LOSS, DISC_ASSUMED_BY_USER, DISC_ASSUMED_BY_DEFAULT = 1, 2, 3


def pad8(b):
    return b + b"\x00" * (-len(b) % 8)


class Strs:
    """A chunk's STRS byte pool; equal strings share bytes."""

    def __init__(self):
        self.buf = bytearray()
        self.seen = {}

    def ref(self, s):
        if not s:
            return (0, 0)
        if s not in self.seen:
            data = s.encode("utf-8")
            self.seen[s] = (len(self.buf), len(data))
            self.buf += data
        return self.seen[s]


def table(kind, row_size, rows, required=True):
    assert len(kind) == 4 and (row_size == 1 or row_size % 8 == 0) and len(rows) % row_size == 0
    flags = REQUIRED if required else 0
    hdr = struct.pack("<4sHHIIQ", kind.encode("ascii"), flags, 0, row_size, 0, len(rows) // row_size)
    return hdr + pad8(bytes(rows))


def chunk(ctype, payload, required, schema=1):
    crc = zlib.crc32(payload) & 0xFFFFFFFF
    flags = REQUIRED if required else 0
    hdr = struct.pack("<4sHHHHIQQ", ctype.encode("ascii"), flags, schema, 0, 0, crc, len(payload), len(payload))
    return hdr + pad8(payload)


class Tables:
    """The tables of one chunk, written in the order first used, STRS first."""

    def __init__(self):
        self.t = {}
        self.strs = Strs()

    def add(self, kind, row_size, data, required=True):
        entry = self.t.setdefault(kind, [row_size, bytearray(), required])
        assert entry[0] == row_size, kind
        first = len(entry[1]) // row_size
        entry[1] += data
        return first

    def s(self, text):
        return self.strs.ref(text)

    def empty(self):
        return not any(e[1] for e in self.t.values())

    def payload(self):
        out = bytearray()
        if self.strs.buf:
            out += table("STRS", 1, self.strs.buf)
        for kind, (rs, data, req) in self.t.items():
            if data:
                out += table(kind, rs, data, req)
        return bytes(out)


def _pack_pts(fmt1, pts):
    flat = [c for p in pts for c in p]
    return struct.pack("<%d%s" % (len(flat), fmt1), *flat)


class Doc:
    def __init__(self, units=MM, resolution=1e-6, grid_quantum=0.0, title="",
                 generator="dva.py 0.1-draft", revision="", doc_uuid=None):
        self.units, self.resolution, self.grid_quantum = units, resolution, grid_quantum
        self.title, self.generator, self.revision = title, generator, revision
        self.doc_uuid = doc_uuid or uuid.uuid4()
        self.next_id = 1
        self.geom, self.defs, self.mfgi = Tables(), Tables(), Tables()
        self.disc = []

    def new_id(self):
        i = self.next_id
        self.next_id += 1
        return i

    # ---- GEOM -------------------------------------------------------------------------------
    def vertices(self, pts, grid=False):
        """Adds vertices to VF64 (or VI32 on the document grid); returns the first index."""
        if not pts:
            return NONE
        if grid:
            assert self.grid_quantum > 0
            return self.geom.add("VI32", 8, _pack_pts("i", pts))
        return self.geom.add("VF64", 16, _pack_pts("d", pts))

    def chain(self, pts, closed=False, bulges=None, grid=False, def_member=False, segment_ids=False):
        """A chain through pts. Closed: pts does not repeat the first point."""
        seg = len(pts) if closed else len(pts) - 1
        assert seg >= 1
        v_start = self.vertices([pts[0]], grid)
        inner = pts[1:] if closed else pts[1:-1]
        v_inner = self.vertices(inner, grid)
        v_end = v_start if closed else self.vertices([pts[-1]], grid)
        flags = (CLOSED if closed else 0) | (GRID if grid else 0) | (DEF_MEMBER if def_member else 0)
        data = NONE
        if bulges is not None:
            assert len(bulges) == seg
            flags |= ENC_BULGE
            data = self.geom.add("BULG", 8, struct.pack("<%dd" % seg, *bulges))
        cid = self.new_id()
        mids = self._member_ids(seg) if segment_ids else NONE
        self.geom.add("CHN ", 56, struct.pack("<QIIQQQQQ", cid, flags, seg, v_start, v_end, v_inner, data, mids))
        return cid

    def path_set(self, paths, closed=True, bulges=None, grid=False, oriented=False, path_ids=False,
                 def_member=False):
        """Many paths as one entity, vertices packed and private (no shared endpoints).
        bulges: one list per path, aligned with its vertices (segment k starts at vertex k)."""
        offs, first = [], None
        for p in paths:
            v = self.vertices(p, grid)
            first = v if first is None else first
            offs.append(v)
        end = first + sum(len(p) for p in paths)
        offs_first = self.geom.add("OFFS", 8, struct.pack("<%dQ" % (len(offs) + 1), *offs, end))
        flags = ((CLOSED if closed else 0) | (GRID if grid else 0) | (ORIENTED if oriented else 0)
                 | (DEF_MEMBER if def_member else 0))
        data = NONE
        if bulges is not None:
            flags |= ENC_BULGE
            flat = [b for bl in bulges for b in bl]
            data = self.geom.add("BULG", 8, struct.pack("<%dd" % len(flat), *flat))
        pid = self.new_id()
        mids = self._member_ids(len(paths)) if path_ids else NONE
        self.geom.add("PSET", 40, struct.pack("<QIIQQQ", pid, flags, len(paths), offs_first, data, mids))
        return pid

    def _member_ids(self, n, tables=None):
        tables = tables or self.geom
        ids = [self.new_id() for _ in range(n)]
        return tables.add("MIDS", 8, struct.pack("<%dQ" % n, *ids))

    def circles(self, circs, member_ids=False, def_member=False):
        first = self.geom.add("CIRC", 24, _pack_pts("d", circs))
        cid = self.new_id()
        mids = self._member_ids(len(circs)) if member_ids else NONE
        flags = DEF_MEMBER if def_member else 0
        self.geom.add("CIR ", 32, struct.pack("<QIIQQ", cid, flags, len(circs), first, mids))
        return cid

    def lines(self, segs, member_ids=False, def_member=False):
        first = self.geom.add("LSEG", 32, _pack_pts("d", segs))
        lid = self.new_id()
        mids = self._member_ids(len(segs)) if member_ids else NONE
        flags = DEF_MEMBER if def_member else 0
        self.geom.add("LIN ", 32, struct.pack("<QIIQQ", lid, flags, len(segs), first, mids))
        return lid

    def region(self, outer, holes=()):
        """outer and each hole: a list of (entity id, reversed) forming one closed loop."""
        loops = [(outer, LOOP_OUTER)] + [(h, LOOP_HOLE) for h in holes]
        loop_rows = bytearray()
        for refs, role in loops:
            first = self.geom.add("OREF", 16, b"".join(
                struct.pack("<QII", eid, OREF_REVERSED if rev else 0, 0) for eid, rev in refs))
            loop_rows += struct.pack("<QIHH", first, len(refs), role, 0)
        loop_first = self.geom.add("LOOP", 16, loop_rows)
        rid = self.new_id()
        self.geom.add("REG ", 24, struct.pack("<QIIQ", rid, 0, len(loops), loop_first))
        return rid

    # ---- DEFS -------------------------------------------------------------------------------
    def define(self, name, members):
        first = self.defs.add("MREF", 8, struct.pack("<%dQ" % len(members), *members))
        did = self.new_id()
        self.defs.add("DEF ", 32, struct.pack("<QIIQII", did, 0, len(members), first, *self.defs.s(name)))
        return did

    def grid_pattern(self, def_id, nu, nv, base, du, dv, skip=(), instance_ids=False):
        """Instance (i, j) = translate(i*du + j*dv) after base (a, b, tx, ty); skip holds absent (i, j)."""
        skip_first = NONE
        if skip:
            bits = bytearray((nu * nv + 7) // 8)
            for i, j in skip:
                k = j * nu + i
                bits[k >> 3] |= 1 << (k & 7)
            skip_first = self.defs.add("BITS", 1, bits)
        pid = self.new_id()
        mids = self._member_ids(nu * nv - len(set(skip)), self.defs) if instance_ids else NONE
        self.defs.add("PATG", 112, struct.pack("<QIIIIQ", pid, 0, nu, nv, 0, def_id)
                      + struct.pack("<4d2d2d", *base, *du, *dv) + struct.pack("<QQ", skip_first, mids))
        return pid

    # ---- MFGI -------------------------------------------------------------------------------
    def stock(self, material, thickness=None, spec="", label="", directional=False, finished_top=False,
              default=False):
        """A stock. label (e.g. '12 ga') is display text; thickness is the definition."""
        flags = ((STK_HAS_THICKNESS if thickness is not None else 0) | (STK_DIRECTIONAL if directional else 0)
                 | (STK_FINISHED_TOP if finished_top else 0) | (STK_DEFAULT if default else 0))
        sid = self.new_id()
        m = self.mfgi
        self.mfgi.add("STK ", 56, struct.pack("<QIId", sid, flags, 0, thickness or 0.0)
                      + struct.pack("<6IQ", *m.s(material), *m.s(spec), *m.s(label), 0))
        return sid

    def part(self, name, members, quantity, stock=0, rotation=ROT_FREE, grain=0.0, may_flip=False,
             part_number=""):
        """A nestable object: its members move together. stock 0 = the document's default stock."""
        first = self.mfgi.add("MREF", 8, struct.pack("<%dQ" % len(members), *members))
        pid = self.new_id()
        m = self.mfgi
        self.mfgi.add("PART", 64, struct.pack("<QIIQdQIHH", pid, PART_MAY_FLIP if may_flip else 0, quantity,
                                              stock, grain, first, len(members), rotation, 0)
                      + struct.pack("<4I", *m.s(name), *m.s(part_number)))
        return pid

    def op(self, kind, geom, members, order=0, stock=0, depth=None, offset=0.0, name="", material_side=None):
        flags = OPF_HAS_DEPTH if depth is not None else 0
        flags |= {None: 0, "left": OPF_MATERIAL_LEFT, "right": OPF_MATERIAL_RIGHT}[material_side]
        first = self.mfgi.add("MREF", 8, struct.pack("<%dQ" % len(members), *members))
        oid = self.new_id()
        self.mfgi.add("OP  ", 64, struct.pack("<QIHHiIQQdd", oid, flags, kind, geom, order, len(members), first,
                                              stock, depth or 0.0, offset) + struct.pack("<II", *self.mfgi.s(name)))
        return oid

    def bend(self, line, angle, inner_radius, method=BEND_UNSPECIFIED, value=0.0, stock=0):
        bid = self.new_id()
        self.mfgi.add("BND ", 64, struct.pack("<QIHHQdddQQ", bid, 0, method, 0, line, angle, inner_radius,
                                              value, stock, 0))
        return bid

    def fit(self, feature, lo, hi, mate=0, kind=FIT_CLEARANCE):
        fid = self.new_id()
        self.mfgi.add("FIT ", 48, struct.pack("<QIHHQQdd", fid, 0, kind, 0, feature, mate, lo, hi))
        return fid

    # ---- DOCS and the file ------------------------------------------------------------------
    def disclose(self, kind, source, entity=0, deviation=0.0, message="", count=0):
        self.disc.append((kind, source, entity, deviation, message, count))

    def to_bytes(self):
        d = Tables()
        d.add("DOC ", 64, struct.pack("<16sHHIdd", self.doc_uuid.bytes, self.units, 0, 0, self.resolution,
                                      self.grid_quantum)
              + struct.pack("<6I", *d.s(self.generator), *d.s(self.title), *d.s(self.revision)))
        for kind, source, entity, dev, msg, count in self.disc:
            d.add("DISC", 40, struct.pack("<HHIQdIIQ", kind, source, 0, entity, dev, *d.s(msg), count))
        chunks = [chunk("DOCS", d.payload(), True), chunk("GEOM", self.geom.payload(), True)]
        if not self.defs.empty():
            chunks.append(chunk("DEFS", self.defs.payload(), True))
        if not self.mfgi.empty():
            chunks.append(chunk("MFGI", self.mfgi.payload(), False))
        dend = chunk("DEND", struct.pack("<QQ", len(chunks), 0), True)
        return struct.pack("<4sHHII", MAGIC, MAJOR, MINOR, HEADER_LEN, 0) + b"".join(chunks) + dend

    def save(self, path):
        data = self.to_bytes()
        with open(path, "wb") as f:
            f.write(data)
        return len(data)


# ---- framing dump ---------------------------------------------------------------------------
class DvaError(Exception):
    pass


def dump(data, out=sys.stdout):
    def need(cond, msg):
        if not cond:
            raise DvaError(msg)

    need(len(data) >= HEADER_LEN and data[:4] == MAGIC, "not a DVA file (magic)")
    _, major, minor, hlen, _ = struct.unpack_from("<4sHHII", data, 0)
    need(major == MAJOR, f"unsupported major version {major}")
    need(hlen >= HEADER_LEN and hlen % 8 == 0, "bad header length")
    print(f"DVA {major}.{minor}  header {hlen} B  file {len(data)} B", file=out)
    off, n_chunks, seen_dend = hlen, 0, False
    while off < len(data):
        need(not seen_dend, "bytes after DEND")
        need(off % 8 == 0 and off + 32 <= len(data), f"truncated chunk header at {off}")
        ctype, cflags, schema, codec, _, crc, slen, dlen = struct.unpack_from("<4sHHHHIQQ", data, off)
        p0 = off + 32
        need(slen <= len(data) - p0, f"chunk {ctype!r} overruns the file")
        need(codec == 0 and dlen == slen, "codec other than 0 in a 0.1 file")
        payload = data[p0:p0 + slen]
        crc_ok = (zlib.crc32(payload) & 0xFFFFFFFF) == crc
        name = ctype.decode("ascii", "replace")
        req = "required" if cflags & REQUIRED else "optional"
        print(f"@{off:<9} {name}  {req:8}  schema {schema}  {slen} B  crc {'ok' if crc_ok else 'BAD'}", file=out)
        need(crc_ok, f"CRC mismatch in {name}")
        if name == "DEND":
            (count, _) = struct.unpack_from("<QQ", payload, 0)
            need(count == n_chunks, f"DEND says {count} chunks, file has {n_chunks}")
            seen_dend = True
        else:
            n_chunks += 1
            _dump_tables(name, payload, out, need)
        off = p0 + slen + (-slen % 8)
    need(seen_dend, "no DEND: file is truncated")


def _dump_tables(chunk_name, p, out, need):
    t = 0
    tables = {}
    while t < len(p):
        need(t + 24 <= len(p), f"{chunk_name}: truncated table header")
        kind, tflags, _, rs, _, rc = struct.unpack_from("<4sHHIIQ", p, t)
        k = kind.decode("ascii", "replace")
        need(rs == 1 or (rs and rs % 8 == 0), f"{chunk_name}/{k}: bad row size {rs}")
        size = rs * rc
        need(size <= len(p) - t - 24, f"{chunk_name}/{k}: rows overrun the chunk")
        need(k not in tables, f"{chunk_name}/{k}: table appears twice")
        tables[k] = p[t + 24:t + 24 + size]
        unit = "B" if rs == 1 else f"{rs} B rows"
        print(f"           {k}  {rc:>9} x {unit}", file=out)
        t += 24 + size + (-size % 8)
    if chunk_name == "DOCS" and "DOC " in tables:
        _, units, _, _, res, q = struct.unpack_from("<16sHHIdd", tables["DOC "], 0)
        print(f"           -> units {'mm' if units == MM else 'in' if units == INCH else units}, "
              f"resolution {res:g}, grid quantum {q:g}", file=out)


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "dump":
        with open(sys.argv[2], "rb") as f:
            try:
                dump(f.read())
            except DvaError as e:
                sys.exit(f"invalid: {e}")
    else:
        sys.exit(__doc__)
