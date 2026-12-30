"""Sunskip 64, Concert of Swallows. Run with Blender's bundled Python."""
from pathlib import Path
from math import cos, radians, sin, tau
import sys
import bpy
from mathutils import Vector

HOME = Path(__file__).resolve().parent
STONE, INK, GOLD, ROSE = 13, 17, 5, 27


def dyes():
    """One named material per swatch, using the same sRGB colors as the court."""
    source = (HOME.parent/'game/palace.txt').read_text()
    rgb = bytes.fromhex(source.split('data PAL_COLOURS =', 1)[1].split('fn pal_ink', 1)[0])
    assert len(rgb) == 216

    def linear(c):
        x = c/255
        return x/12.92 if x <= .04045 else ((x+.055)/1.055)**2.4

    mats = []
    for ink in range(72):
        name = ['Sun', 'Shell', 'Lapis', 'Silk', 'Leaf', 'Bay', 'Violet', 'Fire', 'Cloud'][ink//8]
        mat = bpy.data.materials.new(f'{ink:02d} {name}')
        mat['pal_swatch'] = ink
        mat.diffuse_color = tuple(linear(c) for c in rgb[3*ink:3*ink+3]) + (1,)
        mats.append(mat)
    return mats


class Studio:
    """Author in integer court units. One Blender meter spans 1000 units."""

    def __init__(self, level, wing, collection, palette):
        self.level = level
        self.wing = wing
        self.collection = collection
        self.palette = palette
        self.side = {'west': -1, 'east': 1, 'sun': 0}[wing]
        self.count = 0

    def pick(self, low, mid, high):
        return (low, mid, high)[self.level]

    def solid(self, name, points, polygons, tints):
        self.count += 1
        name = f'{self.level}/{self.wing}/{self.count:02d} {name}'
        assert len(polygons) == len(tints)
        vertices = [tuple(round(p)/1000 for p in v) for v in points]
        pivot = tuple((min(v[i] for v in vertices)+max(v[i] for v in vertices))*.5
                      for i in range(3))
        vertices = [tuple(v[i]-pivot[i] for i in range(3)) for v in vertices]
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], polygons)
        if mesh.validate(verbose=True):
            raise ValueError(name)
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        ob.location = pivot
        ob['wing'] = self.wing
        ob['detail'] = self.level
        self.collection.objects.link(ob)
        used = {}
        for poly, base in zip(mesh.polygons, tints):
            # Bake a clear late-afternoon key light into the flat game palette.
            nx, ny, nz = poly.normal
            lit = -.72*nx - .34*ny + .61*nz
            lift = 1 if lit > .58 else 0 if lit > .09 else -1 if lit > -.47 else -2
            code = base//8*8 + min(7, max(0, base%8+lift))
            if code not in used:
                used[code] = len(used)
                mesh.materials.append(self.palette[code])
            poly.material_index = used[code]
        return ob

    def lathe(self, name, x, depth, n, courses, squash=1, tilt=0, lift=0):
        """Stack (altitude, radius, swatch below this ring) courses."""
        shape = []
        faces = [tuple(reversed(range(n)))]
        tints = [courses[0][2]]
        for h, radius, tint in courses:
            start = len(shape)
            for i in range(n):
                a = tau*(i-.5)/n
                dx = radius*sin(a)
                if tilt:
                    dx, z = dx*cos(tilt)+h*sin(tilt), h*cos(tilt)-dx*sin(tilt)
                else:
                    z = h
                shape.append((x+dx, depth-radius*squash*cos(a), z+lift))
                if start:
                    u, v = start+i, start+(i+1)%n
                    faces.append((u-n, v-n, v, u))
                    tints.append(tint)
        faces.append(tuple(range(start, start+n)))
        tints.append(courses[-1][2])
        return self.solid(name, shape, faces, tints)

    def relief(self, name, outline, front, thick, tint, sides=None):
        """Extrude an X/Z outline between two Blender Y planes."""
        if sum(a*v-b*u for (a,b),(u,v) in zip(outline, outline[1:]+outline[:1])) < 0:
            outline = outline[::-1]
        n = len(outline)
        points = [(x, d, h) for d in (front, front+thick) for x,h in outline]
        faces = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
        for i in range(n):
            j = (i+1)%n
            faces.append((i, i+n, j+n, j))
        return self.solid(name, points, faces, [tint, tint]+[tint if sides is None else sides]*n)

    def bar(self, name, x1, x2, front, thick, h1, h2, tint):
        return self.relief(name, [(x1,h1), (x2,h1), (x2,h2), (x1,h2)], front, thick, tint)

    def badge(self, name, x, depth, h, radius, t, n, tint, points=1):
        vertices = []
        for i in range(n):
            a = tau*i/n
            r = radius if i%2 == 0 else radius*points
            vertices.append((x+r*sin(a), h+r*cos(a)))
        return self.relief(name, vertices, depth, t, tint)


