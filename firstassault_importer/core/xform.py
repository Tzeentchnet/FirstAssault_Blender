"""Batched 4x4 / quaternion helpers. Quaternions are (x, y, z, w)."""
from __future__ import annotations

import numpy as np


def quat_to_mat3(q):
    x, y, z, w = np.moveaxis(np.asarray(q, "f8"), -1, 0)
    return np.stack((1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w),
                     2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w),
                     2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)), -1
                    ).reshape(q.shape[:-1] + (3, 3))


def mat3_to_quat(m):
    """Shepperd's method, always dividing by the largest component."""
    d = np.diagonal(m, axis1=-2, axis2=-1)
    t = d.sum(-1)
    c = np.concatenate((1 + 2 * d - t[..., None], 1 + t[..., None]), -1)  # 4x^2, 4y^2, 4z^2, 4w^2
    k = c.argmax(-1)
    a, b, e = m[..., 2, 1], m[..., 0, 2], m[..., 1, 0]
    f, g, h = m[..., 1, 2], m[..., 2, 0], m[..., 0, 1]
    rows = np.stack((
        np.stack((c[..., 0], e + h, b + g, a - f), -1),
        np.stack((e + h, c[..., 1], a + f, b - g), -1),
        np.stack((b + g, a + f, c[..., 2], e - h), -1),
        np.stack((a - f, b - g, e - h, c[..., 3]), -1)), -2)
    q = np.take_along_axis(rows, k[..., None, None], -2)[..., 0, :]
    return q / np.linalg.norm(q, axis=-1, keepdims=True)


def compose(t, q, s=None):
    t = np.asarray(t, "f8")
    m = np.zeros(t.shape[:-1] + (4, 4))
    m[..., :3, :3] = quat_to_mat3(np.asarray(q, "f8"))
    if s is not None:
        m[..., :3, :3] *= np.asarray(s)[..., None, None]
    m[..., :3, 3] = t
    m[..., 3, 3] = 1
    return m


def orthonormal(m):
    """Drop scale from the rotation part."""
    out = np.array(m, "f8")
    r = out[..., :3, :3]
    r /= np.maximum(np.linalg.norm(r, axis=-2, keepdims=True), 1e-12)
    return out


def rigid_inverse(m):
    r = np.swapaxes(m[..., :3, :3], -1, -2)
    out = np.zeros_like(m)
    out[..., :3, :3] = r
    out[..., :3, 3] = -(r @ m[..., :3, 3:])[..., 0]
    out[..., 3, 3] = 1
    return out


def continuous(q):
    """Flip signs so neighbouring keys take the short way round."""
    q = np.array(q)
    if len(q) > 1:
        sign = np.where((q[1:] * q[:-1]).sum(-1) < 0, -1.0, 1.0)
        q[1:] *= np.cumprod(sign, 0)[..., None]
    return q
