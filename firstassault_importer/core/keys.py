"""Evaluate Gamebryo key data at arbitrary times (NIF controllers and KF sequences)."""
from __future__ import annotations

import numpy as np

from .morpheme import quat_mul
from .nif import QUADRATIC, STEP, Nif

_MISSING = -3.0e38  # Gamebryo's "no value" marker


def sample_scalar(group, times):
    """Linear, quadratic (Hermite) and stepped key groups -> (n, width)."""
    t, v, kind, tangents = group
    if len(t) == 1:
        return np.repeat(v, len(times), 0)
    x = np.clip(times, t[0], t[-1])
    i = np.clip(np.searchsorted(t, x, "right") - 1, 0, len(t) - 2)
    if kind == STEP:
        return v[np.clip(np.searchsorted(t, x, "right") - 1, 0, len(t) - 1)]
    u = ((x - t[i]) / np.maximum(t[i + 1] - t[i], 1e-9))[:, None]
    a, b = v[i], v[i + 1]
    if kind == QUADRATIC and tangents is not None:
        into, out = tangents[0][i + 1], tangents[1][i]
        u2, u3 = u * u, u * u * u
        return (2 * u3 - 3 * u2 + 1) * a + (3 * u2 - 2 * u3) * b + (u3 - 2 * u2 + u) * out + (u3 - u2) * into
    return a + (b - a) * u


def sample_quat(t, q, times):
    """(w, x, y, z) keys -> slerped (x, y, z, w)."""
    q = q[:, [1, 2, 3, 0]]
    q = q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9)
    if len(t) == 1:
        return np.repeat(q, len(times), 0)
    x = np.clip(times, t[0], t[-1])
    i = np.clip(np.searchsorted(t, x, "right") - 1, 0, len(t) - 2)
    u = ((x - t[i]) / np.maximum(t[i + 1] - t[i], 1e-9))[:, None]
    a, b = q[i], q[i + 1]
    dot = (a * b).sum(1, keepdims=True)
    b, dot = np.where(dot < 0, -b, b), np.clip(np.abs(dot), 0, 1)
    ang = np.arccos(dot)
    s = np.sin(ang)
    near = s < 1e-5
    s = np.where(near, 1, s)
    out = np.where(near, a + (b - a) * u, (np.sin((1 - u) * ang) * a + np.sin(u * ang) * b) / s)
    return out / np.linalg.norm(out, axis=1, keepdims=True)


def _euler_quat(groups, times):
    out = np.tile((0.0, 0.0, 0.0, 1.0), (len(times), 1))
    for axis, g in enumerate(groups):  # Gamebryo applies X, then Y, then Z
        if g is None:
            continue
        h = sample_scalar(g, times)[:, 0] / 2
        q = np.zeros((len(times), 4))
        q[:, axis], q[:, 3] = np.sin(h), np.cos(h)
        out = quat_mul(q, out)
    return out


def _pose(pose, n):
    t, q, s = pose.translation, pose.rotation, pose.scale
    return (np.tile(t, (n, 1)) if t[0] > _MISSING else None,
            np.tile((q[1], q[2], q[3], q[0]), (n, 1)) if q[0] > _MISSING else None,
            np.full(n, s) if s > _MISSING else None)


def _bspline(nif, b, times, handle, width, offset, half):
    basis = nif.block(b.basis)
    data = nif.block(b.data)
    if handle == 0xFFFF or handle == 0xFFFFFFFF or basis is None or data is None:
        return None
    n = basis.count
    raw = data.compact[handle:handle + n * width]
    if len(raw) < n * width or n < 4:
        return None
    ctrl = raw.reshape(n, width).astype("f8") / 32767.0 * half + offset
    knots = np.concatenate((np.zeros(3), np.arange(n - 2), np.full(3, n - 3))).astype("f8")
    span = max(b.end - b.start, 1e-9)
    x = np.clip((times - b.start) / span, 0, 1) * (n - 3)
    k = np.minimum(x.astype(int), n - 4) + 3
    d = [ctrl[k - 3 + j] for j in range(4)]
    for r in range(1, 4):  # de Boor
        for j in range(3, r - 1, -1):
            lo, hi = knots[k - 3 + j], knots[k + 1 + j - r]
            a = ((x - lo) / np.maximum(hi - lo, 1e-9))[:, None]
            d[j] = (1 - a) * d[j - 1] + a * d[j]
    return d[3]


def sample_transform(nif: Nif, b, times):
    """Sample a transform interpolator/evaluator -> (T, Q, S); each may be ``None``."""
    n = len(times)
    if b is None or b.type == "NiLookAtInterpolator" or b.type == "NiPathInterpolator":
        return None, None, None
    if b.type == "NiConstTransformEvaluator":
        return _pose(b.value, n)
    t, q, s = _pose(b.pose, n)
    if b.type == "NiBSplineCompTransformEvaluator":
        r = b.ranges
        tt = _bspline(nif, b, times, b.handles[0], 3, r[0], r[1])
        qq = _bspline(nif, b, times, b.handles[1], 4, r[2], r[3])
        ss = _bspline(nif, b, times, b.handles[2], 1, r[4], r[5])
        if qq is not None:
            qq = qq[:, [1, 2, 3, 0]]
            q = qq / np.maximum(np.linalg.norm(qq, axis=1, keepdims=True), 1e-9)
        return tt if tt is not None else t, q, ss[:, 0] if ss is not None else s
    data = nif.block(b.data)
    if data is not None and data.type == "NiTransformData":
        if data.translations:
            t = sample_scalar(data.translations, times)
        if data.euler:
            q = _euler_quat(data.euler, times)
        elif data.rotations:
            q = sample_quat(data.rotations[0], data.rotations[1], times)
        if data.scales:
            s = sample_scalar(data.scales, times)[:, 0]
    return t, q, s


def is_animated(nif: Nif, b) -> bool:
    if b is None:
        return False
    if b.type == "NiBSplineCompTransformEvaluator":
        return True
    d = nif.block(getattr(b, "data", -1))
    if d is None or d.type != "NiTransformData":
        return False
    groups = [d.translations, d.scales, *(d.euler or ())] + ([d.rotations] if d.rotations else [])
    return any(g is not None and len(g[0]) > 1 for g in groups)


def sample_float(nif: Nif, b, times):
    data = nif.block(getattr(b, "data", -1))
    keys = getattr(data, "keys", None)
    if keys:
        return sample_scalar(keys, times)
    pose = getattr(b, "pose", None)
    if pose is None or np.min(pose) <= _MISSING:
        return None
    return np.tile(np.atleast_1d(np.asarray(pose, "f8")), (len(times), 1))