def swallow(s, x, d, h, scale, tint, name='Swallow'):
    # Head forward, wings lifted and long divided tail. This is an inlaid solid.
    wing = [(0, 140), (56, 117), (93, 57), (244, 190), (412, 219),
            (614, 345), (527, 143), (356, 38), (435, 36),
            (248, -69), (115, -75), (161, -277), (0, -154)]
    if s.level < 2:
        wing = [(0, 125), (97, 42), (613, 322), (414, 23),
                (125, -78), (174, -277), (0, -132)]
    body = wing + [(-px, z) for px, z in wing[-2:0:-1]]
    s.relief(name, [(x+scale*a, h+scale*b) for a,b in body],
             d, max(54, scale*155), tint)


def gallery(s, side, outer):
    # Each arcade is a single pierced stone course. The sky can be seen
    # through both faces of every opening at a shallow approach angle.
    start, end = (5790, 8030) if outer else (1370, 5050)
    bottom, top = (120, 2210) if outer else (2190, 3920)
    d = 5770 if outer else 5630
    n = s.pick(1, 2, 2) if outer else s.pick(2, 3, 3)
    width = (end-start)/n
    spring = top-890
    x0, x1 = sorted((side*start, side*end))
    path = [(x0, bottom)]
    curve = s.pick(2, 2 if outer else 4, 6)
    for i in range(n):
        x = x0+width*(i+.5)
        half = width/2-119
        path.append((x-half, bottom))
        for j in range(curve+1):
            angle = tau*j/(2*curve)
            path.append((x-half*cos(angle), spring+642*sin(angle)))
        path.append((x+half, bottom))
        if s.level == 2:
            s.badge('Sun key', x, d-71, top-96, 136, 131, 4, GOLD)
            for flank in (-1, 1):
                y = x+flank*half
                s.bar('Springer', y-85, y+85, d-69, 242, spring-84, spring+25, 14)
    path.extend([(x1, bottom), (x1, top), (x0, top)])
    s.relief('Palatine arcade', path, d, 1070, STONE, 11)
    if not outer or s.level:
        s.bar('Arcade plinth', x0, x1, d-55, 1160, -690, bottom+32, 11)
    s.relief('Stormglass gallery', [(x0-76,top-15), (x1+76,top-15),
              (x1-180,top+303), (x0+180,top+303)], d-106, 1261, 19, 21)
    if s.level:
        s.bar('Gallery fascia', x0-78, x1+78, d-146, 1302, top-59, top+32, GOLD)
    if s.level == 2:
        s.bar('Stone crest', x0+53, x1-53, d+82, 915, top+295, top+389, 12)
        for i in range(1,n):
            x = x0+width*i
            s.badge('Finch seal', x, d-65, top-330, 130, 101, 6, 21)
            s.badge('Seam diamond', x, d-83, top-330, 85, 91, 4, 5)


def lancet(s, x, d, lo, hi, w, shade, faceted):
    tip = hi-min(w*1.4, (hi-lo)*.4)
    if faceted:
        shoulder = [(x+w, tip), (x+w*.64, hi-w*.58), (x,hi),
                    (x-w*.64, hi-w*.58), (x-w, tip)]
    else:
        shoulder = [(x+w,tip), (x,hi), (x-w,tip)]
    s.relief('Lantern opening', [(x-w,lo), (x+w,lo)] + shoulder, d, 168, shade)
    if faceted:
        s.bar('Sill', x-w-49, x+w+49, d-32, 113, lo-59, lo+9, 14)
        s.badge('Chalice', x, d-28, lo+(hi-lo)*.63, w*.64, 51, 4, 44)


