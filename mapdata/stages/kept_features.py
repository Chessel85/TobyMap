"""Stage "kept-features": start a trial pack from the features another pack's build has kept (trials only).

A trial of one new stage does not need the hours of reading that come before it. This stage takes the features of a
kept stage folder of another pack, such as the world's, that meet the trial's outlines, and of the layers named.
Their shapes are left whole: the coverage stage after it cuts them. The other pack's folder is only read.

Settings: folder, the kept stage folder inside the working folder, such as
world/18-wikidata-407548f276f93330, named in full so the trial never changes with a later build; layers, the
layers taken; sources, the outlines (.poly files).
"""
from __future__ import annotations

import shapely

from mapdata.pipeline import features
from mapdata.pipeline.errors import BuildStopped
from mapdata.stages.coverage import read_outlines

FINISHED = "finished.json"


def run(ctx) -> None:
    s = ctx.settings
    folder = ctx.folders.working / s["folder"]
    if not (folder / FINISHED).is_file():
        raise BuildStopped(f"The kept stage folder {folder} is not there, or its stage never finished. Name another "
                           "in the kept-features stage's setting, folder.")
    _names, outline = read_outlines([ctx.source(k)[1] for k in s["sources"]])
    shapely.prepare(outline)
    layers = set(s["layers"])
    ctx.progress.line(f"Reading the kept features of {s['folder']}, {len(layers)} layers.")
    data = features.read_index(folder)
    records, geoms, looked = [], [], 0
    with open(folder / "shapes.wkb", "rb") as f:
        for r, (at, n) in zip(data["records"], data["shapes"]):
            if r.get("layer") not in layers:
                continue
            looked += 1
            f.seek(at)
            g = shapely.from_wkb(f.read(n))
            if g is not None and not g.is_empty and shapely.intersects(outline, g):
                records.append(r)
                geoms.append(g)
    if not records:
        raise BuildStopped("No kept feature meets the trial's outlines.")
    features.save(ctx.folder, records, geoms, ctx.claim)
    ctx.progress.line(f"Took {len(records):,} features that meet the outlines, of {looked:,} in those layers.")
