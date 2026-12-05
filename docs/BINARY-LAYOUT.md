# DVA 0.1 binary layout (draft)

*Licensed under the [Community Specification License 1.0](../COMMUNITY-SPECIFICATION-LICENSE.md).*

This document gives the exact bytes of a Declared Vector Archive file: the container, the tables
inside each chunk, and every row layout. [ARCHITECTURE.md](ARCHITECTURE.md) explains why it is
built this way and which alternatives were measured.

Tables marked **(written by tools/dva.py)** are produced by the reference writer, and the
fixtures in [`fixtures/`](../fixtures/) use them. The other tables are
specified but not yet exercised by code.

The key words MUST, MUST NOT, SHOULD and MAY are used as in RFC 2119.

## 1. Conventions

| Type | Size | Meaning |
|---|---:|---|
| `u8` `u16` `u32` `u64` | 1, 2, 4, 8 | unsigned integers, little-endian |
| `i32` | 4 | two's-complement signed integer, little-endian |
| `f64` | 8 | IEEE 754 binary64, little-endian. MUST be finite everywhere: NaN and infinities are invalid. |
| `id` | 8 | `u64` entity identity, nonzero. `0` means "no reference". |
| `index` | 8 | `u64` row index into a pool table of the same chunk. `NONE` = `0xFFFFFFFFFFFFFFFF`. |
| `str` | 8 | `u32` byte offset + `u32` byte length into the chunk's `STRS` table; UTF-8, no terminator. Length 0 is the empty string, and its offset MUST be 0. |
| `[n]u8` | n | raw bytes |

- Fields are written one by one at the offsets given. There is no implicit padding.
- Every chunk header and every table header starts at a file offset that is a multiple of 8.
  Padding between them is 0 to 7 zero bytes, and readers MUST reject nonzero padding.
- Row sizes are 1 (byte pools) or multiples of 8, so every `f64` in a file is 8-byte aligned and
  a reader MAY map a table's rows straight into memory.
- Reserved fields MUST be written as zero, and readers MUST ignore them.
- Lengths in model space are in the document's units (section 7); angles are radians; positive
  angles turn counter-clockwise when viewed from +Z.

## 2. File layout

```
offset 0   file header (16 bytes)
           DOCS chunk        required, exactly once, always first
           GEOM chunk        required, exactly once
           DEFS chunk        0 or 1
           ASST chunk        0 or 1
           MFGI chunk        0 or 1
           DRAW chunk        0 or 1
           PREV chunk        0 or 1
           EXTN chunks       0 or more
           DEND chunk        required, exactly once, always last
```

Between DOCS and DEND, chunks MAY appear in any order. A writer SHOULD use the order above.

## 3. File header (16 bytes)

| Offset | Type | Field | Value |
|---:|---|---|---|
| 0 | `[4]u8` | magic | `44 56 41 00` (`DVA` NUL) |
| 4 | `u16` | major | `0` for drafts; `1` from the first published version |
| 6 | `u16` | minor | `1` |
| 8 | `u32` | header_len | `16`. Offset of the first chunk; a later minor version MAY grow the header, and readers skip what they do not know. MUST be a multiple of 8. |
| 12 | `u32` | flags | `0`; reserved |

Readers MUST reject an unknown major version, with a message that names the version.

## 4. Chunk header (32 bytes)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `[4]u8` | type | ASCII chunk code, e.g. `GEOM` |
| 4 | `u16` | flags | bit 0 `REQUIRED`: a reader that does not know this chunk type MUST fail with an unsupported-feature error naming it. Clear: it MAY skip the chunk, and MUST keep its bytes on a lossless save. |
| 6 | `u16` | schema | chunk schema version (`1` for every chunk in 0.1) |
| 8 | `u16` | codec | `0` = stored as is. The only value in 0.1; readers MUST reject others. Reserved now so compression is not a breaking change later (see ARCHITECTURE.md, decision 4). |
| 10 | `u16` | reserved | `0` |
| 12 | `u32` | crc32 | CRC-32 of the stored payload, the variant used by PNG and zlib |
| 16 | `u64` | stored_len | payload bytes in the file, excluding this header and the padding |
| 24 | `u64` | decoded_len | payload bytes after decoding; equal to `stored_len` when `codec` is 0 |

The payload follows the header, then zero padding up to the next multiple of 8.

The `REQUIRED` flag belongs to each chunk instance, so the writer decides. The core chunks are
known to every 0.1 reader, so the flag matters for EXTN chunks and for chunk types added by later
minor versions. Writers set it on DOCS, GEOM and DEND, on DEFS and ASST whenever they are
present (instances and raster pixels are geometry), and on any EXTN chunk without which the
drawing would be wrong.

## 5. Tables

Every chunk except DEND is a sequence of tables, running to the end of the payload.

### Table header (24 bytes)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `[4]u8` | kind | ASCII table code, e.g. `CHN ` (codes shorter than four characters are space-padded) |
| 4 | `u16` | flags | bit 0 `REQUIRED`: a reader that does not know this table kind MUST NOT interpret the chunk |
| 6 | `u16` | reserved | `0` |
| 8 | `u32` | row_size | bytes per row: `1` for byte pools, otherwise a multiple of 8 |
| 12 | `u32` | reserved | `0` |
| 16 | `u64` | row_count | number of rows |

`row_count × row_size` bytes of rows follow, then zero padding to a multiple of 8. Readers MUST
check that the multiplication does not overflow and that the rows end inside the payload.

- Each table kind appears at most once in a chunk. Every pool is therefore unique, and an
  `index` names exactly one row.
- **Rows can grow.** A later minor version MAY append fields to a row and raise `row_size`. A
  reader reads the prefix it knows and skips the rest, and on a lossless save it MUST keep the
  unknown trailing bytes. A row shorter than the layout the reader knows is an error, unless the
  spec gives a default for every missing field.
