"""Pencil-beam dose calculation (educational).

For each control point:
1. fluence at the isocentre plane from jaws, MLC (with leaf transmission) and wedge;
2. the fluence is convolved with a narrow Gaussian (penumbra) and a broad exponential scatter kernel;
3. the radiological depth along each divergent ray is traced through the electron-density volume;
4. dose = k * MU * Sc' * ISF * [ P(d) * F_primary + S(d) * F_scatter ],
   with Sc' = head scatter, corrected so that open square fields give the output factors of the beam data.
P(d) and S(d) are the depth functions of the beam model fitted to the beam data (see beamdata.py).
Heterogeneities change the depth only (no lateral scatter scaling): good enough to teach, not for clinical use.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import ndimage
from scipy.optimize import brentq
from scipy.signal import fftconvolve

from .beamdata import BeamModel
from .beams import LEAF_EDGES, SAD, Beam, ControlPoint, Frame
from .structures import StructureSet


@dataclass
class DoseGrid:
    spacing: float
    origin: np.ndarray            # (x0, y0, z0) of voxel [0,0,0]
    shape: tuple                  # (nz, ny, nx)
    inside: np.ndarray            # bool, voxel inside the body
    pts: np.ndarray               # (N, 3) patient coordinates of the inside voxels

    @classmethod
    def from_structures(cls, ss: StructureSet, spacing=4.0):
        img = ss.image
        ext = ss.external()
        body = ext.mask if ext is not None else np.ones(img.shape, bool)
        ks, js, is_ = [np.where(body.any(axis=ax))[0] for ax in ((1, 2), (0, 2), (0, 1))]
        lo = img.index_to_world((is_[0], js[0], ks[0])) - spacing
        hi = img.index_to_world((is_[-1], js[-1], ks[-1])) + spacing
        n = np.maximum(1, np.ceil((hi - lo) / spacing).astype(int) + 1)
        xs, ys, zs = (lo[i] + spacing * np.arange(n[i]) for i in range(3))
        Z, Y, X = np.meshgrid(zs, ys, xs, indexing="ij")
        ijk = img.world_to_index(np.stack([X, Y, Z], -1).reshape(-1, 3))
        inside = ndimage.map_coordinates(body.astype(np.float32), [ijk[:, 2], ijk[:, 1], ijk[:, 0]], order=0, cval=0).reshape(Z.shape) > 0.5
        pts = np.stack([X[inside], Y[inside], Z[inside]], -1)
        return cls(spacing, lo, Z.shape, inside, pts)

    def to_volume(self, values, extend=False):
        """Dose volume on the grid; extend=True fills the voxels outside the body with the nearest inside value,
        so that interpolation near the skin is not pulled down by the zeros outside."""
        v = np.zeros(self.shape, np.float32); v[self.inside] = values
        if extend:
            if getattr(self, "_nearest", None) is None:
                self._nearest = ndimage.distance_transform_edt(~self.inside, return_distances=False, return_indices=True)
            k, j, i = self._nearest
            v = v[k, j, i]
        return v

    def axis(self, i):
        return self.origin[i] + self.spacing * np.arange(self.shape[2 - i])


def equivalent_square(cp: ControlPoint):
    X, Y = cp.x2 - cp.x1, cp.y2 - cp.y1
    return 2 * X * Y / max(X + Y, 1e-6)


def _overlap(lo, hi, a, b):
    """Length of the overlap of the cells [lo, hi] with the interval [a, b] (0 where they do not meet)."""
    return np.maximum(np.minimum(hi, b) - np.maximum(lo, a), 0.0)


def fluence_map(cp: ControlPoint, beam: Beam, model: BeamModel, h=2.5, pad=40.0):
    """Relative fluence at the isocentre plane. Returns (F, u axis, v axis).

    Each cell holds the mean fluence over its area, so jaws and leaves act at their exact position and not only in
    steps of the cell size."""
    u = np.arange(cp.x1 - pad, cp.x2 + pad + h / 2, h)
    v = np.arange(cp.y1 - pad, cp.y2 + pad + h / 2, h)
    ul, uh, vl, vh = u - h / 2, u + h / 2, v - h / 2, v + h / 2
    cu = _overlap(ul, uh, cp.x1, cp.x2) / h                      # part of each column inside the X jaws
    if cp.left is not None and cp.right is not None:
        # leaf pairs, plus one open "pair" above and one below the bank (covered by the jaws only)
        e0 = np.r_[-np.inf, LEAF_EDGES[:-1], LEAF_EDGES[-1]]; e1 = np.r_[LEAF_EDGES[0], LEAF_EDGES[1:], np.inf]
        L = np.r_[-np.inf, np.asarray(cp.left, float), -np.inf]; R = np.r_[np.inf, np.asarray(cp.right, float), np.inf]
        lo, hi = ul[:, None], uh[:, None]
        gap = _overlap(lo, hi, L, R) / h                         # open between the leaves
        field_ = _overlap(lo, hi, np.maximum(L, cp.x1), np.minimum(R, cp.x2)) / h     # ... and inside the X jaws
        leaves = model.leaf_t + (1 - model.leaf_t) * gap
        inside = field_ + model.leaf_t * (cu[:, None] - field_) + model.jaw_t * (1 - cu[:, None]) * leaves
        w_all = _overlap(vl[:, None], vh[:, None], e0, e1) / h
        w_in = _overlap(vl[:, None], vh[:, None], np.maximum(e0, cp.y1), np.minimum(e1, cp.y2)) / h
        F = inside @ w_in.T + model.jaw_t * leaves @ (w_all - w_in).T
    else:
        F = model.jaw_t + (1 - model.jaw_t) * np.outer(cu, _overlap(vl, vh, cp.y1, cp.y2) / h)
    w = beam.wedge
    if w.angle:
        U, V = u[:, None], v[None, :]
        s = {"+X": U, "-X": -U, "+Y": V, "-Y": -V}[w.direction]
        F = F * model.wedge_factor(w.angle, w.factor) * np.exp(-wedge_slope(model, w.angle) * s)
    return F.astype(np.float32), u, v


def _scatter_kernel(h, lam):
    n = int(np.ceil(5 * lam / h))
    r = h * np.arange(-n, n + 1)                                 # symmetric about 0, so the scatter is not shifted
    X, Y = np.meshgrid(r, r, indexing="ij")
    k = np.exp(-np.hypot(X, Y) / lam)
    return (k / k.sum()).astype(np.float32)


def convolved(F, h, model: BeamModel):
    Fp = ndimage.gaussian_filter(F, model.sigma / h, mode="constant", cval=model.jaw_t)
    Fs = fftconvolve(F, _scatter_kernel(h, model.lam), mode="same")
    return Fp, Fs


def wedge_slope(model: BeamModel, angle):
    """Slope k (1/mm) of the wedge fluence exp(-k s), so that the isodose at 10 cm depth is tilted by the wedge angle.

    Definition: 10 x 10 cm field, isocentre at 10 cm depth in water, dose at a quarter of the field width on both
    sides of the axis, compared with the fall-off with depth."""
    key = (round(float(angle), 3), model.key())
    cache = model.__dict__.setdefault("_wedge", {})
    if key not in cache:
        h = 2.5
        F, u, v = fluence_map(ControlPoint(0, 0, 0, -50, 50, -50, 50), Beam("wedge", np.zeros(3)), model, h=h)
        ci, cj, q = len(u) // 2, len(v) // 2, int(round(25 / h))

        def tilt(k):
            Fp, Fs = convolved((F * np.exp(-k * u[:, None])).astype(np.float32), h, model)

            def dose(i, d):
                return float((model.P(d) * Fp[i, cj] + model.S(d) * Fs[i, cj]) * (SAD / (SAD - 100 + d)) ** 2)
            across = (dose(ci + q, 100) - dose(ci - q, 100)) / (2 * q * h)
            along = (dose(ci, 105) - dose(ci, 95)) / 10
            return np.degrees(np.arctan2(-across, -along)) - angle
        cache[key] = float(brentq(tilt, 0.0, 0.08, xtol=1e-7))
    return cache[key]


class DoseEngine:
    def __init__(self, ss: StructureSet, models: dict, grid_mm=4.0):
        self.ss = ss
        self.models = models
        self.grid = DoseGrid.from_structures(ss, grid_mm)
        self.refresh_density()

    def refresh_density(self):
        self.density = self.ss.density()
        img = self.ss.image
        # box around everything that is not air: rays are traced only through this box
        hit = [np.where((self.density > 0).any(axis=ax))[0] for ax in ((1, 2), (0, 2), (0, 1))]
        if all(len(q) for q in hit):
            org, sp = np.asarray(img.origin, float), np.asarray(img.spacing, float)
            self._lo = org + sp * np.array([q[0] - 1 for q in hit[::-1]])
            self._hi = org + sp * np.array([q[-1] + 1 for q in hit[::-1]])
        else:
            self._lo = np.array([e[0] for e in img.extent()]); self._hi = np.array([e[1] for e in img.extent()])

    # ------------------------------------------------------------------ calibration
    def k_cal(self, model: BeamModel):
        """cGy per MU per unit fluence, so that 10 x 10 cm at SSD 100 gives the calibration dose at dmax."""
        if getattr(model, "_k", None) is not None and model._kkey == model.key():
            return model._k
        cp = ControlPoint(0, 0, 0, -50, 50, -50, 50)
        F, u, v = fluence_map(cp, Beam("cal", np.zeros(3)), model)
        Fp, Fs = convolved(F, u[1] - u[0], model)
        c = (len(u) // 2, len(v) // 2)
        d = model.dmax
        val = (model.P(d) * Fp[c] + model.S(d) * Fs[c]) * (SAD / (SAD + d)) ** 2
        model._k = float(model.calibration / val); model._kkey = model.key()
        return model._k

    # ------------------------------------------------------------------ ray tracing
    def depth_table(self, fr: Frame, ulim, vlim, ray_step=None):
        img = self.ss.image
        corners = np.array([[x, y, z] for x in (self._lo[0], self._hi[0]) for y in (self._lo[1], self._hi[1]) for z in (self._lo[2], self._hi[2])])
        _, _, a = fr.project(corners)
        a0, a1 = max(1.0, a.min() - 10), a.max() + 10
        span = max(ulim[1] - ulim[0], vlim[1] - vlim[0])
        rs = ray_step or max(4.0, span / 90)
        us = np.arange(ulim[0], ulim[1] + rs, rs, dtype=np.float32)
        vs = np.arange(vlim[0], vlim[1] + rs, rs, dtype=np.float32)
        da = min(img.spacing) * 0.9
        As = np.arange(a0, a1 + da, da, dtype=np.float32)
        U, V = np.meshgrid(us, vs, indexing="ij")
        cum = np.zeros((len(us), len(vs), len(As)), np.float32)
        acc = np.zeros(U.shape, np.float32)
        path = np.sqrt(1 + (U ** 2 + V ** 2) / SAD ** 2) * da        # true path length per axial step
        org, sp = np.asarray(img.origin), np.asarray(img.spacing)
        for n, a in enumerate(As):
            p = fr.ray_point(U, V, np.full(U.shape, a))
            ijk = (p - org) / sp
            rho = ndimage.map_coordinates(self.density, [ijk[..., 2].ravel(), ijk[..., 1].ravel(), ijk[..., 0].ravel()], order=1, cval=0.0).reshape(U.shape)
            acc += rho * path
            cum[:, :, n] = acc - 0.5 * rho * path
        return cum, us, vs, As

    # ------------------------------------------------------------------ dose of one control point (cGy per MU)
    def cp_dose_per_mu(self, beam: Beam, cp: ControlPoint, model: BeamModel, pts=None):
        pts = self.grid.pts if pts is None else pts
        fr = Frame(cp, beam.iso, beam.orientation)
        h = 2.5 if max(cp.x2 - cp.x1, cp.y2 - cp.y1) < 250 else 5.0
        F, fu, fv = fluence_map(cp, beam, model, h=h, pad=min(5 * model.lam, 120))
        Fp, Fs = convolved(F, h, model)
        u, v, a = fr.project(pts)
        sel = (u >= fu[0]) & (u <= fu[-1]) & (v >= fv[0]) & (v <= fv[-1]) & (a > 1)
        out = np.zeros(len(pts), np.float32)
        if not sel.any():
            return out
        uu, vv, aa = u[sel], v[sel], a[sel]
        # rays only where there are points (one point, e.g. the isocentre, needs a few rays instead of the whole field)
        cum, us, vs, As = self.depth_table(fr, (uu.min() - 4, uu.max() + 4), (vv.min() - 4, vv.max() + 4))
        d = ndimage.map_coordinates(cum, [(uu - us[0]) / (us[1] - us[0]), (vv - vs[0]) / (vs[1] - vs[0]), (aa - As[0]) / (As[1] - As[0])], order=1, mode="nearest")
        ci = [(uu - fu[0]) / h, (vv - fv[0]) / h]
        fp = ndimage.map_coordinates(Fp, ci, order=1, mode="nearest"); fs = ndimage.map_coordinates(Fs, ci, order=1, mode="nearest")
        isf = (SAD / aa) ** 2
        out[sel] = self.k_cal(model) * model.output_scale(equivalent_square(cp)) * isf * (model.P(d) * fp + model.S(d) * fs)
        return out

    def beam_dose_per_mu(self, beam: Beam, pts=None, progress=None):
        """Dose (cGy) per beam MU, summed over the control points with their MU weights."""
        model = self.models[beam.energy]
        cps = beam.control_points()
        tot = None
        wsum = sum(c.weight for c in cps) or 1.0
        for n, cp in enumerate(cps):
            d = self.cp_dose_per_mu(beam, cp, model, pts) * (cp.weight / wsum)
            tot = d if tot is None else tot + d
            if progress:
                progress(n + 1, len(cps))
        return tot

    def point_dose_per_mu(self, beam: Beam, p):
        return float(self.beam_dose_per_mu(beam, np.asarray(p, float)[None])[0])

    def ssd(self, beam: Beam, cp: ControlPoint | None = None):
        """Source-skin distance on the central axis (mm), from the body outline."""
        cp = cp or beam.control_points()[0]
        fr = Frame(cp, beam.iso, beam.orientation)
        ext = self.ss.external()
        if ext is None:
            return float("nan")
        img = self.ss.image
        a = np.arange(SAD - 600, SAD + 600, 1.0)
        p = fr.ray_point(np.zeros_like(a), np.zeros_like(a), a)
        ijk = np.round(img.world_to_index(p)).astype(int)
        ok = (ijk[:, 0] >= 0) & (ijk[:, 1] >= 0) & (ijk[:, 2] >= 0) & (ijk[:, 0] < img.shape[2]) & (ijk[:, 1] < img.shape[1]) & (ijk[:, 2] < img.shape[0])
        hit = np.zeros(len(a), bool)
        hit[ok] = ext.mask[ijk[ok, 2], ijk[ok, 1], ijk[ok, 0]]
        return float(a[np.argmax(hit)]) if hit.any() else float("nan")
