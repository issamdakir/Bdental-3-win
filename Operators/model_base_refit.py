# SPDX-License-Identifier: GPL-3.0-or-later
"""Optional post-remesh fitting for solid model bases, in local mesh units."""

import bmesh
from mathutils.bvhtree import BVHTree


def _valid_surface(mesh):
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bmesh.ops.triangulate(bm, faces=list(bm.faces))
        if not bm.faces or any(not v.is_manifold for v in bm.verts):
            return False
        if any(not e.is_contiguous for e in bm.edges):
            return False
        if any(f.calc_area() == 0 for f in bm.faces):
            return False
        bm.faces.ensure_lookup_table()
        tree = BVHTree.FromBMesh(bm)
        for i, j in tree.overlap(tree):
            if i < j and set(bm.faces[i].verts).isdisjoint(bm.faces[j].verts):
                return False
        return True
    finally:
        bm.free()


def refit_base(scan, result, voxel_size):
    """Fit a temporary copy. Both meshes must share their local frame."""
    if scan == result or voxel_size <= 0 or not scan.polygons:
        return False
    surface = BVHTree.FromPolygons(
        [v.co for v in scan.vertices], [p.vertices[:] for p in scan.polygons])
    cap = [voxel_size * 0.25] * len(result.vertices)
    for e in result.edges:
        i, j = e.vertices
        bound = (result.vertices[i].co - result.vertices[j].co).length * 0.18
        cap[i] = min(cap[i], bound)
        cap[j] = min(cap[j], bound)

    moves = []
    for v in result.vertices:
        p, normal, _, distance = surface.find_nearest(v.co, voxel_size)
        # Open scans may have reversed winding.
        if p is None or abs(normal.dot(v.normal)) < 0.85:
            continue
        delta = (p - v.co).dot(v.normal)
        limit = cap[v.index]
        weight = min(0.9, 2.0 * (1 - distance / voxel_size))
        step = v.normal * (weight * max(-limit, min(limit, delta)))
        if step.length_squared:
            moves.append((v.index, step))

    if not moves:
        return False
    for i, step in moves:
        result.vertices[i].co += step
    result.update()
    return _valid_surface(result)


def try_refit(scan_obj, base_obj, voxel_size):
    """Keep the original remesh on rejection, mismatched transforms or errors."""
    import bpy

    if (scan_obj.matrix_world != base_obj.matrix_world
            or scan_obj.data == base_obj.data or scan_obj.modifiers):
        return False
    original = base_obj.data
    candidate = original.copy()
    try:
        if not refit_base(scan_obj.data, candidate, voxel_size):
            return False
        base_obj.data = candidate
    finally:
        if not candidate.users:
            bpy.data.meshes.remove(candidate)
    if not original.users:
        bpy.data.meshes.remove(original)
    return True
