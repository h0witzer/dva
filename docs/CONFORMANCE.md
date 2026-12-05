# DVA conformance (draft)

*Licensed under the [Community Specification License 1.0](../COMMUNITY-SPECIFICATION-LICENSE.md).*

A format is only as good as its least careful implementation. 3MF has a sound core and an
official reference library, yet in practice the part every program reads the same way is a mesh
with units. Each slicer keeps its real project data in private files and attributes inside the
package, and nothing tests whether two programs agree on what a file means. This document sets out
the rules that stop DVA going the same way, and what an implementation must do to say it supports
DVA.

## 1. Principles

1. **The core covers what it takes to make the part.** Geometry, parts, quantities, stock, kerf,
   bends, fits and rasters are all core. When implementers keep reaching for an extension to say
   something, the core is missing it, and the next minor version adds it.
2. **There is no optional core.** A conforming reader handles every core table. Implementations
   differ in what they *do* with a file (section 4), never in what they parse.
3. **The strip test.** Optional extensions never change what gets made (section 3.3).
4. **One meaning per construct; grouping means nothing.** Equivalent files must give identical
   results (section 2).
5. **Disclose, never ignore.** A writer records what it lost or assumed (`DISC`). A reader that
   cannot act on something tells the user. An editor that cannot keep something tells the user
   before saving.
6. **Round trips are lossless.** What an editor does not change survives byte for byte.

## 2. Equivalence

DVA offers more than one way to write the same thing, so that dense artwork and precise mechanical
parts can each be stored efficiently: a chain or a path set, one circle set or several circle
entities, a grid pattern or a list of circles, grid or `f64` vertices. Those choices are about
storage, not meaning.

Two files are **equivalent** when, after normalisation, they define the same parts with the same
quantities and stock, the same geometry within the larger of their two `resolution` values, and
the same operations, bends, fits and notes on that geometry. Normalisation:

- expands every collection into its members: circle sets into circles, line sets into segments,
  path sets into paths, patterns and instances into placed copies
- expands chains and paths into segments. Straight lines written as POLY, as a bulge of 0 or as a
  `SEGM` line are the same.
- converts grid vertices to their `f64` values
- starts every closed loop at its smallest vertex (by x, then y). Where a closed loop starts
  carries no meaning; DVA does not record pierce points.
- gives each part the default stock when it has none of its own
- compares references by what they point at, not by id values

Orientation is not normalised away. A loop's direction gives the material side, so reversing it
changes the meaning.

A conforming reader MUST produce the same result from equivalent files. The reference library
provides normalisation, and the conformance suite contains the same drawing written several ways
with one expected result.

## 3. Extensions

### 3.1 Extensions attach to core entities

Extension data lives in EXTN chunks as typed tables, never in loose files. An **attachment table**
has rows that begin with `target`, the `id` of the core entity the row belongs to (`0` for the
whole document), in ascending order of `target`. A vendor that needs to keep its own application
state, such as a project blob, attaches it to the entity or document it belongs to.

