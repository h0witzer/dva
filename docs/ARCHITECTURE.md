# DVA architecture: the options, measured

The 0.1 concept text proposes chunks of variable-length typed records. This document tests that
proposal against seven other architectures on the drawings DVA has to carry, and explains the
draft in [BINARY-LAYOUT.md](BINARY-LAYOUT.md).

## What the format has to survive

- **High element counts.** DXFs traced from raster images arrive with about 90,000 elements.
  Stipple, halftone and perforation art reaches hundreds of thousands. Files that big are normal
  input, not abuse.
- **Kerf work.** Nominal edges, compensated toolpaths, centreline slits, living hinges, common-line
  cuts and press fits, all with the material side known.
- **Mechanical parts.** Exact curves, stable identity, dimensions that keep their measured values.
- **Raster engraving.** Bitmaps with a physical size, a declared value meaning, and a declared
  dither state.
- **Hostile input.** Every length and count checked; nothing executes on open.
- **Implementable from the spec.** A laser-software vendor writes a reader from the document, not
  by linking one particular library.
- **The Derek test.** How big, what material, which geometry means cut, what precision, what was
  lost: all answered from the file alone.

## How it was measured

[`tools/size_model.py`](../tools/size_model.py) writes four drawings in every encoding below, as
real bytes, then deflates each with zlib level 6 to show what a later codec could win:

- **Traced raster**: a noisy, photo-like bitmap, thresholded and traced along pixel edges, with
  collinear runs merged. That gives 85,048 segments in 11,496 loops, at 0.1 mm per pixel.
- **Stipple**: 200,000 dots of varying radius.
- **Perforation**: a 300 × 200 grid of 3 mm holes at 5 mm pitch, with two bands left solid for
  bends (58,000 holes).
- **Bracket**: a mechanical part with filleted corners, four holes, a slot and two bends,
  written with its part, stock, cut, bends and fit.

The DXF is generous to DXF: entity section only, six decimals with trailing zeros dropped, LF
line ends. A complete file adds the header and symbol tables.

## Results

**Traced raster (85,048 segments, 11,496 loops)**

| Encoding | Bytes | Bytes per element | vs DXF | zlib -6 |
|---|---:|---:|---:|---:|
| DXF, one LINE per segment | 8,992,158 | 105.7 | 1.00x | 735,438 |
| DXF, one LWPOLYLINE per loop | 2,397,301 | 28.2 | 0.27x | 250,522 |
| A  record per entity (0.1 as written) | 4,082,352 | 48.0 | 0.45x | 600,507 |
| A  + TOPO vertices/edges/wires | 11,162,128 | 131.2 | 1.24x | 1,949,001 |
| B  one chain entity per loop, f64 | 2,004,848 | 23.6 | 0.22x | 286,168 |
| B  one chain entity per loop, f64 + segment IDs | 2,685,256 | 31.6 | 0.30x | 423,978 |
| B  one path set, f64 | 1,453,112 | 17.1 | 0.16x | 206,323 |
| B  one path set, grid (i32) | 772,728 | 9.1 | 0.09x | 162,699 |
| C  JSON manifest + binary buffer | 1,832,860 | 21.6 | 0.20x | 252,406 |
| D  SQLite, one row per loop | 1,523,712 | 17.9 | 0.17x | 278,133 |
| D  SQLite + R-tree index | 2,211,840 | 26.0 | 0.25x | 420,620 |

Grid vertices stored as differences from the previous vertex, then deflated: **76,653 bytes**.
That is a tenth of the raw grid path set.

**Stipple (200,000 dots)**

| Encoding | Bytes | Bytes per element | vs DXF | zlib -6 |
|---|---:|---:|---:|---:|
| DXF, one CIRCLE per dot | 20,535,373 | 102.7 | 1.00x | 3,034,457 |
| A  record per entity (0.1 as written) | 8,000,048 | 40.0 | 0.39x | 2,578,552 |
| B  one circle set | 4,800,336 | 24.0 | 0.23x | 1,986,891 |
| B  one circle set + member IDs | 6,400,360 | 32.0 | 0.31x | 2,290,696 |
| C  JSON manifest + binary buffer | 4,800,100 | 24.0 | 0.23x | 1,986,791 |
| D  SQLite, one row per dot | 7,065,600 | 35.3 | 0.34x | 2,714,384 |

