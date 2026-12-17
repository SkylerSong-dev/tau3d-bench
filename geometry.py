import math

import numpy as np
import trimesh
from manifold3d import Manifold

from cases import BEDS


def build(ops):
    if not isinstance(ops, list) or not 1 <= len(ops) <= 12:
        raise ValueError("Expected 1–12 operations")
    part = Manifold()
    for row in ops:
        if not isinstance(row, list) or not row:
            raise ValueError("Expected operation array")
        op, *args = row
        if not all(type(n) in (int, float) and abs(n) <= 512 for n in args):
            raise ValueError("Invalid coordinate")
        x, y, z, *size = args
        if not size or min(size) < 0.1:
            raise ValueError("Invalid size")
        if op in ("box", "cut") and len(size) == 3:
            shape = Manifold.cube(size)
        elif op in ("cylinder", "drill") and len(size) == 2:
            shape = Manifold.cylinder(size[1], size[0], quality=128)
        else:
            raise ValueError("Unknown operation or argument count")
        shape = shape.translate((x, y, z))
        part = part - shape if op in ("cut", "drill") else part + shape
    if part.is_empty() or not math.isfinite(part.volume()) or part.volume() <= 0:
        raise ValueError("Empty or invalid result")
    return part.translate(tuple(-v for v in part.bounding_box()[:3]))


def inspect(ops, printer):
    part = build(ops)
    raw = part.to_mesh()
    data = trimesh.Trimesh(raw.vert_properties[:, :3], raw.tri_verts).export(
        file_type="stl"
    )
    import io

    mesh = trimesh.load_mesh(io.BytesIO(data), file_type="stl")
    size = mesh.extents
    checks = {
        "single_solid": bool(mesh.is_volume and mesh.body_count == 1),
        "fits": bool(np.all(size <= BEDS[printer] + 1e-5)),
    }
    return part, data, dict(size_mm=size.round(4).tolist(), **checks)


def matches(part, target):
    ref = build(target)
    # Absolute volume budget prevents a missing small hole passing on a large part.
    error = abs((part - ref).volume()) + abs((ref - part).volume())
    return error <= 0.05
