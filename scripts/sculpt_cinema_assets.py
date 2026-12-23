#!/usr/bin/env python3
"""
Blender 4.0.2 Headless Procedural 3D Asset Sculptor for MovingData Cinema3D.

Uses Blender's real CAD/organic modeling engine (Metaballs, Voxel Remesh, Smooth,
Bezier Bevel Curves, Involute Gear Profiles, Subdivision Surface, Wave Displace)
to sculpt crisp, organic hero 3D meshes and export them as ultra-compact
quantized JS BufferGeometry bundles under `assets/models/` for zero-dependency
offline Three.js WebGL2 rendering in CI.

Run:
    blender --background --python scripts/sculpt_cinema_assets.py
"""
from __future__ import annotations

import base64
import json
import math
import struct
from pathlib import Path

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "assets" / "models"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def eval_to_tri_arrays(objs: list[bpy.types.Object], scale: float = 1.0, center_xyz: tuple[float, float, float] | None = None) -> dict:
    """Evaluate modifiers, triangulate, merge objects, compute smooth normals, and pack quantized int16 buffers."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    positions: list[float] = []
    normals: list[float] = []
    indices: list[int] = []
    v_offset = 0

    for obj in objs:
        ev = obj.evaluated_get(depsgraph)
        mesh = ev.to_mesh()
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bmesh.ops.transform(bm, matrix=obj.matrix_world, verts=bm.verts)
        bmesh.ops.triangulate(bm, faces=bm.faces)
        bm.normal_update()

        tmp = bpy.data.meshes.new("_tmp_export")
        bm.to_mesh(tmp)
        bm.free()
        ev.to_mesh_clear()

        # Blender is Z-up; convert to Three.js Y-up: (x, y, z)_three = (x, z, -y)_blender
        for v in tmp.vertices:
            tx = v.co.x * scale
            ty = v.co.z * scale
            tz = -v.co.y * scale
            if center_xyz:
                tx -= center_xyz[0]
                ty -= center_xyz[1]
                tz -= center_xyz[2]
            positions.extend((tx, ty, tz))
            nx = v.normal.x
            ny = v.normal.z
            nz = -v.normal.y
            nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            normals.extend((nx / nl, ny / nl, nz / nl))

        for poly in tmp.polygons:
            if len(poly.vertices) == 3:
                a, b, c = poly.vertices
                indices.extend((v_offset + a, v_offset + b, v_offset + c))

        v_offset += len(tmp.vertices)
        bpy.data.meshes.remove(tmp)

    # Quantize positions to int16 (min/max bounding box) and normals to int8 -> ~75% smaller!
    xs = positions[0::3]
    ys = positions[1::3]
    zs = positions[2::3]
    bmin = [min(xs), min(ys), min(zs)]
    bmax = [max(xs), max(ys), max(zs)]
    span = [max(1e-6, bmax[i] - bmin[i]) for i in range(3)]

    p_q = bytearray()
    for i in range(0, len(positions), 3):
        for k in range(3):
            u = (positions[i + k] - bmin[k]) / span[k]
            iv = max(0, min(65535, int(round(u * 65535.0))))
            p_q.extend(struct.pack("<H", iv))

    n_q = bytearray()
    for val in normals:
        iv = max(-127, min(127, int(round(val * 127.0))))
        n_q.extend(struct.pack("<b", iv))

    use_u32 = v_offset > 65535
    i_buf = bytearray()
    fmt = "<I" if use_u32 else "<H"
    for idx in indices:
        i_buf.extend(struct.pack(fmt, idx))

    return {
        "vCount": v_offset,
        "iCount": len(indices),
        "u32": use_u32,
        "bmin": [round(v, 5) for v in bmin],
        "bmax": [round(v, 5) for v in bmax],
        "pos": base64.b64encode(bytes(p_q)).decode("ascii"),
        "norm": base64.b64encode(bytes(n_q)).decode("ascii"),
        "idx": base64.b64encode(bytes(i_buf)).decode("ascii"),
    }


def make_curve_tube(name: str, pts_with_rad: list[tuple[float, float, float, float]], bevel_res: int = 4, res_u: int = 10) -> bpy.types.Object:
    """Create a smooth tapered 3D anatomical tube along Catmull/NURBS control points (Blender Z-up)."""
    cdata = bpy.data.curves.new(name, type="CURVE")
    cdata.dimensions = "3D"
    cdata.resolution_u = res_u
    cdata.bevel_depth = 1.0
    cdata.bevel_resolution = bevel_res
    cdata.use_fill_caps = True

    spline = cdata.splines.new("NURBS")
    spline.points.add(len(pts_with_rad) - 1)
    for i, (x, y, z, r) in enumerate(pts_with_rad):
        spline.points[i].co = (x, y, z, 1.0)
        spline.points[i].radius = r
    spline.use_endpoint_u = True

    obj = bpy.data.objects.new(name, cdata)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# ===========================================================================
# BUNDLE 1: ANATOMICAL CARDIAC CINEMA ASSETS (ep33)
# ===========================================================================
def build_cardiac_bundle() -> None:
    models: dict[str, dict] = {}

    # 1A. Organic Sculpted Anatomical Human Heart (Metaballs -> Mesh -> Smooth!)
    clear_scene()
    mb = bpy.data.metaballs.new("HeartMeta")
    mb.resolution = 0.068
    mb.threshold = 0.62
    mb_obj = bpy.data.objects.new("HeartMetaObj", mb)
    bpy.context.scene.collection.objects.link(mb_obj)

    # Anatomical chambers (Blender Z-up: +X viewer-right/anatomical-left, -Y front, +Z up)
    blobs = [
        # Unifying muscular core so silhouette is a classic seamless anatomical heart!
        ("ELLIPSOID", (0.04, -0.04,  0.04), (0.86, 0.68, 0.92), (0.08, 0.14, -0.10), 1.35),
        # Left ventricle tapering smoothly down to apex
        ("ELLIPSOID", (0.24, -0.06, -0.26), (0.64, 0.54, 0.78), (0.14, 0.26, -0.18), 1.22),
        ("ELLIPSOID", (0.38, -0.10, -0.66), (0.38, 0.34, 0.48), (0.18, 0.30, -0.18), 1.08),
        # Right ventricle wrapping anteriorly
        ("ELLIPSOID", (-0.28, -0.18, -0.12), (0.56, 0.46, 0.68), (0.10, -0.18, 0.16), 1.15),
        # Right atrium (upper-right rounded chamber)
        ("ELLIPSOID", (-0.52,  0.04,  0.42), (0.44, 0.40, 0.46), (0.0, -0.12, 0.0), 1.08),
        # Left atrium (posterior-superior chamber)
        ("ELLIPSOID", ( 0.22,  0.28,  0.50), (0.46, 0.38, 0.40), (-0.08, 0.12, 0.0), 1.05),
    ]
    for kind, loc, sz, rot, stiff in blobs:
        el = mb.elements.new(type=kind)
        el.co = loc
        el.size_x, el.size_y, el.size_z = sz
        el.rotation = Euler(rot).to_quaternion()
        el.radius = 1.0
        el.stiffness = stiff * 1.6

    bpy.context.view_layer.objects.active = mb_obj
    mb_obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    heart_obj = bpy.context.active_object
    sm = heart_obj.modifiers.new("Smooth", "SMOOTH")
    sm.factor = 0.65
    sm.iterations = 6
    dec = heart_obj.modifiers.new("Decimate", "DECIMATE")
    dec.ratio = 0.72
    models["heart"] = eval_to_tri_arrays([heart_obj], scale=1.0)

    # 1B. Surface Coronary Artery Tree SNAPPED directly onto the sculpted heart myocardium!
    # Keep heart_obj alive so every coronary waypoint hugs the real epicardial contour!
    deps = bpy.context.evaluated_depsgraph_get()
    heart_eval = heart_obj.evaluated_get(deps)

    def make_snapped_coronary(name: str, pts_with_rad: list[tuple[float, float, float, float]]) -> bpy.types.Object:
        # Subdivide waypoints densely and project each onto the evaluated heart surface + 0.015 normal offset
        dense: list[tuple[float, float, float, float]] = []
        for idx in range(len(pts_with_rad) - 1):
            p0, p1 = pts_with_rad[idx], pts_with_rad[idx + 1]
            steps = 3
            for s in range(steps):
                u = s / steps
                x = p0[0] + (p1[0] - p0[0]) * u
                y = p0[1] + (p1[1] - p0[1]) * u
                z = p0[2] + (p1[2] - p0[2]) * u
                r = p0[3] + (p1[3] - p0[3]) * u
                ok, loc, norm, _ = heart_eval.closest_point_on_mesh(Vector((x, y, z)))
                if ok:
                    sp = loc + norm.normalized() * 0.016
                    dense.append((sp.x, sp.y, sp.z, r))
                else:
                    dense.append((x, y, z, r))
        # Final capillary tip
        p_last = pts_with_rad[-1]
        ok, loc, norm, _ = heart_eval.closest_point_on_mesh(Vector((p_last[0], p_last[1], p_last[2])))
        if ok:
            sp = loc + norm.normalized() * 0.012
            dense.append((sp.x, sp.y, sp.z, p_last[3]))
        else:
            dense.append(p_last)
        return make_curve_tube(name, dense, bevel_res=3, res_u=6)

    coronaries = [
        make_snapped_coronary("LAD", [
            (0.14, -0.40,  0.42, 0.022),
            (0.10, -0.60,  0.10, 0.019),
            (0.16, -0.64, -0.24, 0.015),
            (0.28, -0.52, -0.54, 0.010),
            (0.38, -0.30, -0.78, 0.005),
        ]),
        make_snapped_coronary("Diag1", [
            (0.12, -0.60,  0.06, 0.015),
            (0.42, -0.52, -0.14, 0.012),
            (0.68, -0.28, -0.34, 0.008),
            (0.76, -0.02, -0.48, 0.004),
        ]),
        make_snapped_coronary("Diag2", [
            (0.18, -0.62, -0.28, 0.013),
            (0.46, -0.48, -0.44, 0.009),
            (0.66, -0.22, -0.58, 0.004),
        ]),
        make_snapped_coronary("LCx", [
            (0.14, -0.40,  0.42, 0.019),
            (0.54, -0.24,  0.30, 0.015),
            (0.78,  0.04,  0.10, 0.010),
            (0.72,  0.32, -0.14, 0.005),
        ]),
        make_snapped_coronary("RCA", [
            (-0.14, -0.46,  0.36, 0.019),
            (-0.46, -0.46,  0.12, 0.016),
            (-0.66, -0.26, -0.16, 0.012),
            (-0.52, -0.34, -0.46, 0.008),
            (-0.22, -0.44, -0.66, 0.005),
        ]),
    ]
    models["coronaries"] = eval_to_tri_arrays(coronaries, scale=1.0)

    # 1C. Great Vessels: Roots seated deep inside myocardium (zero visible gap!)
    clear_scene()
    vessel_objs = [
        # Ascending Aorta -> Arch -> Descending Aorta
        make_curve_tube("Aorta", [
            (0.06, -0.02, -0.05, 0.27),
            (0.04, -0.06,  0.62, 0.24),
            (0.10,  0.04,  1.22, 0.22),
            (0.32,  0.22,  1.34, 0.21),
            (0.46,  0.38,  1.05, 0.20),
            (0.38,  0.44,  0.35, 0.19),
            (0.32,  0.46, -0.68, 0.18),
        ], bevel_res=5, res_u=12),
        # 3 Aortic Arch Superior Branches
        make_curve_tube("Brachiocephalic", [
            (-0.02, -0.02, 1.12, 0.095),
            (-0.12, -0.04, 1.48, 0.080),
            (-0.20, -0.04, 1.76, 0.068),
        ], bevel_res=4, res_u=6),
        make_curve_tube("LeftCarotid", [
            (0.14, 0.08, 1.26, 0.080),
            (0.16, 0.08, 1.60, 0.068),
            (0.18, 0.08, 1.84, 0.060),
        ], bevel_res=4, res_u=6),
        make_curve_tube("LeftSubclavian", [
            (0.30, 0.20, 1.26, 0.080),
            (0.42, 0.22, 1.56, 0.068),
            (0.52, 0.22, 1.78, 0.058),
        ], bevel_res=4, res_u=6),
        # Pulmonary Trunk -> Left & Right Pulmonary Arteries (seated into RV!)
        make_curve_tube("PulmonaryLeft", [
            (-0.16, -0.22, -0.10, 0.23),
            (-0.04, -0.24,  0.55, 0.21),
            ( 0.18, -0.08,  0.88, 0.18),
            ( 0.58,  0.06,  0.88, 0.15),
            ( 0.92,  0.12,  0.84, 0.13),
        ], bevel_res=5, res_u=10),
        make_curve_tube("PulmonaryRight", [
            ( 0.08, -0.14, 0.80, 0.16),
            (-0.25,  0.10, 0.84, 0.14),
            (-0.74,  0.14, 0.80, 0.13),
        ], bevel_res=4, res_u=8),
        # Superior & Inferior Vena Cava
        make_curve_tube("SVC", [
            (-0.54, 0.06, 0.20, 0.19),
            (-0.56, 0.08, 0.92, 0.18),
            (-0.58, 0.08, 1.50, 0.17),
        ], bevel_res=4, res_u=6),
        make_curve_tube("IVC", [
            (-0.44, 0.20, -0.10, 0.19),
            (-0.46, 0.24, -0.72, 0.18),
            (-0.46, 0.26, -1.14, 0.17),
        ], bevel_res=4, res_u=6),
    ]
    models["vessels"] = eval_to_tri_arrays(vessel_objs, scale=1.0)

    # 1D. Sculpted Translucent Anatomical Human Ribcage + Thoracic Spine + Sternum!
    clear_scene()
    rib_objs: list[bpy.types.Object] = []

    # Sculpted curved thoracic spine column + 10 organically beveled vertebrae discs
    spine_pts = []
    for k in range(10):
        u = k / 9.0
        z = -2.2 + u * 4.6
        y = 1.65 + math.sin(u * math.pi) * 0.42
        spine_pts.append((0.0, y, z, 0.22 - 0.03 * u))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=0.28 - 0.02 * u, location=(0.0, y, z))
        v = bpy.context.active_object
        v.scale = (1.05, 0.92, 0.48)
        rib_objs.append(v)
    rib_objs.append(make_curve_tube("Spine", spine_pts, bevel_res=3, res_u=8))

    # Sculpted Sternum (manubrium + body) centered anteriorly
    sternum_pts = [
        (0.0, -1.62,  1.88, 0.30),
        (0.0, -1.78,  1.20, 0.20),
        (0.0, -1.84,  0.35, 0.19),
        (0.0, -1.74, -0.42, 0.15),
        (0.0, -1.62, -0.78, 0.08),
    ]
    st = make_curve_tube("Sternum", sternum_pts, bevel_res=3, res_u=6)
    st.scale = (1.15, 0.42, 1.0)
    rib_objs.append(st)

    # 8 Anatomical Pairs of Sweeping Curved Ribs wrapping spine -> lateral chest -> sternum!
    for idx in range(8):
        u = idx / 7.0  # 0=top rib 1, 1=bottom rib 8
        z_back = 1.95 - idx * 0.46
        z_front = 1.62 - idx * 0.44
        w_lat = 1.68 + math.sin(u * math.pi * 0.85) * 0.92
        y_back = 1.72 + math.sin((1.0 - u) * math.pi) * 0.28
        y_front = -1.68 - math.sin(u * math.pi * 0.7) * 0.18
        r_thick = 0.072 + 0.014 * math.sin(u * math.pi)

        for side in (-1.0, 1.0):
            pts = [
                (side * 0.20, y_back, z_back, r_thick * 0.9),
                (side * (w_lat * 0.72), y_back * 0.65, z_back - 0.08, r_thick),
                (side * w_lat, 0.05, (z_back + z_front) * 0.5 - 0.14, r_thick * 1.08),
                (side * (w_lat * 0.80), y_front * 0.72, z_front - 0.16, r_thick),
            ]
            if idx < 6:
                pts.append((side * 0.22, y_front, z_front + 0.06, r_thick * 0.85))
            else:
                # False ribs curve upward toward costal arch
                pts.append((side * (0.45 + (idx - 5) * 0.32), y_front * 0.90, z_front + 0.28, r_thick * 0.75))
            rib_objs.append(make_curve_tube(f"Rib_{idx}_{int(side)}", pts, bevel_res=3, res_u=8))

    # Clavicles (collarbones) crowning the top of the X-Ray torso
    for side in (-1.0, 1.0):
        rib_objs.append(make_curve_tube(f"Clavicle_{int(side)}", [
            (side * 0.22, -1.56, 2.02, 0.085),
            (side * 1.05, -1.42, 2.18, 0.082),
            (side * 1.95, -0.75, 2.24, 0.095),
            (side * 2.45, -0.25, 2.16, 0.105),
        ], bevel_res=3, res_u=6))

    models["ribcage"] = eval_to_tri_arrays(rib_objs, scale=1.0)

    out_js = OUT_DIR / "cardiac_cinema_assets.js"
    out_js.write_text(f"window.CARDIAC_ASSETS = {json.dumps(models, separators=(',', ':'))};\n", encoding="utf-8")
    kb = out_js.stat().st_size / 1024
    print(f"[blender-sculpt] Wrote {out_js.name} ({kb:.1f} KB) | " + ", ".join(f"{k}:{v['vCount']}v" for k, v in models.items()))


# ===========================================================================
# BUNDLE 2: GLOBAL WAGE CHRONOGRAPH + GOURMET BURGER + LANDMARKS (ep34)
# ===========================================================================
def create_precision_gear(name: str, teeth: int, pitch_r: float, thickness: float, spokes: int = 5) -> bpy.types.Object:
    """Create a real beveled involute-style skeletonized brass clockwork gear in Blender."""
    bm = bmesh.new()
    addendum = pitch_r * (1.75 / teeth)
    dedendum = pitch_r * (2.10 / teeth)
    r_out = pitch_r + addendum
    r_root = max(0.25, pitch_r - dedendum)
    r_rim_in = max(0.22, r_root * 0.78)
    r_hub = max(0.16, r_root * 0.30)

    # Outer gear ring with trapezoidal involute-style teeth
    pts_per_tooth = 4
    total_pts = teeth * pts_per_tooth
    top_out, bot_out, top_in, bot_in = [], [], [], []
    hz = thickness * 0.5

    for i in range(teeth):
        a0 = (i / teeth) * math.tau
        step = math.tau / teeth
        angs = [
            (a0 + step * 0.00, r_root),
            (a0 + step * 0.16, r_out),
            (a0 + step * 0.44, r_out),
            (a0 + step * 0.60, r_root),
        ]
        for ang, rad in angs:
            cx, cy = math.cos(ang), math.sin(ang)
            top_out.append(bm.verts.new((cx * rad, cy * rad,  hz)))
            bot_out.append(bm.verts.new((cx * rad, cy * rad, -hz)))
            top_in.append(bm.verts.new((cx * r_rim_in, cy * r_rim_in,  hz)))
            bot_in.append(bm.verts.new((cx * r_rim_in, cy * r_rim_in, -hz)))

    for i in range(total_pts):
        j = (i + 1) % total_pts
        bm.faces.new((top_in[i], top_out[i], top_out[j], top_in[j]))
        bm.faces.new((bot_out[i], bot_in[i], bot_in[j], bot_out[j]))
        bm.faces.new((top_out[i], bot_out[i], bot_out[j], top_out[j]))
        bm.faces.new((bot_in[i], top_in[i], top_in[j], bot_in[j]))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)

    # Add central beveled hub + radial spokes and join!
    parts = [obj]
    bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=r_hub, depth=thickness * 1.45, location=(0, 0, 0))
    parts.append(bpy.context.active_object)
    spoke_len = r_rim_in - r_hub * 0.7 + 0.08
    spoke_w = max(0.08, pitch_r * 0.085)
    for s in range(spokes):
        ang = (s / spokes) * math.tau
        mid_r = (r_hub * 0.7 + r_rim_in) * 0.5
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(math.cos(ang) * mid_r, math.sin(ang) * mid_r, 0))
        sp = bpy.context.active_object
        sp.scale = (spoke_len, spoke_w, thickness * 0.78)
        sp.rotation_euler = (0, 0, ang)
        parts.append(sp)

    bpy.ops.object.select_all(action="DESELECT")
    for p in parts:
        p.select_set(True)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.join()
    bev = obj.modifiers.new("Bevel", "BEVEL")
    bev.width = min(0.025, thickness * 0.14)
    bev.segments = 2
    return obj


def build_chronograph_bundle() -> None:
    models: dict[str, dict] = {}

    # 2A. Interlocking Precision Mechanical Clockwork Gears (24T, 16T, 12T)
    for gname, teeth, rad, th, spk in [
        ("gear24", 24, 3.20, 0.24, 6),
        ("gear16", 16, 2.13, 0.22, 5),
        ("gear12", 12, 1.60, 0.20, 4),
    ]:
        clear_scene()
        g = create_precision_gear(gname, teeth, rad, th, spk)
        models[gname] = eval_to_tri_arrays([g], scale=1.0)

    # 2B. Sculpted Gourmet Exploded Big Mac Layers (Organic Subdivision + Wave Ruffle + Melted Droop!)
    # Crown Top Bun (organic domed brioche)
    clear_scene()
    bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=1.0, location=(0, 0, 0))
    bt = bpy.context.active_object
    bm = bmesh.new()
    bm.from_mesh(bt.data)
    for v in bm.verts:
        if v.co.z < -0.05:
            v.co.z = -0.05
        else:
            v.co.z = v.co.z * 0.64
        # Slight organic hand-baked asymmetry
        a = math.atan2(v.co.y, v.co.x)
        r = math.hypot(v.co.x, v.co.y)
        v.co.x *= 1.0 + 0.025 * math.sin(a * 3.0) * r
        v.co.y *= 1.0 + 0.020 * math.cos(a * 2.0) * r
    bm.to_mesh(bt.data)
    bm.free()
    models["bunTop"] = eval_to_tri_arrays([bt], scale=1.0)

    # Organic Seared Beef Patty (beveled lumpy edge)
    clear_scene()
    bpy.ops.mesh.primitive_cylinder_add(vertices=28, radius=1.02, depth=0.22, location=(0, 0, 0))
    pt = bpy.context.active_object
    bev = pt.modifiers.new("Bevel", "BEVEL")
    bev.width = 0.075
    bev.segments = 3
    bpy.context.view_layer.objects.active = pt
    bpy.ops.object.modifier_apply(modifier="Bevel")
    bm = bmesh.new()
    bm.from_mesh(pt.data)
    for v in bm.verts:
        a = math.atan2(v.co.y, v.co.x)
        r = math.hypot(v.co.x, v.co.y)
        bump = 1.0 + 0.045 * math.sin(a * 7.0 + v.co.z * 8.0) + 0.025 * math.cos(a * 11.0)
        v.co.x *= bump
        v.co.y *= bump
        v.co.z += 0.015 * math.sin(a * 5.0) * r
    bm.to_mesh(pt.data)
    bm.free()
    models["patty"] = eval_to_tri_arrays([pt], scale=1.0)

    # Draped Melted Cheddar Cheese Square (subdivided soft drooping corners!)
    clear_scene()
    bpy.ops.mesh.primitive_grid_add(x_subdivisions=10, y_subdivisions=10, size=1.72, location=(0, 0, 0))
    ch = bpy.context.active_object
    bm = bmesh.new()
    bm.from_mesh(ch.data)
    for v in bm.verts:
        d = math.hypot(v.co.x, v.co.y) / 1.15
        droop = max(0.0, d - 0.56)
        v.co.z -= droop * droop * 0.62
    bm.to_mesh(ch.data)
    bm.free()
    sol = ch.modifiers.new("Solidify", "SOLIDIFY")
    sol.thickness = 0.055
    models["cheese"] = eval_to_tri_arrays([ch], scale=1.0)

    # Sculpted Organic Ruffled Lettuce Leaf Ring (high-detail wavy frill!)
    clear_scene()
    bpy.ops.mesh.primitive_torus_add(major_segments=48, minor_segments=12, major_radius=0.86, minor_radius=0.22, location=(0, 0, 0))
    lt = bpy.context.active_object
    bm = bmesh.new()
    bm.from_mesh(lt.data)
    for v in bm.verts:
        v.co.z *= 0.38
        a = math.atan2(v.co.y, v.co.x)
        r = math.hypot(v.co.x, v.co.y)
        outer = max(0.0, (r - 0.65) / 0.45)
        wave = (math.sin(a * 11.0) * 0.085 + math.cos(a * 7.0) * 0.048) * outer
        rad_s = 1.0 + (0.14 * math.sin(a * 9.0) + 0.06 * math.cos(a * 15.0)) * outer
        v.co.x *= rad_s
        v.co.y *= rad_s
        v.co.z += wave
    bm.to_mesh(lt.data)
    bm.free()
    models["lettuce"] = eval_to_tri_arrays([lt], scale=1.0)

    # 2C. Miniature 3D Architectural City Landmarks (Game-of-Thrones Pop-Up on Chronograph!)
    # Tokyo Tower (tapered 4-leg lattice spire + observation decks)
    clear_scene()
    tt_objs = []
    for sx, sy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
        tt_objs.append(make_curve_tube(f"TTLeg_{sx}_{sy}", [
            (sx * 0.55, sy * 0.55, 0.0, 0.075),
            (sx * 0.24, sy * 0.24, 1.0, 0.055),
            (sx * 0.06, sy * 0.06, 2.3, 0.035),
        ], bevel_res=2, res_u=4))
    for z, r, h in [(0.92, 0.34, 0.18), (1.72, 0.20, 0.14)]:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, z))
        o = bpy.context.active_object; o.scale = (r * 2, r * 2, h); tt_objs.append(o)
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.065, radius2=0.01, depth=1.1, location=(0, 0, 2.75))
    tt_objs.append(bpy.context.active_object)
    models["tokyoTower"] = eval_to_tri_arrays(tt_objs, scale=1.0)

    # Empire State Building (stepped Art-Deco skyscraper + antenna spire)
    clear_scene()
    ny_objs = []
    tiers = [
        (0.0, 0.85, 0.55, 0.45),
        (0.45, 0.58, 0.42, 1.55),
        (2.00, 0.40, 0.30, 0.45),
        (2.45, 0.24, 0.20, 0.32),
    ]
    for z0, sx, sy, h in tiers:
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, z0 + h * 0.5))
        o = bpy.context.active_object; o.scale = (sx, sy, h); ny_objs.append(o)
    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.07, radius2=0.01, depth=0.72, location=(0, 0, 3.12))
    ny_objs.append(bpy.context.active_object)
    models["empireState"] = eval_to_tri_arrays(ny_objs, scale=1.0)

    # Shanghai Oriental Pearl Tower (tripod legs + 3 signature glowing spheres + spire)
    clear_scene()
    sh_objs = []
    for k in range(3):
        a = (k / 3.0) * math.tau
        sh_objs.append(make_curve_tube(f"SHLeg_{k}", [
            (math.cos(a) * 0.52, math.sin(a) * 0.52, 0.0, 0.065),
            (math.cos(a) * 0.14, math.sin(a) * 0.14, 1.25, 0.055),
        ], bevel_res=2, res_u=3))
    bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.07, depth=2.95, location=(0, 0, 1.55))
    sh_objs.append(bpy.context.active_object)
    for z, r in [(0.92, 0.36), (2.02, 0.28), (2.68, 0.14)]:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=r, location=(0, 0, z))
        sh_objs.append(bpy.context.active_object)
    bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.045, radius2=0.008, depth=0.65, location=(0, 0, 3.25))
    sh_objs.append(bpy.context.active_object)
    models["orientalPearl"] = eval_to_tri_arrays(sh_objs, scale=1.0)

    # Mumbai Gateway of India (iconic ceremonial arch + 4 corner minarets)
    clear_scene()
    mb_objs = []
    for sx in (-0.48, 0.48):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sx, 0, 0.65))
        o = bpy.context.active_object; o.scale = (0.36, 0.44, 1.30); mb_objs.append(o)
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 1.48))
    o = bpy.context.active_object; o.scale = (1.36, 0.48, 0.44); mb_objs.append(o)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=0.34, location=(0, 0, 1.72))
    mb_objs.append(bpy.context.active_object)
    for sx in (-0.64, -0.26, 0.26, 0.64):
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.08, depth=1.95, location=(sx, 0, 0.98))
        mb_objs.append(bpy.context.active_object)
        bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.11, radius2=0.01, depth=0.28, location=(sx, 0, 2.08))
        mb_objs.append(bpy.context.active_object)
    models["gatewayIndia"] = eval_to_tri_arrays(mb_objs, scale=1.0)

    # Nairobi KICC Tower (iconic fluted cylindrical skyscraper + helipad disc + amphitheater cone)
    clear_scene()
    nb_objs = []
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.34, depth=2.35, location=(0, 0, 1.18))
    nb_objs.append(bpy.context.active_object)
    bpy.ops.mesh.primitive_cylinder_add(vertices=18, radius=0.52, depth=0.12, location=(0, 0, 2.38))
    nb_objs.append(bpy.context.active_object)
    bpy.ops.mesh.primitive_cone_add(vertices=14, radius1=0.56, radius2=0.38, depth=0.52, location=(0.55, 0, 0.26))
    nb_objs.append(bpy.context.active_object)
    models["kiccNairobi"] = eval_to_tri_arrays(nb_objs, scale=1.0)

    out_js = OUT_DIR / "chronograph_cinema_assets.js"
    out_js.write_text(f"window.CHRONO_ASSETS = {json.dumps(models, separators=(',', ':'))};\n", encoding="utf-8")
    kb = out_js.stat().st_size / 1024
    print(f"[blender-sculpt] Wrote {out_js.name} ({kb:.1f} KB) | " + ", ".join(f"{k}:{v['vCount']}v" for k, v in models.items()))


if __name__ == "__main__":
    build_cardiac_bundle()
    build_chronograph_bundle()
