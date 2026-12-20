# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup --python-exit-code 1 -P tests/test_model_base_refit.py"""
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Operators"))
from model_base_refit import try_refit


def square(height, reverse=False):
    mesh = bpy.data.meshes.new("plane")
    face = (0, 1, 2, 3)
    mesh.from_pydata([(x, y, height) for x, y in
                      [(-2, -2), (2, -2), (2, 2), (-2, 2)]],
                     [], [face[::-1] if reverse else face])
    mesh.update()
    return bpy.data.objects.new("scan", mesh)


def coords(obj):
    return [v.co[:] for v in obj.data.vertices]


for reverse in (False, True):
    scan = square(1.02, reverse)
    original = coords(scan)
    bpy.ops.mesh.primitive_cube_add()
    base = bpy.context.object
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.subdivide(number_cuts=1)
    bpy.ops.object.mode_set(mode="OBJECT")
    before = coords(base)
    assert try_refit(scan, base, 0.1)
    assert coords(scan) == original
    assert before != coords(base)
    for a, b in zip(before, coords(base)):
        if a != (0.0, 0.0, 1.0):
            assert a == b
        else:
            assert a[:2] == b[:2] and 1 < b[2] <= 1.025

# Rejected candidates must not replace or mutate the output.
for target in (square(1.0), square(5.0)):
    before = coords(target)
    mesh = target.data
    count = len(bpy.data.meshes)
    assert not try_refit(scan, target, 0.1)
    assert target.data == mesh and coords(target) == before
    assert len(bpy.data.meshes) == count
assert not try_refit(scan, scan, 0.1)
print("Model base refit tests passed")