**Perforation (58,000 holes on a grid)**

| Encoding | Bytes | Bytes per element | vs DXF | zlib -6 |
|---|---:|---:|---:|---:|
| DXF, one CIRCLE per hole | 5,401,365 | 93.1 | 1.00x | 311,415 |
| A  record per entity (0.1 as written) | 2,320,048 | 40.0 | 0.43x | 274,480 |
| B  one circle set | 1,392,336 | 24.0 | 0.26x | 127,529 |
| B  grid pattern + skip mask | 8,184 | 0.1 | 0.00x | 334 |

**Mechanical bracket (13 curves, 2 bends)**

| Encoding | Bytes | Bytes per element | vs DXF | zlib -6 |
|---|---:|---:|---:|---:|
| DXF entities (layers carry the intent) | 1,014 | 78.0 | 1.00x | 280 |
| A  record per entity, geometry only | 928 | 71.4 | 0.92x | 234 |
| B  tables, geometry + region + part + stock + op + bends + fit | 2,152 | 165.5 | 2.12x | 677 |
| D  SQLite, geometry only | 16,384 | 1,260.3 | 16.16x | 437 |

What the numbers say:

1. **The 0.1 concept as written is no smaller than DXF once it has topology.** One record per
   line segment, plus TOPO vertices, edges and wires, costs 131 bytes a segment against DXF's
   106. Identity and topology per segment are the expense, not the encoding.
2. **Granularity decides size, more than binary versus text.** DXF's own LWPOLYLINE is 41%
   smaller than the 0.1 record stream on traced art. Grouping geometry into collections is what pays.
3. **Under compression, the gap closes.** The deflated DXF LWPOLYLINE (251 KB) sits close to the
   deflated f64 path set (206 KB). Binary's lasting wins are decode cost, random access and
   delta coding (77 KB), not raw size alone.
4. **Small files show fixed overhead.** On the bracket, DVA is a little over twice the DXF entity
   section because it carries a part with its quantity, its stock, the cut, two bends, a fit and
   a region, none of which DXF can express.
   SQLite spends 16 KB on four pages before storing anything.

## The options

### A. Record stream: the 0.1 concept as written

Each chunk is a run of records: type, byte length, id, payload. One record per entity, and the
entities are points, segments, circles, arcs and splines, with topology in a separate chunk.

- **For:** the simplest possible writer; streams naturally; unknown record types skip by length.
- **Against:** per-entity identity and topology on every segment make traced art bigger than DXF
  (131 against 106 bytes a segment). Finding record *n* means scanning. Record headers repeat
  for every circle in a 200,000-dot stipple. Variable-length records make hostile-input checks
  per record rather than per table.
- **Verdict:** keep the container (chunks, skippable by length, `REQUIRED` flag). Replace what
  goes inside it.

### B. Typed tables inside chunks: the draft

Each chunk holds tables. A table has a header (kind, row size, row count) and fixed-width rows.
Geometry lives in pools: vertices, bulges, circles, segments. Entity rows point at ranges in
them, and an entity can be a collection.

- **For:** smallest raw sizes in every high-count case (9.1 bytes a segment for the grid trace,
  24 a dot). Row *n* is at `n × row_size`, so a reader can map a table into memory and index it
  directly. Validation is per table: one multiplication and one bounds check cover 85,000 rows.
  The `row_size` field lets later versions append fields without breaking old readers. Fixed
  rows map one-to-one onto Arrow or NumPy arrays, for anyone who wants them.
- **Against:** the writer must group rows by kind before writing, which is a little more work
  than appending records. Small files carry about 24 bytes of header per table. Writing a stream
  needs each chunk's length up front: buffer it, or seek back and patch.
- **Verdict:** chosen (2026-12-05).

### C. JSON manifest + binary buffers (glTF / GLB style)

A small JSON document describes entities as views into one binary buffer. GLB puts both in one
file.

- **For:** the schema is readable and extensible by adding keys; bulk data stays binary; glTF
  shows it works at scale for meshes.