- `STRS` is the chunk's string pool (`row_size` 1). Strings are referenced by `str` fields from
  rows in the same chunk.
- **Entity tables** are tables whose rows begin with an `id`. **Pools** have no ids. Their rows
  are addressed by `index`, and only from rows of the same chunk.

## 6. Identity and references

- Every `id` is unique across the whole document: every entity table in every chunk, plus every
  `MIDS` entry.
- The rows of each entity table MUST be in strictly ascending `id` order. A reader resolves a
  reference by binary search, and checks uniqueness by comparing neighbours, without building a
  hash table. The order follows from identity; identity never follows from order or offset.
- References between tables and between chunks use `id`. A pool `index` is internal addressing
  inside one chunk. It never identifies anything, and it carries no meaning after a re-save.
- **An entity can be a collection.** A circle set, line set, path set or pattern has one `id`
  for all its members. A member gets its own identity only when the writer adds a `MIDS` array
  for that entity. Granularity is the writer's choice: a mechanical part gives each hole its own
  circle entity, while a traced image is one path set.
- The **lifetime** of an `id`: unique within the file (MUST); kept across re-exports of the same
  design (SHOULD), so two revisions can be compared. Where that persistence comes from is up to
  the exporting application.
- Any reference that names no entity, or names an entity of a kind the field does not allow,
  makes the file invalid.
- **Grouping carries no meaning.** Whether geometry is written as one collection or as several
  entities changes storage, not what gets made. Equivalent files give identical results
  ([CONFORMANCE.md](CONFORMANCE.md), section 2).

## 7. DOCS: document, units, disclosures

DOCS is required, comes first, and holds `STRS`, `DOC `, and optionally `META`, `DISC` and
`XUSE`.

### `DOC ` (64 bytes, exactly one row) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `[16]u8` | uuid | document identity, a random UUID (RFC 9562), kept across revisions of the same design |
| 16 | `u16` | units | `1` = millimetre, `2` = inch. No other values, and no default. |
| 18 | `u16` | reserved | |
| 20 | `u32` | flags | reserved |
| 24 | `f64` | resolution | > 0, in document units: two coordinates closer than this are the same point for every comparison the validator makes. Called "geometric tolerance" in the 0.1 concept text; renamed so it cannot be confused with dimensional tolerance. It never gives anyone permission to move geometry. |
| 32 | `f64` | grid_quantum | ≥ 0. The step of the integer vertex grid (`VI32`). `0` means the document has no grid, and a `VI32` table is then invalid. |
| 40 | `str` | generator | application and version that wrote the file |
| 48 | `str` | title | |
| 56 | `str` | revision | |

**Frame.** Model space is the XY plane of a right-handed frame, viewed from +Z. The face of the
material toward +Z is the **top face**: the face the drawing shows, and the face up on the
machine bed unless an operation says `FROM_BOTTOM`. A bend with a positive angle turns its
flange toward +Z.

### `META` (16 bytes per row)

| Offset | Type | Field |
|---:|---|---|
| 0 | `str` | key (namespaced, e.g. `dc:creator`) |
| 8 | `str` | value |

### `DISC` disclosures (40 bytes per row) (written by tools/dva.py)

What an exporter lost, and what an importer assumed. This table is the answer to the Derek
test's last question. No `DISC` rows means the writer declares that nothing was lost and nothing
was assumed.

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `u16` | kind | see below |
| 2 | `u16` | source | `1` exporter loss, `2` assumption supplied by the user, `3` assumption made by default |
| 4 | `u32` | reserved | |
| 8 | `id` | entity | the entity concerned, or `0` for the whole document |
| 16 | `f64` | deviation | largest geometric deviation introduced, in document units; `0` if not geometric |
| 24 | `str` | message | human-readable account |
| 32 | `u64` | count | how many entities are affected, when `entity` is 0 |

Kinds: `1` curves tessellated, `2` instances expanded, `3` dimensions dropped, `4` precision
reduced, `5` text outlined, `6` metadata dropped, `7` extension dropped, `8` units assumed,
`9` operation assumed (for example a DXF layer name mapped to a cut), `10` scale assumed,
`11` connectivity repaired (endpoints joined within a tolerance), `255` other.

A DXF importer that maps "the red ones are cuts" records kind 9, source 2 or 3. The
conversation still happened, but now it is written down.

### `XUSE` extension manifest (16 bytes per row)

One row for every extension namespace in the file. It MUST be present whenever the file has an
EXTN chunk, so a reader can decide from DOCS alone whether it can read the file
([CONFORMANCE.md](CONFORMANCE.md), section 3.2).

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `str` | namespace | as in the EXTN chunk's `XNS ` row |
| 8 | `u32` | version | as in the `XNS ` row |
| 12 | `u32` | flags | bit 0 `REQUIRED`: equal to the `REQUIRED` flag of that namespace's EXTN chunk |

Every EXTN namespace has exactly one `XUSE` row, and every `XUSE` row has an EXTN chunk.

## 8. GEOM: geometry

GEOM is required and holds the geometric source of truth. It merges the 0.1 concept's GEOM and
TOPO chunks: chains are the topological edges (ARCHITECTURE.md, decision 1).

### 8.1 Vertex pools

**`VF64`** (16 bytes per row) (written by tools/dva.py)

| Offset | Type | Field |
|---:|---|---|
| 0 | `f64` | x |
| 8 | `f64` | y |

**`VI32`** (8 bytes per row) (written by tools/dva.py): vertices on the document grid.

| Offset | Type | Field |
|---:|---|---|
| 0 | `i32` | i |
| 4 | `i32` | j |

