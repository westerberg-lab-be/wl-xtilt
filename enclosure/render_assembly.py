"""Render the device's pictures and write the shareable 3D model. Runs inside Blender:

    PYTHONPATH=. python3 enclosure/gen_assembly.py --parts /tmp/tilt-parts
    blender -b -P enclosure/render_assembly.py -- /tmp/tilt-parts [view ...] [--draft|--points]

Writes docs/media/render-<view>.png (transparent ground) and render-<view>.json (where each
labelled feature lands in the picture, for docs/figures/gen_diagrams.py), and with the view
name `model`, model/wl-xtilt.glb and model/wl-xtilt.stl. --points rewrites only the .json files. Blender 4.5.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
argv = sys.argv[sys.argv.index("--") + 1:]
DRAFT = "--draft" in argv
POINTS = "--points" in argv
argv = [a for a in argv if not a.startswith("--")]
PARTS, VIEWS = Path(argv[0]), argv[1:] or ["hero", "exploded", "panel", "board", "model"]
MM = 0.01                         # Blender units per millimetre


def lin(hexcode):
    c = [int(hexcode[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)


def material(name, colour, rough=0.5, metal=0.0, coat=0.0, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = lin(colour)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.02, 0.02, 0.02)
    return m


LOOK = {
    "base": ("#C6CAD0", 0.55, 0, 0, 0.12), "lid": ("#C6CAD0", 0.55, 0, 0, 0.12),
    "bnc": ("#C4C8CE", 0.24, 1.0), "bnc_pin": ("#C8A450", 0.25, 1.0),
    "bank": ("#1B2636", 0.35, 0, 0.3), "bushings": ("#C8A450", 0.3, 1.0),
    "lid_inserts": ("#C8A450", 0.3, 1.0), "lid_screws": ("#B9BEC6", 0.28, 1.0),
    "plungers": ("#B9BEC6", 0.28, 1.0),
    "light_pipes": ("#EEF1F4", 0.12, 0, 0.6), "plate": ("#16202E", 0.5),
    "plate_screws": ("#B9BEC6", 0.28, 1.0), "pack": ("#39424F", 0.45),
    "lead_pos": ("#8E2020", 0.45), "lead_neg": ("#10161F", 0.45),
}

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
groups = {}

for name, look in LOOK.items():
    bpy.ops.wm.stl_import(filepath=str(PARTS / f"{name}.stl"), global_scale=MM)
    ob = bpy.context.object
    ob.name = name
    ob.data.materials.clear()
    ob.data.materials.append(material(name, *look))
    bpy.ops.object.shade_auto_smooth(angle=math.radians(32))
    groups[name] = [ob]

# The board: KiCad's own GLB, in metres, y-up converted by the importer; place it by its
# known corner (board (0, 0) is the enclosure's (-48, +33), bottom face 9.0 mm up).
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(PARTS / "board.glb"))
new = [o for o in bpy.data.objects if o not in before]
root = bpy.data.objects.new("board", None)
scene.collection.objects.link(root)
for o in new:
    if o.parent is None:
        o.parent = root
root.scale = (1000 * MM,) * 3
root.location = (-48 * MM, 33 * MM, 9.0 * MM)
groups["board"] = [root]
for o in root.children_recursive:                 # black mask, as ordered
    if o.type == "MESH" and "soldermask" in o.data.name.lower():
        o.data.materials.clear()
        o.data.materials.append(bpy.data.materials.get("mask")
                                or material("mask", "#0C0F14", 0.55))
bpy.context.view_layer.update()

# ---------------------------------------------------------------- light, ground, camera
world = bpy.data.worlds.new("w")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.9, 0.94, 1.0, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.42


def area(loc, target, size, power):
    d = bpy.data.lights.new("a", "AREA")
    d.shape, d.size, d.energy = "DISK", size, power
    o = bpy.data.objects.new("a", d)
    scene.collection.objects.link(o)
    o.location = loc
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


area((-2.2, -2.4, 3.6), (0, 0, 0.3), 1.6, 105)    # key
area((3.4, -1.2, 1.8), (0, 0, 0.4), 2.4, 38)      # fill
area((0.2, 3.0, 3.6), (0, 0, 0.5), 2.0, 60)       # rim

bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.0005))
ground = bpy.context.object
ground.is_shadow_catcher = True

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam

scene.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "METAL"
    prefs.get_devices()
    for d in prefs.devices:
        d.use = d.type == "METAL"
    scene.cycles.device = "GPU"
except Exception as e:                            # no GPU: slower, same picture
    print("CPU render:", e)
scene.render.threads_mode, scene.render.threads = "FIXED", 4
scene.cycles.samples = 48 if DRAFT else 160
scene.cycles.use_denoising = True
scene.render.film_transparent = True
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Medium High Contrast"
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"


def features():
    """Features worth a label, millimetres in the enclosure's frame (z from the chair face)."""
    from_board = lambda x, y, z: Vector((x - 48, 33 - y, z))
    top = 10.6
    return {
        "bnc": from_board(57.65, 8.65, 24.3), "switch": from_board(9.46, 59.2, 27.5),
        "test": from_board(32.54, 50.08, 27.5), "trim": from_board(82.0, 30.45, 27.5),
        "gauge1": from_board(5.44, 64.53, 27.9), "gauge2": from_board(11.19, 64.53, 27.9),
        "gauge3": from_board(16.95, 64.53, 27.9), "sensor": from_board(24.0, 18.0, top + 2.2),
        "bank": from_board(62.2, 61.2, top + 14), "plate": Vector((65, -36, 100)),
        "test_button": from_board(32.54, 50.08, top + 4.3),
        "trimmer": from_board(81.5, 31.5, top + 11), "insert": from_board(78, 52, 8.5),
        "pack": Vector((86, 0, 70)), "lead": Vector((30, -55, 13)),
        "lid": Vector((-30, 10, 27.5)), "base": Vector((-51, -30, 12)),
        "board": from_board(52, 65.5, top), "saddle": Vector((-5, -39, 12)),
        "j1": from_board(41.6, 62, top + 4), "plunger": from_board(24, 11.7, 14),
        "screw": Vector((44, 40, 31.5)), "on": Vector((-47.6, -26, 27.5)),
    }