A reader can therefore always say what carries extension data ("part 12 carries data from
`vnd.example.laser` that this program does not understand"), keep that data on save, and show it
to the user. The idea comes from USD's applied schemas, which attach a registered bundle of
properties to an object and list the bundles on the object.

### 3.2 The manifest

The DOCS table `XUSE` lists every extension namespace in the file, its version, and whether it is
required (BINARY-LAYOUT.md, section 7). A reader decides from the manifest, before parsing any
geometry, whether it can read the file, and names what it cannot.

### 3.3 Required means it changes what gets made

An EXTN chunk carries `REQUIRED` exactly when its content changes what gets made.

- **Optional extensions** may carry application state, user-interface state and machine settings
  such as power and speed. They MUST NOT carry manufacturing intent.
- **The strip test**: removing every optional EXTN chunk from a file leaves a file equivalent to
  the original (section 2).
- Intent the core cannot express goes in a **required** extension. A reader that does not know it
  refuses the file and names the namespace, so the file is openly incompatible rather than
  quietly different.
- Moving intent into an optional extension, or writing in an extension what the core can already
  express, makes a writer non-conforming.

### 3.4 Registry and promotion

Namespaces are registered in this repository and move through stages modelled on AOUSD's schema
process for OpenUSD: prototype, published proposal, cross-industry review, standard.

| Stage | Namespace | Entry | Required in a conformant file? |
|---|---|---|---|
| Experimental | any unregistered name, such as a URL | none | no |
| Vendor | `vnd.<organisation>.<name>` | a pull request to the registry | no |
| Multi-vendor | `ext.<name>` | a written proposal and two independent implementations | no |
| Ratified | `dva.<name>` | Working Group approval after review, with conformance files | yes |
| Core | a core table | promotion in a minor version | (core) |

- When a second organisation needs what a vendor extension does, the extension moves to
  multi-vendor. Two vendor copies of the same idea are not registered.
- Ratified extensions are candidates for the core in the next minor version.
- Because extensions are attachment tables keyed by `id`, promoting one into the core moves the
  table and gives it a core kind code. Nothing has to be remodelled. Older readers keep
  preserving it as an extension.

A file whose required extensions are not all ratified is a valid DVA file, but not a conformant
one.

## 4. Classes of implementation

| Class | Examples | Must |
|---|---|---|
| Validator | `dva validate`, upload checks at a fabrication service | Run every check in BINARY-LAYOUT.md section 14; report every problem, not only the first; reject every file in the known-bad set with the expected class of error. |
| Reader | viewers, file browsers, previewers | Parse every core table; display all geometry; refuse unknown required extensions by name; report the optional extensions present. |
| Manufacturing reader | CAM, nesting, quoting, machine software | Everything a reader does, plus act on parts, quantities, stock, operations and the kerf contract, bends and fits; tell the user about anything it cannot act on. |
| Writer | CAD and drawing exporters, tracers, generators | Produce files that pass validation and the strip test; use the core for everything the core can express; record every loss and assumption in `DISC`; keep the ids of identified things across re-exports. |
| Editor | drawing editors, nesting tools that re-save | Be a reader and a writer; keep unchanged content byte for byte, including unknown chunks, unknown tables and unknown trailing row bytes; list anything it cannot keep to the user before saving. |
| Converter | DXF, SVG or PDF import and export | Be a writer; record every assumption, such as units or a layer-to-operation mapping, as `DISC` with source "assumed by user" or "assumed by default"; record every loss on export. |

An implementation may belong to several classes, and it claims each separately.

## 5. The conformance suite

The suite will live in `conformance/`. Every expected result is data in the lossless text form
(section 6), not prose, so two implementations are compared with each other mechanically.

| Set | Contents | Who runs it |
|---|---|---|
| `valid/` | files covering every table and every flag, each with its expected normalised parts, geometry and operations | readers |
| `equivalent/` | groups of files that write the same drawing differently, each group with one expected result | readers |
| `invalid/` | known-bad files: truncation, overflow, bad CRC, broken references, unclosed or wrongly oriented loops, NaN, and so on, each with its expected class of error | validators |
| `roundtrip/` | files with unknown chunks, unknown tables and unknown trailing row bytes | editors |
| `writer/` | reference designs described in neutral terms, with the expected result after normalisation | writers and converters |

Implementations run the suite themselves and submit their results by pull request to a public
results list, giving the implementation, its version, the spec version and the class.

**Status**: not built yet. [`fixtures/`](../fixtures/) holds two example files, and the current
dump checks framing only.

## 6. The lossless text form

The lossless text form is a text encoding of the same data. Every chunk, table and row maps to
text and back. Converting binary to text and back gives the identical bytes, as USD's text and
binary encodings convert into each other.

- It prints every field, including reserved fields. Unknown tables and unknown trailing row bytes
  appear as hexadecimal.
- It prints each `f64` in its shortest form that reads back to the same bits.
- It exists for reviewing conformance files and spec changes in pull requests, for comparing
  files, and for writing test files by hand.
- It is not an exchange format. DVA files are exchanged in binary.

The reference tools will provide it. Conformance files and their expected results are reviewed in
it.

## 7. Claiming DVA support

Only an implementation that passes the suite for its class, at a stated version of the
specification, may claim "DVA support", "reads DVA", "writes DVA" or "DVA conformant". The claim
names the version and the class, for example "DVA 0.1 manufacturing reader".

The licences let anyone implement, adapt and fork the specification. They grant no rights to the
name (Community Specification License, Section 5), so the name is reserved for implementations
that conform. The results list is how anyone checks a claim. A registered trademark may follow if
it is needed, in the way Khronos ties the Vulkan name to passing its conformance tests.