The point is (`f64(i) × grid_quantum`, `f64(j) × grid_quantum`): one IEEE multiplication each,
rounded to nearest-even, so every reader gets the same bits. Traced images and halftones already
live on a grid, so this halves their vertex data at no loss. Two grid vertices that share an index
are the same point exactly.

A chain or path set takes all of its vertices from one pool, named by its `GRID` flag. Vertices in
different pools are never the same vertex. A junction between a grid chain and an f64 chain is
therefore an unjoined endpoint, and the validator reports it.

### 8.2 Chains: connected geometry with shared endpoints

A chain is an edge in the topological sense: a run of segments from a start vertex to an end
vertex. Two chains meet only by naming the same vertex index. Coordinates that merely coincide
do not make a join (almost touching is not topology). The interior vertices are private to the
chain and stored contiguously.

**`CHN `** (56 bytes per row, entity) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | bit 0 `CLOSED`; bits 1–2 encoding: `0` POLY, `1` BULGE, `2` MIXED; bit 3 `GRID` (vertices in `VI32`, else `VF64`); bit 31 `DEF_MEMBER` (section 9) |
| 12 | `u32` | seg_count | ≥ 1 |
| 16 | `index` | v_start | |
| 24 | `index` | v_end | equals `v_start` when `CLOSED` |
| 32 | `index` | v_inner_first | the first of `seg_count − 1` contiguous interior vertices; `NONE` when `seg_count` is 1 |
| 40 | `index` | data_first | BULGE: first of `seg_count` rows in `BULG`. MIXED: first of `seg_count` rows in `SEGM`. POLY: `NONE`. |
| 48 | `index` | mids_first | first of `seg_count` segment ids in `MIDS`, or `NONE` |

The vertex sequence is `v_start, inner[0 … seg_count−2], v_end`, and segment *k* runs from vertex
*k* to vertex *k*+1.

- **POLY**: every segment is a straight line.
- **BULGE**: segment *k* is a circular arc with bulge `b = tan(θ/4)`, where θ is the signed
  included angle (positive = counter-clockwise). `b = 0` is a straight line. The endpoints are
  exact, and the centre and radius are derived from them. This is DXF's LWPOLYLINE arc, without
  DXF's ambiguity about arcs under mirroring.
- **MIXED**: segment *k* is described by a `SEGM` row.

A closed POLY chain needs at least 3 segments and a closed BULGE chain at least 2. A closed MIXED
chain of 1 segment is valid only when that segment is a full ellipse (`|sweep| = 2π`).

**`BULG`** (8 bytes per row) (written by tools/dva.py): `f64` bulge.

**`SEGM`** (16 bytes per row)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `u8` | kind | `0` line, `1` circular arc, `2` elliptical arc, `3` spline |
| 1 | `u8` | flags | reserved |
| 2 | `u16` | reserved | |
| 4 | `u32` | reserved | |
| 8 | 8 bytes | param | arc: `f64` bulge. Elliptical arc: `index` into `ELLA`. Spline: `index` into `NRBS`. Line: zero. |

**`ELLA`** (48 bytes per row): an elliptical arc from the segment's start vertex to its end
vertex.

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `f64` | cx | centre |
| 8 | `f64` | cy | |
| 16 | `f64` | mx | major semi-axis vector, from the centre |
| 24 | `f64` | my | |
| 32 | `f64` | ratio | minor / major, 0 < ratio ≤ 1 |
| 40 | `f64` | sweep | signed, 0 < \|sweep\| ≤ 2π, positive counter-clockwise |

The start parameter follows from the start vertex. Both vertices MUST lie on the ellipse within
`resolution`, and the sweep MUST arrive at the end vertex within `resolution`.

**`NRBS`** (40 bytes per row): a clamped rational B-spline segment.

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `u16` | degree | 1 to 31 |
| 2 | `u16` | flags | bit 0 `RATIONAL` |
| 4 | `u32` | ctrl_count | ≥ degree + 1, counting both end vertices |
| 8 | `index` | ctrl_first | first of `ctrl_count − 2` interior control points in `CTRL`; `NONE` when `ctrl_count` is 2 |
| 16 | `index` | knot_first | first of `ctrl_count + degree + 1` knots in `KNOT` |
| 24 | `index` | weight_first | first of `ctrl_count` weights in `WGHT`; `NONE` unless `RATIONAL` |
| 32 | `u64` | reserved | |

- The first and last control points *are* the segment's start and end vertices. They are not
  stored twice, so a spline cannot drift off its own endpoints.
- Splines MUST be clamped: the first `degree + 1` knots are equal, and so are the last
  `degree + 1`. Knots never decrease, and weights are finite and > 0.
- An unclamped spline can be converted to a clamped one exactly by knot insertion, so the
  restriction loses nothing.
- TrueType glyph outlines are degree-2 splines; CFF and cubic Béziers are degree 3.

**`CTRL`** (16 bytes per row): `f64` x, `f64` y. **`KNOT`** and **`WGHT`** (8 bytes per row):
one `f64` each.

### 8.3 Path sets: packed geometry for art

A path set is many paths held by one entity. The vertices are packed and private, and paths do not
share endpoints. This is the shape of traced images, halftone outlines, hatching and engraved
artwork. The traced test image averages 7.4 segments per loop, so a 56-byte chain row per loop
would cost as much as the loop's grid vertices (ARCHITECTURE.md, results).

**`PSET`** (40 bytes per row, entity) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | bit 0 `CLOSED` (every path closed); bits 1–2 encoding: `0` POLY, `1` BULGE (MIXED is not allowed); bit 3 `GRID`; bit 4 `ORIENTED`; bit 31 `DEF_MEMBER` |
| 12 | `u32` | path_count | ≥ 1 |
| 16 | `index` | offs_first | first of `path_count + 1` rows in `OFFS` |
| 24 | `index` | data_first | BULGE: the `BULG` row for the set's first vertex, with one bulge per vertex after it. Otherwise `NONE`. |
| 32 | `index` | mids_first | first of `path_count` path ids in `MIDS`, or `NONE` |