def solar(s):
    x, z = 0, 7390
    f = s.pick(8, 10, 16)
    r = 1740/cos(tau/(2*f))
    base = [(-660, r, 10), (3580, r, 12), (3730, r+119, 10)]
    if not s.level:
        body = [base[0], (4770,r+119,13), (4930,r+311,4),
                (5470,1660,42), (5920,1000,43), (6080,233,44), (6420,147,4)]
    elif s.level == 1:
        body = base+[(4670,r+119,14), (4770,r+213,11), (4930,r+311,5),
                    (5300,1820,42), (5570,1590,43), (5650,1520,5),
                    (5890,1110,43), (6070,572,44), (6110,219,45), (6420,147,4)]
    else:
        body = base+[(3800,r+119,4), (3870,r+125,15),
                (4600,r+125,13), (4700,r+194,11), (4770,r+260,19),
                (4840,r+312,18), (4930,r+312,5), (5030,2023,41),
                (5290,1870,42), (5450,1730,43), (5600,1610,43),
                (5650,1580,5), (5810,1400,43), (5950,1120,44),
                (6060,787,44), (6110,414,45), (6140,221,6),
                (6250,179,5), (6420,147,4)]
    s.lathe('Daybreak drum', x, z, f, body)
    # Raised sun and swallow. All levels carry the same silhouette.
    s.badge('Sun wheel', x, z-197, 6660, 748, 392, s.pick(12,16,16), 4, .67)
    if not s.level:
        swallow(s, x, z-1920, 4240, 1.17, 18)
    else:
        s.badge('Solar enamel', x, z-246, 6660, 460, 95, s.pick(8,12,24), 6)
        swallow(s, x, z-372, 6630, .81, 18, 'Swallow in flight')
        # Raised escutcheon on the drum.
        s.badge('Compass rim', x, z-2030, 4250, 537, 252, s.pick(4,8,12), 4)
        s.badge('Meridian', x, z-2076, 4250, 440, 128, s.pick(4,8,12), 18)
        swallow(s, x, z-2170, 4250, .68, 6)
        for hand in (-1, 1):
            for j in range(s.pick(0, 1, 2)):
                px = hand*(769+j*510)
                depth = z-(1859**2-px**2)**.5-90
                lancet(s, px, depth, 3960, 4560, 115, INK, False)
    if s.level == 2:
        # Thin gilded vertical ribs following the crown's profile.
        for i in range(8):
            angle = tau*(i+.5)/8
            a = [(h, radius) for h, radius, _ in body if 4930 <= h <= 6110]
            points = []
            for h, radius in a:
                for u, r0 in ((-.018,radius+19), (.018,radius+19), (0,radius-124)):
                    points.append((x+sin(angle+u)*r0, z-cos(angle+u)*r0, h))
            faces = [(2,1,0)]
            for j in range(3,len(points),3):
                for k in range(3):
                    l, r0 = j+k, j+(k+1)%3
                    faces.append((l-3,r0-3,r0,l))
            faces.append(tuple(range(len(points)-3,len(points))))
            s.solid('Golden rib', points, faces, [5]*len(faces))
    for side in (-1, 1):
        gallery(s, side, False)
        if s.level:
            s.lathe('Little aviary', side*3080, 7020, s.pick(4, 5, 9), [
                    (1800,510,12), (4340,534,14), (4450,612,4),
                    (4820,333,20), (5340,57,21), (5520,45,4)])
            if s.level == 2:
                lancet(s, side*3080, 6474, 4030, 4350, 98, 17, True)
                s.badge('Spire', side*3080, 6892, 5590, 156, 257, 4, 5)


def pennant(s, x, depth, top):
    # A forked wind streamer that points east on both spires.
    tail = [(0,0),(680,124),(476,273),(801,430),(0,374)]
    if s.level:
        tail = [(0,0),(276,78),(472,26),(818,112),(581,250),
                (846,456),(490,391),(301,450),(0,376)]
    s.relief('Sun streamer', [(x+u, top-509+v) for u,v in tail],
             depth-41, 82, ROSE, 25)
    if s.level:
        s.badge('Silk lozenge', x+235, depth-76, top-257, 114, 46, 4, GOLD)
        s.badge('Spear tip', x, depth-95, top+23, 127, 189, 4, 5)


