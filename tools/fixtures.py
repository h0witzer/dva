# SPDX-License-Identifier: MIT OR Apache-2.0
"""Builds the example files in fixtures/ and their dumps.

    python tools/fixtures.py

bracket.dva   one mechanical part: outline, holes, slot, region, cut, bends, fit (millimetres)
order.dva     a laser order: three parts in 12 ga mild steel and 12 ga stainless, each with its
              own quantity, stock, grain and flip rules, ready to nest (inches)
"""
import io
import math
import os
import sys
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import dva  # noqa: E402

BEND = math.tan(math.radians(90) / 4)
OUTLINE = [(5, 0), (115, 0), (120, 5), (120, 75), (115, 80), (5, 80), (0, 75), (0, 5)]
OUTLINE_BULGES = [0, BEND, 0, BEND, 0, BEND, 0, BEND]
HOLES = [(10, 10), (110, 10), (110, 70), (10, 70)]
SLOT = [(45, 36), (75, 36), (75, 44), (45, 44)]
SLOT_BULGES = [0, 1, 0, 1]


def bracket_doc():
    d = dva.Doc(title="Bracket 120 x 80, 2 mm steel", generator="tools/fixtures.py",
                doc_uuid=uuid.uuid5(uuid.NAMESPACE_URL, "dva:fixtures/bracket"))
    outline = d.chain(OUTLINE, closed=True, bulges=OUTLINE_BULGES)
    holes = [d.circles([(x, y, 3.3)]) for x, y in HOLES]
    slot = d.chain(SLOT, closed=True, bulges=SLOT_BULGES)
    bends = [d.lines([(0, y, 120, y)]) for y in (20, 60)]
    region = d.region([(outline, False)], [[(h, True)] for h in holes] + [[(slot, True)]])
    d.stock("Steel, cold rolled", thickness=2.0, spec="ASTM A1008 CS Type B", default=True)
    part = d.part("Bracket", [region, *bends], quantity=10, part_number="BRK-120")
    d.op(dva.OP_CUT, dva.GEOM_NOMINAL, [part], order=1, name="profile")
    for line in bends:
        d.bend(line, math.pi / 2, 2.0, dva.BEND_K_FACTOR, 0.44)
    d.fit(slot, 0.2, 0.5)
    return d


def rect(x0, y0, x1, y1):
    """Counter-clockwise rectangle corners."""
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def order_doc():
    """One export for one laser order: two stocks, three parts, quantities on the parts."""
    d = dva.Doc(units=dva.INCH, resolution=1e-5, title="Laser order: 12 ga mild and 12 ga stainless",
                generator="tools/fixtures.py", doc_uuid=uuid.uuid5(uuid.NAMESPACE_URL, "dva:fixtures/order"))
    mild = d.stock("Steel, hot rolled, pickled and oiled", thickness=0.1046, spec="ASTM A1011 CS Type B",
                   label="12 ga", default=True)
    stainless = d.stock("Stainless steel 304", thickness=0.1094, spec="304, #4 brushed, PVC film on top",
                        label="12 ga", directional=True, finished_top=True)

    # Gusset, mild (the default stock), 24 off: a triangle with a lightening hole. Plain, no bends,
    # so it may be nested upside down.
    tri = d.chain([(0, 0), (3, 0), (0, 3)], closed=True)
    lighten = d.circles([(0.9, 0.9, 0.5)])
    gusset = d.part("Gusset", [d.region([(tri, False)], [[(lighten, True)]])], quantity=24,
                    may_flip=True, part_number="GUS-3")

    # Mount plate, mild, 10 off: four holes and two bends. Flipping it would turn its bends the
    # other way, so it is not allowed to flip.
    plate_outline = d.chain(rect(4, 0, 8, 3), closed=True)
    plate_holes = [d.circles([(x, y, 0.133)]) for x, y in ((4.375, 0.375), (7.625, 0.375),
                                                            (7.625, 2.625), (4.375, 2.625))]
    plate_bends = [d.lines([(4, y, 8, y)]) for y in (0.75, 2.25)]
    plate_region = d.region([(plate_outline, False)], [[(h, True)] for h in plate_holes])
    plate = d.part("Mount plate", [plate_region, *plate_bends], quantity=10, part_number="MNT-43")

    # Cover, stainless, 4 off: a window with an island inside it, grouped with the cover so the
    # nester moves them as one object. Brushed finish: the grain runs along the cover's length,
    # and the film side stays up.
    cover_outline = d.chain(rect(9, 0, 15, 4), closed=True)
    window = d.chain(rect(10.5, 1, 13.5, 3), closed=True)
    island = d.chain(rect(11.25, 1.625, 12.75, 2.375), closed=True)
    cover = d.part("Cover", [d.region([(cover_outline, False)], [[(window, True)]]),
                             d.region([(island, False)])],
                   quantity=4, stock=stainless, rotation=dva.ROT_GRAIN_AXIS, grain=0.0, part_number="CVR-64")

    d.op(dva.OP_CUT, dva.GEOM_NOMINAL, [gusset, plate, cover], name="profiles")
    for line in plate_bends:
        d.bend(line, math.pi / 2, 0.1046, dva.BEND_K_FACTOR, 0.44)
    return d


def main():
    root = os.path.dirname(HERE)
    for name, build in (("bracket", bracket_doc), ("order", order_doc)):
        path = os.path.join(root, "fixtures", name + ".dva")
        size = build().save(path)
        with open(path, "rb") as f:
            out = io.StringIO()
            dva.dump(f.read(), out)
        with open(os.path.join(root, "fixtures", name + ".dump.txt"), "w", newline="\n") as f:
            f.write(out.getvalue())
        print(f"{name}.dva  {size:,} bytes")


if __name__ == "__main__":
    main()