- Path *k* is the vertices `OFFS[k] … OFFS[k+1] − 1` of the chosen pool. The offsets MUST be
  strictly increasing and contiguous, and the last offset MUST NOT pass the end of the pool.
- An open path has one segment fewer than it has vertices, and the bulge stored for its last
  vertex MUST be 0.
- **`ORIENTED`** (requires `CLOSED`) declares that the paths bound a compound region by
  orientation: material, or fill, lies on the left of every path. Outer boundaries run
  counter-clockwise and holes clockwise. Kerf side and fill are then known without a region
  table, and without per-loop overhead.

**`OFFS`** (8 bytes per row) (written by tools/dva.py): `index` into the vertex pool.

### 8.4 Circle sets, line sets, points

**`CIR `** (32 bytes per row, entity) (written by tools/dva.py) and **`LIN `** (same layout)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | bit 31 `DEF_MEMBER` |
| 12 | `u32` | count | ≥ 1 |
| 16 | `index` | first | first of `count` rows in `CIRC` (circles) or `LSEG` (lines) |
| 24 | `index` | mids_first | first of `count` member ids in `MIDS`, or `NONE` |

**`CIRC`** (24 bytes per row) (written by tools/dva.py): `f64` cx, `f64` cy, `f64` r (r > 0).
A full circle, starting at angle 0 and running counter-clockwise.

**`LSEG`** (32 bytes per row) (written by tools/dva.py): `f64` x0, y0, x1, y1. Loose straight
segments that join nothing: hatching, kerf slits, bend lines, scores.

**`PNT `** (32 bytes per row, entity)

| Offset | Type | Field |
|---:|---|---|
| 0 | `id` | id |
| 8 | `u32` | flags (bit 31 `DEF_MEMBER`) |
| 12 | `u32` | reserved |
| 16 | `f64` | x |
| 24 | `f64` | y |

### 8.5 Regions

A region is one outer loop plus any number of hole loops. An island inside a hole is a region of
its own.

**`REG `** (24 bytes per row, entity) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | reserved |
| 12 | `u32` | loop_count | ≥ 1; the first loop MUST be the outer one and the others holes |
| 16 | `index` | loop_first | first of `loop_count` rows in `LOOP` |

**`LOOP`** (16 bytes per row) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `index` | oref_first | first of `oref_count` rows in `OREF` |
| 8 | `u32` | oref_count | ≥ 1 |
| 12 | `u16` | role | `1` outer, `2` hole |
| 14 | `u16` | reserved | |

**`OREF`** (16 bytes per row) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | entity | a `CHN ` chain, or a `CIR ` set with `count` 1 |
| 8 | `u32` | flags | bit 0 `REVERSED`: the loop runs the chain end to start |
| 12 | `u32` | reserved | |

- Consecutive chains in a loop MUST meet at the same vertex index, and the loop MUST close the
  same way. A closed chain or a circle MUST be alone in its loop.
- **Orientation is fixed**: after `REVERSED` is applied, outer loops run counter-clockwise and
  holes clockwise, so material is always on the left. This is what tells CAM the kerf side.
- Two regions MAY use the same chain in opposite directions. That is a **common line**: one cut
  shared by two parts, which DXF cannot tell apart from a duplicate.

### 8.6 Rasters

A raster is placed geometry, not just an attachment. Its pixels live in ASST.

**`RAS `** (104 bytes per row, entity)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | bit 31 `DEF_MEMBER` |
| 12 | `u32` | width | pixels, ≥ 1 |
| 16 | `u32` | height | pixels, ≥ 1 |
| 20 | `u16` | format | `1` 1-bit grey, `2` 8-bit grey, `3` 16-bit grey, `4` 8-bit RGB, `5` 8-bit RGBA |
| 22 | `u16` | meaning | `1` darkness (the shop maps it to power), `2` depth (fraction of `depth_max`), `3` colour (printing), `4` mask |
| 24 | `u8` | polarity | `1` the maximum value marks, `2` zero marks; `0` only for colour |
| 25 | `u8` | dither | `0` none (continuous tone, or line art for 1-bit), `1` dithered by an unknown method, `2` Floyd–Steinberg, `3` ordered, `4` halftone screen, `5` other. Tells the shop not to dither again. |
| 26 | `u8` | transfer | `0` unspecified, `1` linear, `2` sRGB curve |
| 27 | `u8` | reserved | |
| 28 | `u32` | reserved | |
| 32 | 6 × `f64` | a, b, c, d, e, f | pixel-to-model affine map: `x = a·u + b·v + c`, `y = d·u + e·v + f`. (u, v) are pixel-corner coordinates: u to the right, v down, (0, 0) the top-left corner of the top-left pixel. MUST be invertible. Physical size and pixel pitch follow from it, so there is no DPI to guess. |
| 80 | `f64` | depth_max | depth at full value when `meaning` is 2; otherwise 0 |
| 88 | `id` | asset | the `AST ` row holding the pixels |
| 96 | `id` | clip | a `REG ` region or an `ORIENTED` `PSET` that clips the raster; `0` for none |

### 8.7 Member ids

**`MIDS`** (8 bytes per row) (written by tools/dva.py): `id` values for the members of one
collection entity, in member order. Present only for collections whose members something
references: a dimension on one hole of a set, an operation on one path of a trace.

## 9. DEFS: definitions, instances, patterns

When present, DEFS MUST carry `REQUIRED`: its instances are geometry. Entities in GEOM with
`DEF_MEMBER` set are drawn only through definitions. Every one of them MUST belong to at least
one `DEF `.