def beacon(s):
    x, d = 5360*s.side, 5170
    n = s.pick(6, 8, 12)
    # Keep the front of each facet near the painting's outer edge.
    factor = 1/cos(tau/(2*n))
    if not s.level:
        rings = [(-673,819,10), (2350,768,13), (2620,980,10),
                 (2740,980,4), (3520,920,14), (3660,1090,18),
                 (4370,548,20), (5520,55,21), (6110,41,5)]
    elif s.level == 1:
        rings = [(-673,819,10), (195,819,11), (2190,781,13), (2500,1002,11),
                 (2610,984,5), (3490,900,14), (3610,1072,11), (3740,1089,4),
                 (4080,755,20), (4370,519,21), (4450,506,4), (5490,54,20),
                 (6110,41,5)]
    else:
        rings = [(-673,946,10),(0,921,11),(120,923,12),(227,831,14),
                 (312,830,5),(423,781,12),(2058,781,13),
                 (2130,807,14),(2220,818,5),(2260,883,4),
                 (2500,996,11),(2610,998,4),(2690,955,14),
                 (2770,919,12),(3490,919,14),(3560,980,12),
                 (3620,1060,11),(3700,1091,18),(3790,1091,4),
                 (3830,1001,5),(3990,816,20),(4210,609,20),
                 (4370,510,21),(4450,517,5),(4540,467,19),
                 (4800,325,20),(5320,137,21),(5380,139,5),
                 (5520,60,21),(6110,39,4)]
    s.lathe('Beacon of the morning', x, d, n, [(h,r*factor,k) for h,r,k in rings])
    pennant(s, x, d, 6110)
    lancet(s, x, d-960, 2790, 3410, 131, 17, s.level == 2)
    s.relief('Garnet standard', [(x-214,2090),(x-214,1040),(x,786),
             (x+214,1040),(x+214,2090)], d-842, 125, 26, 25)
    if s.level:
        s.badge('Day kite', x, d-880, 1550, 162, 55, 4, 5)
        s.bar('Banner rail', x-289,x+289,d-895,153,2020,2100,4)
        for hand in (-1,1):
            lancet(s, x+hand*574, d-811, 2790, 3410, 112, 17, False)
    if s.level == 2:
        # Outer galleries are exposed to the promenade. Repeat the openings
        # around the drum, rather than stretching front-facing windows.
        for j in (3, 4, 6, 8, 9):
            ang = tau*j/n
            ob = s.relief('Side lantern', [(-111,2790),(111,2790),(111,3250),
                          (0,3410),(-111,3250)], -37,74,17)
            ob.rotation_euler.z = ang
            ob.location.x = (x+915*sin(ang))/1000
            ob.location.y = (d-915*cos(ang))/1000
        for hand in (-1,1):
            s.badge('Doublet', x+hand*423, d-733, 697, 118, 136, 4, GOLD)
            s.bar('Lower seam', x+hand*305-29,x+hand*305+29,d-787,130,388,2110,14)
    gallery(s, s.side, True)


def wind(s):
    x, z = -8110, 6110
    n = s.pick(5,6,10)
    if not s.level:
        shape = [(-650,570,10), (2340,554,13), (2460,664,5), (3080,123,20),
                 (3790,56,5)]
    elif s.level == 1:
        shape = [(-650,638,10), (2020,531,13), (2280,607,12), (2410,680,5),
                 (3060,105,20), (3820,44,4)]
    else:
        shape = [(-650,638,10), (240,617,13), (362,556,4), (2020,531,13),
                 (2280,607,12), (2410,680,5), (2590,401,20),
                 (2930,193,21), (3100,80,4), (3820,44,4)]
    if s.level:
        lancet(s,x,z-576,1130,1945,140,17,s.level == 2)
        s.bar('Crosswind', x-612,x+630,z-101,131,3305,3380,17)
    s.lathe('Wind watch', x,z,n,shape)
    # Side profile of the swift that guides Air Mail.
    swift = [(-787,101),(-204,0),(-487,435),(12,314),(247,122),
             (418,191),(718,7),(341,-62),(84,-198),(-286,-148),(-737,-302),(-491,-39)]
    if not s.level:
        swift = [(-778,160),(-210,20),(-484,480),(246,169),(715,29),
                 (28,-177),(-810,-310),(-503,-62)]
    s.relief('Weather swift', [(x+u,3750+h) for u,h in swift], z-99,197,26,18)
    if s.level:
        s.badge('Eye of the wind', x+403,z-143,3807,58,62,4,6)
        s.badge('Compass', x,z-165,3350,131,301,8,5)
    if s.level == 2:
        s.relief('Gilded feather',[(x-320,4070),(x+89,3888),(x-78,3888)],z-131,84,GOLD)
        for i in (-1,1):
            s.badge('Compass point',x+i*615,z-165,3350,110,193,4,4)