BASE_LOC = {k: [o.location.copy() for o in v] for k, v in groups.items()}


def offset(name, dx=0.0, dy=0.0, dz=0.0):
    for o, p in zip(groups[name], BASE_LOC[name]):
        o.location = p + Vector((dx, dy, dz)) * MM


def show(*names):
    for n, obs in groups.items():
        for o in obs:
            for c in [o, *o.children_recursive]:
                c.hide_render = n not in names


def reset():
    for n in groups:
        offset(n)
    show(*groups)
    ground.hide_render = False


def shoot(view, eye, target, lens, res, ortho=None, moved=None):
    """Render `view`; `moved` maps a feature to the part offset it rides on, in mm."""
    cam.location = Vector(eye) * MM
    cam.rotation_euler = ((Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
                          if ortho is None else (0, 0, 0))
    cam.data.type = "ORTHO" if ortho else "PERSP"
    if ortho:
        cam.data.ortho_scale = ortho * MM
    cam.data.lens = lens
    cam.data.clip_end = 100
    k = 0.5 if DRAFT else 1.0
    scene.render.resolution_x, scene.render.resolution_y = int(res[0] * k), int(res[1] * k)
    out = ROOT / "docs/media" / f"render-{view}.png"
    scene.render.filepath = str(out)
    bpy.context.view_layer.update()
    pts = {}
    for n, p in features().items():
        q = p + Vector((moved or {}).get(n, (0, 0, 0)))
        c = world_to_camera_view(scene, cam, q * MM)
        pts[n] = [round(c.x, 5), round(1 - c.y, 5)]
    out.with_suffix(".json").write_text(json.dumps(
        {"size": list(res), "points": pts}, indent=1) + "\n")
    if POINTS:
        return
    bpy.ops.render.render(write_still=True)
    print("rendered", out)


for view in VIEWS:
    reset()
    if view == "hero":
        shoot("hero", (-120, -385, 250), (20, -4, 47), 64, (2400, 1700))
    elif view == "exploded":
        up = {"lid": 74, "light_pipes": 74, "plungers": 60, "board": 34, "bnc": 34, "bnc_pin": 34, "bank": 34}
        for n, dz in up.items():
            offset(n, dz=dz)
        out_x = {"plate": 30, "plate_screws": 48, "pack": 78}
        for n, dx in out_x.items():
            offset(n, dx=dx)
        offset("bushings", dz=14)
        offset("lid_screws", dz=92)
        offset("lid_inserts", dz=-14)
        show(*[g for g in groups if not g.startswith("lead")])
        ride = {k: (0, 0, 34) for k in ("bnc", "sensor", "bank", "board", "j1")}
        ride |= {k: (0, 0, 74) for k in ("lid", "switch", "test", "trim", "gauge1", "gauge2",
                                         "gauge3")}
        ride |= {"insert": (0, 0, 14), "plate": (30, 0, 0), "pack": (78, 0, 0),
                 "screw": (0, 0, 92), "plunger": (0, 0, 60)}
        shoot("exploded", (-215, -455, 250), (48, 0, 58), 76, (2400, 1700), moved=ride)
    elif view == "panel":
        show(*[g for g in groups if not g.startswith("lead")])
        ground.hide_render = True
        shoot("panel", (22, 0, 600), (22, 0, 0), 50, (2400, 1500), ortho=172)
    elif view == "board":
        show("board", "bnc", "bnc_pin", "bank")
        ground.location.z = 8.9 * MM
        shoot("board", (-95, -175, 215), (0, 0, 12), 74, (2400, 1700))
        ground.location.z = -0.0005
    elif view == "model":
        out = ROOT / "model"
        out.mkdir(exist_ok=True)
        # A light copy: no copper or silkscreen, coarser curves on the small parts.
        for o in list(groups["board"][0].children_recursive):
            if o.type != "MESH":
                continue
            if any(k in o.data.name.lower() for k in ("copper", "via", "pad", "silkscreen")):
                bpy.data.objects.remove(o)        # under the mask, or thinner than a print
                continue
            if len(o.data.polygons) > 400:
                d = o.modifiers.new("d", "DECIMATE")
                d.ratio = 0.3
        for n in ("lead_pos", "lead_neg", "bank", "bnc", "pack"):
            for o in groups[n]:
                d = o.modifiers.new("d", "DECIMATE")
                d.ratio = 0.12 if n.startswith("lead") else 0.5
        bpy.ops.object.select_all(action="DESELECT")
        for obs in groups.values():
            for o in obs:
                for c in [o, *o.children_recursive]:
                    c.select_set(True)
        bpy.ops.export_scene.gltf(filepath=str(out / "wl-xtilt.glb"), use_selection=True,
                                  export_apply=True, export_yup=True)
        bpy.ops.wm.stl_export(filepath=str(out / "wl-xtilt.stl"), export_selected_objects=True,
                              global_scale=1 / MM, apply_modifiers=True)
        for f in sorted(out.iterdir()):
            print(f"wrote model/{f.name} {f.stat().st_size / 1e6:.1f} MB")