**Transforms are similarities**: rotation, uniform scale, translation and an optional mirror. The
form makes any other transform impossible to write, so circles stay circles, arcs stay arcs, and
offsetting commutes with placement:

```
if MIRROR: (x, y) <- (x, -y)
(x, y)  <- (a·x − b·y + tx,  b·x + a·y + ty)        a² + b² > 0
```

**`DEF `** (32 bytes per row, entity) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | reserved |
| 12 | `u32` | member_count | ≥ 1 |
| 16 | `index` | member_first | first of `member_count` rows in `MREF` |
| 24 | `str` | name | |

Members are `DEF_MEMBER` entities in GEOM, or instances and patterns from this chunk (nesting). The
nesting depth MUST NOT exceed 8, and cycles are invalid.

**`MREF`** (8 bytes per row) (written by tools/dva.py): `id`.

**`INS `** (56 bytes per row, entity): one placed instance.

| Offset | Type | Field |
|---:|---|---|
| 0 | `id` | id |
| 8 | `u32` | flags: bit 0 `MIRROR` |
| 12 | `u32` | reserved |
| 16 | `id` | def |
| 24 | 4 × `f64` | a, b, tx, ty |

**`PATX`** (48 bytes per row, entity): a pattern from a list of transforms.

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | bit 0 `TRANSLATE_ONLY`: rows are in `XLAT`, otherwise in `XFRM` |
| 12 | `u32` | count | ≥ 1 |
| 16 | `id` | def | |
| 24 | `index` | first | first of `count` rows in `XLAT` or `XFRM` |
| 32 | `index` | mids_first | instance ids in `MIDS`, or `NONE` |
| 40 | `u64` | reserved | |

**`XLAT`** (16 bytes per row): `f64` tx, ty. **`XFRM`** (40 bytes per row): `u32` flags (bit 0
`MIRROR`), `u32` reserved, then `f64` a, b, tx, ty.

**`PATG`** (112 bytes per row, entity) (written by tools/dva.py): a grid pattern with an explicit
skip mask. Perforation, halftone screens and living hinges are grids with holes in them.

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | reserved |
| 12 | `u32` | nu | columns, ≥ 1 |
| 16 | `u32` | nv | rows, ≥ 1 |
| 20 | `u32` | reserved | |
| 24 | `id` | def | |
| 32 | 4 × `f64` | a, b, tx, ty | base similarity transform (no mirror) |
| 64 | 2 × `f64` | du_x, du_y | step between columns |
| 80 | 2 × `f64` | dv_x, dv_y | step between rows |
| 96 | `index` | skip_first | byte offset in `BITS` of a mask of `nu × nv` bits; `NONE` means every cell is present |
| 104 | `index` | mids_first | ids of the present instances in `MIDS`, in cell order; or `NONE` |

- Instance (*i*, *j*) is the base transform followed by a translation of `i·du + j·dv`.
- Cell *k* = `j·nu + i` is absent when bit `k & 7` of byte `k >> 3` is set (LSB first).
- The mask is declared, not computed: no reader has to clip a grid against an outline and
  disagree with another reader about a hole on the boundary.

**`BITS`** (byte pool) (written by tools/dva.py).

## 10. ASST: assets

**`AST `** (80 bytes per row, entity)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | reserved |
| 12 | `u32` | reserved | |
| 16 | `str` | media_type | e.g. `image/png`, `font/otf`, `application/vnd.dva.pixels` |
| 24 | `str` | label | display text only. MUST NOT be used as a file path. |
| 32 | `index` | data_first | byte offset in `BLOB` |
| 40 | `u64` | data_len | |
| 48 | `[32]u8` | sha256 | SHA-256 of the data, or all zero when absent |

**`BLOB`** (byte pool).

**Raw pixels** (`application/vnd.dva.pixels`, draft name): rows from top to bottom, each
`ceil(width × bits_per_pixel / 8)` bytes. 1-bit grey is packed most significant bit first,
16-bit grey is little-endian, and RGB and RGBA are interleaved. A PNG asset MUST have the raster row's width,
height and an equivalent format, or the file is invalid.

## 11. MFGI: manufacturing intent

Geometry carries no process meaning. Operations point at geometry by `id`. Layer names and
colours never define an operation. MFGI's absence means the intent is unspecified. A reader MUST
NOT invent one, and DVA never carries machine settings such as power or speed.

### Stock and parts

One file can be a whole order: parts in several materials and thicknesses, each with its own
quantity, all from one export. Every part is a separate object that the host software nests on
its own.

