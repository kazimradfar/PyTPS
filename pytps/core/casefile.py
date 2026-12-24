"""Save and open a whole case (CT, structures, plans, doses, goals) in one .pytps file.

The file is a compressed NumPy archive (.npz) with one JSON text and plain arrays. Nothing in it is executed when it
is opened. It holds the image under its anonymous code, like the program itself.
"""
from __future__ import annotations

import dataclasses
import json
import os

import numpy as np

from .beamdata import BeamModel
from .beams import Beam, ControlPoint, Wedge
from .image import Image3D
from .optimise import Cost
from .plan import Plan, Prescription
from .structures import Structure, StructureSet

FORMAT = 1


def _plain(o):
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.generic):
        return o.item()
    raise TypeError(type(o).__name__)


def _make(cls, d, **special):
    """Dataclass from a dict; fields that this version does not know are left out."""
    names = {f.name for f in dataclasses.fields(cls)}
    return cls(**{k: v for k, v in {**d, **special}.items() if k in names})


def _arr(v):
    return None if v is None else np.asarray(v, float)


def save_case(path, image: Image3D, ss: StructureSet, plans, models, extra=None):
    """extra: small JSON-ready dictionary of the program (current plan, goals, points, dose grid)."""
    arrays = {"ct": np.clip(np.round(image.array), -32768, 32767).astype(np.int16)}
    structs = []
    for n, s in enumerate(ss.structures):
        arrays[f"mask_{n}"] = np.packbits(s.mask)
        structs.append({"name": s.name, "color": list(s.color), "type": s.type, "density": s.density, "visible": s.visible})
    pl = []
    for n, p in enumerate(plans):
        if p.dose is not None:
            arrays[f"dose_{n}"] = np.asarray(p.dose, np.float32)
        pl.append({"name": p.name, "kind": p.kind, "rx": dataclasses.asdict(p.rx), "beams": [dataclasses.asdict(b) for b in p.beams],
                   "costs": [dataclasses.asdict(c) for c in p.costs]})
    meta = {"format": FORMAT, "program": "PyTPS (educational, not for clinical use)",
            "image": {"spacing": list(image.spacing), "origin": list(image.origin), "patient": image.patient,
                      "orientation": image.orientation, "ct_to_red": image.ct_to_red, "shape": list(image.shape)},
            "structures": structs, "plans": pl, "models": {k: dataclasses.asdict(m) for k, m in models.items()}, "extra": extra or {}}
    arrays["meta"] = np.frombuffer(json.dumps(meta, default=_plain).encode("utf-8"), np.uint8)
    tmp = f"{path}.part"                       # the old file is replaced only when the new one is complete
    try:
        with open(tmp, "wb") as fh:
            np.savez_compressed(fh, **arrays)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def open_case(path):
    """Returns image, structure set, plans, beam models and the extra dictionary."""
    try:
        z = np.load(path, allow_pickle=False)
        meta = json.loads(z["meta"].tobytes().decode("utf-8"))
        fmt = int(meta["format"])
    except Exception as e:
        raise ValueError("This is not a PyTPS case file, or it is damaged") from e
    if fmt > FORMAT:
        raise ValueError("This case was saved by a newer version of PyTPS")
    with z:
        im = meta["image"]
        shape = tuple(im["shape"])
        img = Image3D(z["ct"].astype(np.float32), tuple(im["spacing"]), tuple(im["origin"]), dict(im["patient"]), im["orientation"],
                      [tuple(q) for q in im["ct_to_red"]])
        ss = StructureSet(img)
        for n, s in enumerate(meta["structures"]):
            mask = np.unpackbits(z[f"mask_{n}"], count=int(np.prod(shape))).reshape(shape).astype(bool)
            ss.structures.append(Structure(s["name"], mask, tuple(s["color"]), s["type"], s["density"], s["visible"]))
        ss.version += 1
        plans = []
        for n, d in enumerate(meta["plans"]):
            beams = []
            for b in d["beams"]:
                cps = [_make(ControlPoint, c, left=_arr(c["left"]), right=_arr(c["right"])) for c in b["cps"]]
                beams.append(_make(Beam, b, iso=_arr(b["iso"]), left=_arr(b["left"]), right=_arr(b["right"]), cps=cps,
                                   wedge=_make(Wedge, b["wedge"]), arc_left=_arr(b.get("arc_left")), arc_right=_arr(b.get("arc_right"))))
            p = Plan(d["name"], beams, _make(Prescription, d["rx"], point=_arr(d["rx"].get("point"))), kind=d["kind"],
                     costs=[_make(Cost, c) for c in d["costs"]])
            if f"dose_{n}" in z.files:
                p.dose = z[f"dose_{n}"]; p.version = 1
            plans.append(p)
    models = {}
    for k, m in meta["models"].items():
        tables = {t: {int(float(a)): v for a, v in m[t].items()} for t in ("pdd", "output", "head_scatter", "wedge_factors")}
        models[k] = _make(BeamModel, m, **tables)
    return img, ss, plans, models, meta["extra"]
