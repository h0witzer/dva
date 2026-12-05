# Scope

The DVA Working Group develops the Declared Vector Archive (DVA). DVA is an open, versioned file
format for exchanging two-dimensional manufacturing data, together with what is needed to
implement it consistently.

The Scope covers:

- **The encoding**: the file header, chunks, tables and row layouts, integrity checks, compression
  codecs, and a lossless text form of the encoding.
- **The data model**: units and coordinate frame; geometry, including points, straight segments,
  circular and elliptical arcs, rational B-splines, chains, path sets, circle and line sets,
  regions and rasters; topology; identity and references; definitions, instances and patterns;
  embedded assets; previews.
- **Manufacturing intent**: stock and materials; parts and quantities; nesting constraints such as
  grain, rotation and flip rules; operations such as cutting, engraving, scoring, drilling,
  pocketing and marking; kerf and compensation semantics; bends and rolls; fits and tolerances;
  notes.
- **Presentation data**: layers, dimensions, text and paper layouts.
- **Disclosures** of loss and assumption made when files are written, imported or converted.
- **Extensibility**: extension chunks and tables, the extension registry and its promotion process,
  override layers, and documents that record nesting results.
- **Conformance**: validation rules, resource limits, conformance requirements for each class of
  implementation, conformance test files and their expected results.
- **Reference implementations and tools** that read, write, validate, convert or display DVA
  files.

The processes in view include laser, plasma, waterjet and oxy-fuel cutting; knife and drag
cutting; plotting; engraving; routing and milling of two-dimensional and two-and-a-half-dimensional
parts; punching; sheet metal flat patterns; and printing on flat stock.

Outside the Scope: turning manufacturing intent into machine-specific process parameters, and the
format of machine control programs.

Any changes of Scope are not retroactive.