- **Against:** two parsers, one of them a JSON parser fed untrusted input. The manifest grows
  with the entity count: one JSON object per traced loop adds 380 KB to the trace above. JSON
  numbers need care to round-trip `f64` exactly. Once entities are grouped to keep the manifest
  small, the manifest has become a table header written in JSON.
- **Verdict:** no. Borrow the discipline that every bulk array is a typed view with a count,
  which B already has.

### D. SQLite (the GeoPackage model)

Tables in an SQLite file, as the OGC's GeoPackage does for GIS vectors and raster tiles.

- **For:** proven at millions of features; partial reads; R-tree spatial indexing; a library on
  every platform. The SQLite file format is a Library of Congress recommended storage format for
  datasets. Its varint row encoding stores the tiny loops of traced art compactly (17.9 bytes a
  segment).
- **Against:** nobody writes an SQLite reader from a spec. Adopting D means every reader ships
  SQLite, so the format is defined by one library's file format. A 16 KB floor makes simple
  parts bloated. Opening an untrusted database needs care: SQLite publishes a hardening guide
  for exactly this. Schemas can hold triggers and views, which run SQL on reads and writes, and
  GeoPackage's own R-tree extension relies on triggers. Files are not byte-reproducible, so
  identical drawings do not produce identical files.
- **Verdict:** the strongest runner-up, and the right choice if partial reads of huge files
  became the main need. Not the default. Borrow its R-tree, as an optional index chunk (open for
  0.2).

### E. Schema-compiled serialization (FlatBuffers, Cap'n Proto, Protocol Buffers)

The layout is defined in a schema language, and code is generated for each language.
FlatGeobuf (FlatBuffers features plus a packed Hilbert R-tree) is the precedent at high feature
counts.

- **For:** free code generation in many languages; field-numbered schema evolution; FlatBuffers
  and Cap'n Proto read in place without copying.
- **Against:** the format becomes the toolchain's wire format and follows its versions.
  Protocol Buffers must parse a whole message before reading any of it, and caps a message at
  2 GB. FlatBuffers uses 32-bit offsets by default, which caps a buffer at 2 GB. FlatGeobuf
  works around this with one buffer per feature, and that brings back a per-record overhead like
  A's. Each language's verifier is only as good as its generator.
- **Verdict:** no. Borrow FlatGeobuf's packed Hilbert R-tree for the index chunk.

### F. A columnar standard (Arrow IPC, GeoArrow, GeoParquet)

Geometry as columns with nested offset buffers. A polygon set is offsets into rings, and rings
are offsets into coordinates.

- **For:** the right shape for density, and B's path sets and pools are exactly this. Arrow has
  readers everywhere, including the small nanoarrow C library.
- **Against:** GeoArrow covers only straight-segment geometry: points, line strings, polygons
  and their multi forms. There are no arcs, ellipses or splines, and no rasters, so the
  mechanical half of DVA would be extensions in any case. Parquet is tuned for analytics, with
  row groups and pages.
- **Verdict:** borrow the offset-buffer model, which B uses. Keep B's rows Arrow-shaped, so a
  lossless converter to and from Arrow stays trivial.

### G. Feature-first (the STEP-NC idea)

Store manufacturing features (hole, slot, pocket, bend) and derive the geometry from them.

- **For:** the most intent per byte for mechanical parts.
- **Against:** artwork has no features, and a traced image is only geometry. Deriving geometry
  makes every reader a geometry kernel, and two kernels disagree.
- **Verdict:** no. Geometry is the source of truth, and intent points at it (MFGI).

### H. A package (ZIP / OPC, as 3MF uses)

Separate streams for geometry, assets and metadata inside a ZIP container.

- **For:** standard tools open it; there is a central directory for random access; each stream
  can be compressed separately.
- **Against:** two layers of framing. ZIP's own record of hostile inputs: path traversal through
  entry names (which section 7 of the concept text warns about), decompression bombs,
  inconsistencies between local headers and the central directory. The concept text rejects
  ZIP, and the chunk container provides the same separation with less.
- **Verdict:** no.

## Design decisions inside B