**`STK `** stock (56 bytes per row, entity) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | bit 0 `HAS_THICKNESS`; bit 1 `DIRECTIONAL` (the material has a grain, roll or finish direction); bit 2 `FINISHED_TOP` (the top face is finished, for example brushed or film-covered, and must stay up); bit 3 `DEFAULT` (the document's default stock) |
| 12 | `u32` | reserved | |
| 16 | `f64` | thickness | in document units |
| 24 | `str` | material | e.g. `Stainless steel 304` |
| 32 | `str` | spec | e.g. `304, #4 brushed, PVC film on top` or `ASTM A1011 CS Type B` |
| 40 | `str` | label | how the shop names it, e.g. `12 ga`. Display only. |
| 48 | `u64` | reserved | |

- At most one stock carries `DEFAULT`. Parts and operations with no stock of their own use it.
- **Gauge is a label, never a definition.** Gauge tables differ by material. Under the
  Manufacturers' Standard Gauge, 12 ga carbon steel is 0.1046 in, while common stainless tables
  put 12 ga at 0.109 in. A stock MUST state its thickness as a number whenever it states a
  gauge.

**`PART`** (64 bytes per row, entity) (written by tools/dva.py): one nestable object.

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | bit 0 `MAY_FLIP`: the part may be nested upside down |
| 12 | `u32` | quantity | how many to make, ≥ 1 |
| 16 | `id` | stock | its `STK `, or `0` for the document's default stock |
| 24 | `f64` | grain | the direction in the drawing that must follow the stock's grain, radians from +X. Used when `rotation` is 1. |
| 32 | `index` | member_first | first of `member_count` entity ids in `MREF` |
| 40 | `u32` | member_count | ≥ 1 |
| 44 | `u16` | rotation | what the nester may do: `0` any rotation, `1` keep `grain` along the stock's grain (0° or 180°), `2` as drawn, `3` multiples of 90° |
| 46 | `u16` | reserved | |
| 48 | `str` | name | |
| 56 | `str` | part_number | |

- **Membership is declared, not inferred.** Its members are everything that makes the part: any
  number of regions, each with its own holes, islands as further regions, engraving, bend lines,
  rasters. A region brings the chains and circles of its loops with it. A nester that reads DXF
  guesses which contours belong together from containment, and islands defeat the guess. Here the
  part says so.
- Members move together as one rigid object. Where the parts sit in the file means nothing for
  manufacturing: the nester places them. Writers SHOULD lay parts out without overlap, so the
  file reads well when viewed.
- An island region inside a hole of the same part is a separate physical piece once cut, unless
  geometry such as bridges joins it to the rest. The validator reports this as information. A
  piece meant to be made on its own belongs in a part of its own.
- **Flipping turns bends round.** A part nested upside down bends the other way. The sign of
  every `BND ` angle on its lines inverts, and its top face becomes the bottom face. A part on a
  `FINISHED_TOP` stock MUST NOT carry `MAY_FLIP`.
- An operation that lists a part applies to every member it can act on: a cut on a part cuts the
  boundaries of all its regions.
- With a `PART` table present, every entity an operation acts on belongs to exactly one part, and
  geometry in no part is not made. The validator reports geometry outside every part. Without a
  `PART` table, the whole document is one part, with quantity unspecified.

**`OP  `** operation (64 bytes per row, entity) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | bit 0 `HAS_DEPTH`; bit 1 `MATERIAL_LEFT`, bit 2 `MATERIAL_RIGHT` (for open geometry with `NOMINAL`); bit 3 `FROM_BOTTOM` (works from the −Z face) |
| 12 | `u16` | kind | `1` cut, `2` engrave line, `3` engrave fill, `4` engrave raster, `5` score, `6` drill, `7` pocket, `8` mark, `9` reference |
| 14 | `u16` | geometry | `1` NOMINAL, `2` COMPENSATED, `3` CENTERLINE; `0` where it does not apply (raster, fill, reference) |
| 16 | `i32` | order | sequence, lowest first; `0` = no required order |
| 20 | `u32` | member_count | |
| 24 | `index` | member_first | first of `member_count` entity ids in `MREF` |
| 32 | `id` | stock | the `STK ` row, or `0` for the stock of the part each member belongs to (or the default stock) |
| 40 | `f64` | depth | when `HAS_DEPTH`; with no depth a cut goes through |
| 48 | `f64` | offset | `COMPENSATED` only: how far the geometry was moved away from the material, for example the exporter's assumed half-kerf |
| 56 | `str` | name | |

**The kerf contract** is the `geometry` field:

- **NOMINAL**: the geometry is the finished edge, and the shop applies its own kerf. The material
  side comes from region orientation, from an `ORIENTED` path set, or from the
  `MATERIAL_LEFT` or `MATERIAL_RIGHT` flag on open geometry. A NOMINAL cut whose material side
  cannot be found this way is invalid.
- **COMPENSATED**: the geometry is already a toolpath for one machine, and `offset` says by how
  much. The file admits it.
- **CENTERLINE**: the tool centre follows the geometry, and the kerf *is* the feature: slits,
  kerf bending and living hinges, scores, single-line engraving. Open paths are expected here.

Members may be any entity: a region, a path set, a circle set, a pattern of 50,000 holes. An
entity in two cut operations is reported as a warning.

**`BND `** bend (64 bytes per row, entity) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | reserved |
| 12 | `u16` | method | `0` unspecified, `1` K-factor, `2` bend allowance, `3` bend deduction |
| 14 | `u16` | reserved | |
| 16 | `id` | line | the bend centre line: a `LIN ` set of one, or an open `CHN ` |
| 24 | `f64` | angle | signed; positive turns the flange toward +Z |
| 32 | `f64` | inner_radius | |
| 40 | `f64` | value | the K-factor, allowance or deduction the flat was made with |
| 48 | `id` | stock | `0` for the stock of the part the line belongs to |
| 56 | `u64` | reserved | |

**`FIT `** fit intent (48 bytes per row, entity) (written by tools/dva.py)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | reserved |
| 12 | `u16` | kind | `1` clearance, `2` transition, `3` interference (descriptive; the band below is what counts) |
| 14 | `u16` | reserved | |
| 16 | `id` | feature | the edge or hole the fit is on |
| 24 | `id` | mate | the mating feature, or `0` for a part outside this file |
| 32 | `f64` | min | smallest finished gap, in document units (negative = interference) |
| 40 | `f64` | max | largest finished gap |

The geometry stays nominal, and the fit says where the finished gap must land. The shop
compensates for its own kerf, instead of the designer baking one laser's kerf into the drawing.

**`NOTE`** (24 bytes per row, entity): `id` id, `id` target (`0` = the document), `str` text.

**`MREF`** (8 bytes per row) (written by tools/dva.py): `id`.

**From SolidCraft's DXF profile roles.** SolidCraft's DXF export (upstream PR #20404) sorts what
it writes into ten roles, then encodes them as layer names, colours and linetypes. In DVA each
role becomes data:

| DXF profile role | In DVA |
|---|---|
| `outline`, `cut` | `OP` cut, NOMINAL, on the part's `REG ` |
| `cut_text` | `OP` cut on the outlined glyph geometry (section 12) |
| `etch` | `OP` engrave line or mark; depth in `depth` |
| `bend_up`, `bend_down` | `BND `, with the sign of `angle` |
| `bend_notes` | not geometry: derived from `BND ` by whoever draws them |
| `pockets` | `OP` pocket with `depth` and `FROM_BOTTOM`, replacing `MILL_TOP_Z0.000000_TO_1.000000_MM` in a layer name |
| `perforation` | `OP` cut on a `PATG` or `PATX` pattern |
| `roll` | open item: rolls need a record of their own (start, end, radius) |

## 12. DRAW: presentation (sketch)

DRAW is for people, not for machines. Nothing in it changes what gets made. The layouts below are
a first cut. Paper layouts (called "sheet layouts" in the 0.1 concept text, renamed because a
sheet is stock) are deferred to 0.2.

**`LAYR`** (40 bytes per row, entity): `id` id, `u32` flags, `u32` rgba colour, `str` name,
`index` member_first (into `MREF`), `u32` member_count, `u32` reserved. Presentation only.

**`DIM `** (80 bytes per row, entity)

| Offset | Type | Field | Meaning |
|---:|---|---|---|
| 0 | `id` | id | |
| 8 | `u32` | flags | reserved |
| 12 | `u16` | kind | `1` linear X, `2` linear Y, `3` aligned, `4` radius, `5` diameter, `6` angle |
| 14 | `u16` | reserved | |
| 16 | `id` | ref_a | measured entity (or a member id from `MIDS`) |
| 24 | `id` | ref_b | second entity, or `0` |
| 32 | `f64` | value | the measured value at export. Validators re-measure it and report a mismatch beyond `resolution`. |
| 40 | `f64` | tol_lo | lower deviation |
| 48 | `f64` | tol_hi | upper deviation |
| 56 | 2 × `f64` | text_x, text_y | text position |
| 72 | `str` | display | override text, or empty. It never replaces `value`. |

**`TEXT`** (80 bytes per row, entity): `id` id, `u32` flags, `u32` reserved, `str` string,
`id` font (an `AST ` font, or `0`), `str` family, `f64` height, `f64` x, `f64` y, `f64` angle,
`id` outline (the GEOM entity holding the glyph outlines, or `0` for an annotation only).

**Text rule.** Text that is cut or engraved MUST be outlined in GEOM: splines for glyph curves,
and a path set for single-line fonts. A `TEXT` row MAY keep the string and font so the text can
be edited, but manufacturing never depends on rendering a font. This ends the SHX font problem.

## 13. PREV, EXTN, DEND

**PREV**: `STRS`, `BLOB` and one **`PRV `** row (32 bytes): `str` media_type, `u32` width,
`u32` height, `index` data_first, `u64` data_len. A preview is a picture, not evidence that the
drawing is valid.

**EXTN**: `STRS`, one **`XNS `** row (16 bytes): `str` namespace, `u32` version, `u32`
reserved. Every other table in the chunk is defined by that namespace. The rules are in
[CONFORMANCE.md](CONFORMANCE.md), section 3:

- **Namespaces** are registered names (`vnd.<organisation>.<name>`, `ext.<name>`, `dva.<name>`)
  or, while experimental, any unregistered name such as a URL.
- **Extension data attaches to core entities.** An attachment table's rows begin with
  `target`, the `id` of the entity they belong to (`0` for the document), in ascending order of
  `target`. Byte pools are allowed only when referenced from such rows.
- **`REQUIRED` means the chunk changes what gets made.** A reader that does not know a required
  namespace MUST refuse the file and name it. Optional extensions MUST NOT carry manufacturing
  intent, and removing them leaves an equivalent file (the strip test).
- A reader MUST keep an optional chunk it does not know on a lossless save, or tell the user
  before saving without it.
- Every EXTN chunk is listed in the DOCS `XUSE` manifest.

**DEND** (16-byte payload, no tables): `u64` chunk_count (chunks before DEND), `u64` reserved.
A file that ends without DEND, or whose count is wrong, is truncated or spliced, and readers MUST
reject it.

## 14. Validation

A validator works in this order and reports every problem it finds, not only the first.

1. **Framing**: magic, version, header length, chunk alignment and bounds, CRC, codec, DEND count,
   chunk cardinality, DOCS first, every EXTN chunk matched by an `XUSE` row with the same
   `REQUIRED` flag.
2. **Tables**: header bounds and overflow, row sizes, duplicate kinds, padding, unknown `REQUIRED`
   tables.
3. **Values**: every `f64` finite, enums in range, strings valid UTF-8 and in bounds, `units` and
   `resolution` valid, `VI32` only with a grid.
4. **Identity**: ids nonzero, ascending within each table, unique across the document, every
   reference resolved to an allowed kind.
5. **Pools**: every `index` and every `first + count` in range, with checked addition.
6. **Geometry**: chain closure, loop joins by vertex index, loop orientation, path-set offsets,
   ellipse and spline consistency, clamped knots, positive weights, invertible raster maps,
   pattern masks the right size, definition nesting and cycles.
7. **Intent**: every NOMINAL cut has a material side; bends reference lines; fits reference
   features; at most one `DEFAULT` stock; no `MAY_FLIP` on a `FINISHED_TOP` stock; with parts
   present, every entity an operation acts on belongs to exactly one part.
8. **Warnings** (reported, not rejected): endpoints within `resolution` that do not share a
   vertex (unjoined), overlapping or duplicate segments, an entity in two cut operations,
   regions that would fall free, geometry outside every part.

**Resource limits.** Readers MUST enforce limits and reject a file that exceeds one, with a
message naming it. They never truncate. Suggested defaults, configurable: file 4 GiB; rows per
table 2³²; pattern instances per file 2³²; raster pixels 2³⁰ per raster; definition nesting 8.
Opening a file never executes anything in it.

## 15. Worked examples

### The bracket

[`fixtures/bracket.dva`](../fixtures/bracket.dva) is a 120 × 80 mm bracket in 2 mm steel, 10 off:

- an outline with four 5 mm corner radii (a closed BULGE chain)
- four Ø6.6 holes, each its own circle entity
- a 30 × 8 slot (a closed BULGE chain) with a clearance fit
- two bend lines
- one region, one part, one cut, two bends

Its dump, from [`fixtures/bracket.dump.txt`](../fixtures/bracket.dump.txt):

```
DVA 0.1  header 16 B  file 2152 B
@16        DOCS  required  schema 1  160 B  crc ok
           STRS         45 x B
           DOC           1 x 64 B rows
           -> units mm, resolution 1e-06, grid quantum 0
@208       GEOM  required  schema 1  1208 B  crc ok
           VF64         12 x 16 B rows
           BULG         12 x 8 B rows
           CHN           2 x 56 B rows
           CIRC          4 x 24 B rows
           CIR           4 x 32 B rows
           LSEG          2 x 32 B rows
           LIN           2 x 32 B rows
           OREF          6 x 16 B rows
           LOOP          6 x 16 B rows
           REG           1 x 24 B rows
@1448      MFGI  optional  schema 1  624 B  crc ok
           STRS         59 x B
           STK           1 x 56 B rows
           MREF          4 x 8 B rows
           PART          1 x 64 B rows
           OP            1 x 64 B rows
           BND           2 x 64 B rows
           FIT           1 x 48 B rows
@2104      DEND  required  schema 1  16 B  crc ok
```

The Derek test, answered from this file alone:

| Question | Where the answer is |
|---|---|
| How big is it? | `DOC ` units (mm) and the geometry |
| What is it made of? | the default `STK `: cold-rolled steel, ASTM A1008, 2 mm; `PART` asks for 10 |
| Which geometry means cut? | `OP ` cut, NOMINAL, on the part; material side from loop orientation |
| What precision was intended? | `DOC ` resolution 1 µm; `FIT ` 0.2–0.5 mm on the slot; bends at K 0.44 |
| What did the exporter throw away? | no `DISC` rows: the writer declares nothing lost |

### A laser order in one file

[`fixtures/order.dva`](../fixtures/order.dva) is a whole order in inches, from one export. It
uses two stocks:

- `12 ga` mild steel: 0.1046 in, ASTM A1011 CS Type B, the default
- `12 ga` 304 stainless: 0.1094 in, #4 brushed with film on top, so `DIRECTIONAL` and
  `FINISHED_TOP`

and three parts:

| Part | Stock | Quantity | Geometry | Nesting rules |
|---|---|---:|---|---|
| Gusset, `GUS-3` | default (12 ga mild) | 24 | triangle with a lightening hole | any rotation, may flip |
| Mount plate, `MNT-43` | default (12 ga mild) | 10 | plate, four holes, two bend lines | any rotation, no flip (flipping would invert its bends) |
| Cover, `CVR-64` | 12 ga stainless | 4 | an outline with a window, plus an island region inside the window | grain along its length (0° or 180°), no flip (film side up) |

One cut operation lists the three parts. The shop's software groups the parts by stock, takes the
quantities from the parts, and nests each part as one object. Nothing about the order lives in an
email.

```
DVA 0.1  header 16 B  file 2832 B
@16        DOCS  required  schema 1  176 B  crc ok
           STRS         60 x B
           DOC           1 x 64 B rows
           -> units in, resolution 1e-05, grid quantum 0
@224       GEOM  required  schema 1  1624 B  crc ok
           VF64         19 x 16 B rows
           CHN           5 x 56 B rows
           CIRC          5 x 24 B rows
           CIR           5 x 32 B rows
           OREF         10 x 16 B rows
           LOOP         10 x 16 B rows
           REG           4 x 24 B rows
           LSEG          2 x 32 B rows
           LIN           2 x 32 B rows
@1880      MFGI  optional  schema 1  872 B  crc ok
           STRS        159 x B
           STK           2 x 56 B rows
           MREF          9 x 8 B rows
           PART          3 x 64 B rows
           OP            1 x 64 B rows
           BND           2 x 64 B rows
@2784      DEND  required  schema 1  16 B  crc ok
```

## 16. Open for 0.2

- A codec, once the rest of the architecture is settled: delta coding of grid vertices plus zstd
  (ARCHITECTURE.md, decision 4).
- Override layers: a stronger layer, such as a shop's nest and machine data, overrides rows of a
  weaker one by `id` without editing it. One mechanism only, not USD's full composition.
- One machine-readable schema file for every table, from which the layout tables in this
  document, the reference library's structures and the validator's bounds checks are generated.
- The lossless text form and the conformance suite ([CONFORMANCE.md](CONFORMANCE.md),
  sections 5 and 6).
- An optional `IDX ` chunk: a packed Hilbert R-tree over entity bounds, borrowed from FlatGeobuf,
  for viewers and nesting on very large files.
- Nested sheets: a document that records a nester's output (sheet size, part placements,
  remnants) as instances of the parts in an order file.
- Rolls, paper layouts, dimension styles, hatch patterns as definitions.
- Conformance files to start the suite: a large traced file, a living-hinge panel, a press-fit
  bracket, a grayscale photo engraving, and known-bad inputs for validators.
- Registration of the media types and of the `.dva` extension.
