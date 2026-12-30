"""Bake the reopened Blender palace directly to Heliograph indexed meshes."""
from collections import Counter
from pathlib import Path
from math import isqrt
import struct
import sys
import bpy
from mathutils.bvhtree import BVHTree

HERE = Path(__file__).resolve().parent
BOUNDS = {
    'sun': (0, 3350, 7170, 6900),
    'east': (6620, 2950, 5910, 5180),
    'west': (-6620, 2950, 5910, 5180),
}


def check(ok, cause):
    if not ok:
        raise ValueError(cause)


def det(a, b, c):
    return (a[0]*(b[1]*c[2] - b[2]*c[1])
            + a[1]*(b[2]*c[0] - b[0]*c[2])
            + a[2]*(b[0]*c[1] - b[1]*c[0]))


def mesh_rows(obj, mesh):
    """Require a closed, outward solid after integer quantization."""
    mesh.calc_loop_triangles()
    check(obj.matrix_world.to_3x3().determinant() > 0,
          f'{obj.name}: apply negative scales and correct normals first')
    vertices = []
    for vertex in mesh.vertices:
        x, depth, h = obj.matrix_world @ vertex.co
        vertices.append(tuple(round(q*1000) for q in (x, h, depth)))
    directed = Counter()
    volume6 = 0
    for tri in mesh.loop_triangles:
        # Blender is Z-up. Exchange Y/Z and reverse winding once.
        i, k, j = tri.vertices
        points = a, b, c = (vertices[i], vertices[j], vertices[k])
        for p, q in ((a, b), (b, c), (c, a)):
            directed[p, q] += 1
        u = [(b[n] - a[n]) for n in range(3)]
        v = [(c[n] - a[n]) for n in range(3)]
        check(any(u[n]*v[n-1] != u[n-1]*v[n] for n in range(3)),
              f'{obj.name}: collapsed triangle {points}')
        volume6 += det(*points)
        ink = mesh.materials[tri.material_index]['pal_swatch']
        check(type(ink) == int and 0 <= ink < 72, f'{obj.name}: invalid ink')
        yield points, ink
    check(volume6 > 0, f'{obj.name}: reversed normals or no volume')
    check(all(n == directed[q, p] == 1 for (p, q), n in directed.items()),
          f'{obj.name}: open or non-manifold edges')


def export(level, wing):
    objects = sorted((ob for ob in bpy.context.scene.objects
                      if ob.get('wing') == wing and ob.get('detail') == level),
                     key=lambda ob: ob.name)
    check(objects, f'Empty {wing} at level {level}')
    index = {}
    tri = bytearray()
    cx, cy, cz, radius = BOUNDS[wing]
    d2 = reach = 0
    for obj in objects:
        check(obj.type == 'MESH' and not obj.modifiers, f'Bake modifiers on {obj.name}')
        for positions, swatch in mesh_rows(obj, obj.data):
            for x, y, z in positions:
                check(z >= 4000, f'{obj.name}: intrudes into the court, z={z}')
                d2 = max(d2, x*x + y*y + z*z)
                reach = max(reach, (x-cx)**2 + (y-cy)**2 + (z-cz)**2)
                # sk_paint uses vertical capture coordinates as palette keys.
                key = (x, y, z, 0, 3*swatch-126, 0)
                tri.extend(struct.pack('<H', index.setdefault(key, len(index))))
    sphere = 1 + isqrt(d2-1)
    check(sphere <= 32767 and len(index) <= 24576, 'Outside game buffer')
    check(reach <= radius**2, f'{wing} clipping risk, need {1+isqrt(reach-1)}')
    out = bytearray(struct.pack('<III', len(index), len(tri)//6, sphere))
    for key in index:
        out.extend(struct.pack('<hhhbbb', *key))
    print(f'{wing}-{level}.hg   {len(objects):3} solids  {len(index):5} verts  '
          f'{len(tri)//6:5} tris  {sphere:5} radius  {isqrt(reach-1)+1:4} local')
    return bytes(out+tri)


def assembled(level):
    """Flag detached components in the assembled source geometry."""
    solids = {}
    for obj in bpy.context.scene.objects:
        if obj.get('detail') == level:
            solids[obj.name] = BVHTree.FromPolygons(
                [obj.matrix_world @ v.co for v in obj.data.vertices],
                [face.vertices[:] for face in obj.data.polygons])
    todo = [min(solids)]
    unchecked = set(solids) - set(todo)
    while todo:
        part = solids[todo.pop()]
        for name in sorted(unchecked):
            if part.overlap(solids[name]):
                unchecked.remove(name)
                todo.append(name)
    check(not unchecked, f'Detached components at tier {level}: {sorted(unchecked)}')


def main():
    option = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    check(bpy.data.filepath, 'Open a Blender scene first')
    if len(option) == 3 and option[0] == '--one':
        choices = {f'{wing}-{i}.hg': (i, wing) for wing in BOUNDS for i in range(3)}
        check(option[1] in choices, 'Choose one of the nine palace parts')
        result = export(*choices[option[1]])
        with Path(option[2]).open('xb') as target:
            target.write(result)
        print('Wrote', option[1], len(result), 'bytes')
        return
    check(option in ([], ['--write']), 'Use -- --write or -- --one NAME NEW_PATH')
    bundles = {HERE / f'{wing}-{i}.hg': export(i, wing)
               for i in range(3) for wing in BOUNDS}
    for i in range(3):
        assembled(i)
        n = sum(len(bundles[HERE/f'{wing}-{i}.hg']) for wing in BOUNDS)
        check(n <= 140000, f'Tier {i} too large at {n} bytes for this build')
        print(f'Detail {i} totals {n} bytes.')
    for path, data in bundles.items():
        if option:
            path.write_bytes(data)
        else:
            check(path.read_bytes() == data, f'Out of date: {path.name}')
    print('Created 9 meshes.' if option else 'Verified all 9 meshes byte for byte.')


if __name__ == '__main__':
    main()

