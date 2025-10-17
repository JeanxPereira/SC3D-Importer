import os
import bpy
from .sc3d_core import parse_sc3d
from .io_geom import build_meshes
from .io_mate import create_materials
from .io_node import build_armature
from .io_came import build_cameras, apply_base_cams
from .io_anim import apply_animations

def resolve_lib(base_path: str, lib_name: str, extra_dirs: list[str]) -> str | None:
    if not lib_name:
        return None
    candidates = []
    d = os.path.dirname(base_path)
    candidates.append(os.path.join(d, lib_name))
    candidates.append(os.path.join(d, "sc3d", os.path.basename(lib_name)))
    candidates.append(os.path.basename(lib_name))
    for ed in extra_dirs:
        candidates.append(os.path.join(ed, lib_name))
        candidates.append(os.path.join(ed, "sc3d", os.path.basename(lib_name)))
        candidates.append(os.path.join(ed, os.path.basename(lib_name)))
    for c in candidates:
        if os.path.isfile(c):
            return c
    return None

def import_files(paths, context: bpy.types.Context, anim_paths=None):
    anim_paths = anim_paths or []
    col = bpy.data.collections.new("SC3D_Import")
    context.scene.collection.children.link(col)
    parsed = {}
    for p in paths:
        with open(p, "rb") as f:
            parsed[p] = parse_sc3d(f.read())
    mat_map = {}
    for p, sc in parsed.items():
        if getattr(sc, "mates", None) and sc.mates:
            mm = create_materials(sc, os.path.dirname(p))
            mat_map.update(mm)
    extra_dirs = [os.path.dirname(p) for p in paths]
    for p, sc in parsed.items():
        libp = resolve_lib(p, sc.head.lib_name if sc.head else "", extra_dirs)
        if libp and libp not in parsed:
            try:
                with open(libp, "rb") as lf:
                    lib = parse_sc3d(lf.read())
                if getattr(lib, "mates", None) and lib.mates:
                    mm = create_materials(lib, os.path.dirname(libp))
                    mat_map.update(mm)
            except:
                pass
    created_objects = []
    for p, sc in parsed.items():
        arm, bone_map = build_armature(sc, context, col)
        build_meshes(sc, context, col, mat_map, arm)
        build_cameras(sc, context, col)
        for o in col.objects:
            created_objects.append(o)

    base_cam_paths = []
    other_anim_paths = []
    for ap in anim_paths:
        name = os.path.splitext(os.path.basename(ap))[0].lower()
        if name.endswith("_base_cam"):
            base_cam_paths.append(ap)
        else:
            other_anim_paths.append(ap)

    if base_cam_paths:
        new_objs = apply_base_cams(context, col, created_objects, base_cam_paths)
        created_objects.extend(new_objs)

    if other_anim_paths:
        apply_animations(created_objects, other_anim_paths)
