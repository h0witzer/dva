# DVA: Declared Vector Archive

An open binary format for 2D manufacturing: laser and waterjet cutting, plotting, engraving,
routing, sheet metal flats. It carries geometry, units, operations and losses together, so the
person receiving a file never has to ask the sender what it means. It is meant to replace DXF in
the way 3MF set out to replace STL.

**Status:** draft 0.1, not yet published. The layouts are complete enough to write files (see the
fixture), but no reader is conformant yet, and anything may change.

## The Derek test

A DVA file has to let its recipient answer five questions without contacting the sender:

1. How big is it?
2. What is it made of?
3. Which geometry means cut?
4. What precision was intended?
5. What did the exporter throw away?

If the answer is "ask Derek", the format has failed.

## What is here

| Path | What it is |
|---|---|
| [docs/BINARY-LAYOUT.md](docs/BINARY-LAYOUT.md) | The bytes: container, chunks, tables and every row layout, plus validation rules |
| [docs/CONFORMANCE.md](docs/CONFORMANCE.md) | One format, used one way: equivalence, extension rules and registry, classes of implementation, the conformance suite, and who may claim DVA support |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Eight architectures measured against each other on traced art, stipple, perforation and a mechanical part, and why the draft is built the way it is |
| [tools/dva.py](tools/dva.py) | Reference writer and framing dumper (Python standard library only) |
| [tools/size_model.py](tools/size_model.py) | Writes every drawing in every encoding and prints the size tables |
| [tools/fixtures.py](tools/fixtures.py) | Builds the fixtures and their dumps |
| [fixtures/bracket.dva](fixtures/bracket.dva) | A 120 × 80 mm steel bracket: outline, holes, slot, region, part, cut, bends, fit (2,152 bytes) |
| [fixtures/order.dva](fixtures/order.dva) | A laser order in one export: three parts in 12 ga mild and 12 ga stainless, with quantities, grain and flip rules (2,832 bytes) |

To regenerate: `python tools/size_model.py` for the size tables, `python tools/fixtures.py` for
the fixtures.

## Decisions so far

| Date | Decision |
|---|---|
| 2026-12-05 | Name: **Declared Vector Archive**, extension `.dva`, magic bytes `DVA\0`. |
| 2026-12-05 | The encoding is binary. Traced-raster DXFs of about 90,000 elements are normal input. |
| 2026-12-05 | Kerf cutting, mechanical parts and raster engraving have equal priority. |
| 2026-12-05 | The spec lives in its own repository, not inside any one application. |
| 2026-12-05 | Architecture: typed tables inside the chunk container ([ARCHITECTURE.md](docs/ARCHITECTURE.md), option B). |
| 2026-12-05 | Topology folds into geometry: chains share endpoint vertices, and there is no TOPO chunk. |
| 2026-12-05 | The integer vertex grid stays in 0.1: opt-in, for traced and halftone art. |
| 2026-12-05 | One file holds a whole order: parts as declared objects for nesting, each with its own holes and islands, quantity, stock (overriding the file's default), grain rule and flip rule. |
| 2026-12-05 | Member ids are opt-in, and grouping carries no meaning. |
| 2026-12-05 | The compression codec waits until the rest of the architecture is settled. |
| 2026-12-05 | Licences: Community Specification License 1.0 for the spec, `MIT OR Apache-2.0` for code. |
| 2026-12-05 | One format, used one way: no optional core, the strip test for extensions, a registry with promotion into core, and the name reserved for implementations that pass the conformance suite ([CONFORMANCE.md](docs/CONFORMANCE.md)). |

## Next

- Name the Maintainer, the Editor and the Code of Conduct contacts
  ([GOVERNANCE.md](GOVERNANCE.md), [Notices.md](Notices.md)).
- Build the conformance suite and the lossless text form ([CONFORMANCE.md](docs/CONFORMANCE.md)).
- The 0.2 list: [BINARY-LAYOUT.md](docs/BINARY-LAYOUT.md), section 16.

## Licence and contributing

- The specification is licensed under the [Community Specification License 1.0](COMMUNITY-SPECIFICATION-LICENSE.md):
  free to copy and implement, with royalty-free patent licences from every contributor.
- Code and fixtures are `MIT OR Apache-2.0`.
- Details are in [LICENSE.md](LICENSE.md); how to take part is in [CONTRIBUTING.md](CONTRIBUTING.md)
  and [GOVERNANCE.md](GOVERNANCE.md).
- Opening a pull request is agreement to the contributor terms; there is nothing to sign.

## Origin

DVA began as a joke specification posted on the SolidCraft Discord, "DVA: Derek Van Allen
Drawing Archive", which turned Derek Van Allen's objections to STL and DXF into design
requirements. The joke had the requirements right. The initials stay as a dedication; naming the
format after Derek does not imply his endorsement.