These change the 0.1 concept text and are set out here so they can be argued one at a time.

1. **Topology folds into GEOM.** A chain is an edge: its endpoints are shared vertex indices,
   and joins happen by index, not by coordinates that happen to coincide. The separate TOPO chunk
   goes away. In the concept text, TOPO was optional, so "almost touching is not a topology
   model" was a wish. Here it holds by construction.
2. **An entity may be a collection, and member identity is opt-in.** One id for a traced image,
   a stipple field or a perforation pattern; `MIDS` gives members ids when something refers to
   them. Measured cost of ids on every member: 680 KB on the trace (+34% over the same file
   without them) and 1.6 MB on the stipple (+33%). "Every entity has an id" still holds, but "entity" now means what the writer
   chose to identify.
3. **Two shapes of linework.** `CHN ` is for topology: shared endpoints, regions and common
   lines. `PSET` is for density: packed private vertices, with an `ORIENTED` flag that declares
   the material or fill side. The split was forced by measurement: the trace averages 7.4
   segments per loop, so 56-byte chain rows made up 32% of the file, and the path set is 28%
   smaller.
4. **Compression later, but the field now.** The chunk header has `codec` and `decoded_len` from
   0.1, with 0 the only valid codec. Delta coding plus a general compressor took the grid trace's
   vertex data from 680 KB to 77 KB, so a codec (delta filter plus zstd) is worth specifying
   once the rest of the architecture is settled. 0.1 stays easy to implement.
5. **Integer grid vertices** are optional, at 8 bytes a vertex against 16. Traced and halftone
   art already lives on a grid. The conversion to `f64` is one specified multiplication, so
   every reader gets the same bits.
6. **Geometry carries no process meaning.** Operations, bends and fits point at geometry by id.
   The same file can be cut on one machine and engraved on another. Colours and layers stay in
   DRAW, for people.
7. **Instance transforms are similarities by construction** (a, b, tx, ty, mirror), so no file
   can make a circle an ellipse by scaling it.
8. **Rasters are geometry.** A raster has a placement, a physical size, a value meaning, a
   polarity and a dither state in GEOM. Its pixels sit in ASST.
9. **One flag decides required versus optional.** Chunks and tables both carry `REQUIRED`, set
   by the writer, so the rule for unknown data is the same at every level.
10. **Parts are declared objects for nesting.** A `PART` names its members (regions with their
    holes, island regions, bend lines, engraving), its quantity, its stock (or the file's
    default), its grain rule and whether it may flip. One file holds a whole order in several
    materials. Quantity lives on the part, not the stock, and gauge is a label beside a stated
    thickness ([`fixtures/order.dva`](../fixtures/order.dva)).

## Decision

**B: typed tables inside the chunk container**, with topology folded into GEOM (decided
2026-12-05). From the others it borrows the R-tree index (D, E), offset buffers (F) and
typed-view discipline (C), and it rejects the rest for the reasons above.

## Decided

| Date | Decision |
|---|---|
| 2026-12-05 | Architecture B: typed tables inside the chunk container. |
| 2026-12-05 | Topology folds into GEOM, and there is no TOPO chunk (decision 1). |
| 2026-12-05 | The integer vertex grid stays in 0.1, opt-in per document (decision 5). |
| 2026-12-05 | Member ids are opt-in: a collection has one id, and its members get ids only through `MIDS` (decision 2). Grouping carries no meaning ([CONFORMANCE.md](CONFORMANCE.md), section 2). |
| 2026-12-05 | The compression codec waits until the rest of the architecture is settled; the `codec` field stays reserved at 0 (decision 4). |
| 2026-12-05 | Licences: the Community Specification License 1.0 for the specification, `MIT OR Apache-2.0` for code and fixtures ([LICENSE.md](../LICENSE.md)). |
| 2026-12-05 | Conformance rules, the extension registry and the claim to the name ([CONFORMANCE.md](CONFORMANCE.md)). |

## Next

The work queued for 0.2 is listed in [BINARY-LAYOUT.md](BINARY-LAYOUT.md), section 16, and the
conformance suite in [CONFORMANCE.md](CONFORMANCE.md), section 5.