def observatory(s):
    x, z = 7980, 6110
    n = s.pick(6,7,12)
    # The eyepiece, optical tube and lens all share the same tilted axis.
    if not s.level:
        shape = [(-650,784,11), (2180,727,13), (2320,811,4),
                 (2910,513,50), (3060,242,51)]
        tube = [(-480,104,17), (604,199,17), (767,249,5)]
    elif s.level == 1:
        shape = [(-650,820,10), (1800,707,13), (2040,784,12), (2190,829,5),
                 (2650,711,50), (2860,586,51), (3050,111,52)]
        tube = [(-600,90,17), (-300,137,4), (543,171,18), (638,241,4),
                (792,241,5), (804,188,44)]
    else:
        shape = [(-650,820,10), (279,808,12), (393,740,5), (1800,707,13),
                 (2040,784,12), (2190,829,5), (2330,818,49),
                 (2650,711,50), (2860,586,51), (2990,389,52), (3050,111,52)]
        tube = [(-600,90,17), (-320,90,17), (-300,137,4), (355,171,18),
                (410,181,5), (601,207,17), (638,241,4), (792,241,5),
                (796,197,18), (804,188,44)]
    if s.level:
        lancet(s,x,z-747,956,1740,144,17,s.level == 2)
    s.lathe('Star chamber',x,z,n,shape)
    s.lathe('Meridian telescope',x+135,z-56,s.pick(4,5,10),tube,
            tilt=radians(54),lift=3190)
    if s.level == 2:
        s.badge('Meridian hinge',x+129,z-328,3163,182,385,12,4)
        s.badge('Hinge glass',x+129,z-364,3163,108,51,8,43)
        for j in (-1,1):
            s.badge('Twilight lens', x+j*415,z-698,1260,128,205,4,5)


def build(s):
    if not s.side:
        solar(s)
    else:
        beacon(s)
        if s.side < 0:
            wind(s)
        else:
            observatory(s)


def exhibition(scene):
    def camera(title, eye, focus, lens):
        lens_data = bpy.data.cameras.new(title)
        lens_data.lens = lens
        lens_data.clip_start = .04
        lens_data.clip_end = 200
        cam = bpy.data.objects.new(title, lens_data)
        scene.collection.objects.link(cam)
        cam.location = eye
        cam.rotation_euler = (Vector(focus)-cam.location).to_track_quat('-Z','Y').to_euler()
        return cam

    camera('Wind gallery', (-12, -5, 6.5), (-3, 6, 3.5), 35)
    camera('Eastern eye', (11, -3.5, 5.2), (3,6,3.5), 34)
    scene.camera = camera('Sunskip dawn', (0,-15.7,4.9), (0,6.5,3.2), 42)
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'FLAT'
    scene.display.shading.color_type = 'MATERIAL'
    scene.display.shading.show_specular_highlight = False
    scene.display.shading.show_cavity = False
    scene.display.shading.show_shadows = False
    scene.display.shading.show_object_outline = False
    scene.world = bpy.data.worlds.new('Larkspur')
    scene.world.color = (.23,.54,.94)
    scene.view_settings.view_transform = 'Standard'
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == 'VIEW_3D':
                view = area.spaces.active
                view.region_3d.view_perspective = 'CAMERA'
                view.shading.light = 'FLAT'
                view.shading.color_type = 'MATERIAL'
                view.overlay.show_overlays = False


def assemble():
    args = sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if len(args) != 1 or not args[0].endswith('.blend'):
        raise ValueError('Pass -- /new/path/to/Concert.blend')
    destination = Path(args[0]).resolve()
    if destination.exists():
        raise FileExistsError(destination)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    mats = dyes()
    for k, label in enumerate(['Flight', 'Gallery', 'Festival']):
        group = bpy.data.collections.new(f'{k} {label}')
        scene.collection.children.link(group)
        for wing in ('sun', 'east', 'west'):
            part = bpy.data.collections.new(f'{k} {wing.title()}')
            group.children.link(part)
            build(Studio(k, wing, part, mats))
        bpy.context.view_layer.update()
        bpy.context.view_layer.layer_collection.children[group.name].hide_viewport = (k != 2)
        group.hide_render = (k != 2)
    exhibition(scene)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(destination), compress=True)


if __name__ == '__main__':
    assemble()

