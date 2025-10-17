import math
import bpy
from mathutils import Matrix, Quaternion, Vector
from .utils import convert_m4_sc_to_blender, safe_name
from .sc3d_core import parse_sc3d

def _mat_local_sc(fr):
    q = Quaternion((fr.rot[3], fr.rot[0], fr.rot[1], fr.rot[2]))
    T = Matrix.Translation(Vector(fr.pos))
    R = q.to_matrix().to_4x4()
    S = Matrix.Diagonal((fr.scale[0], fr.scale[1], fr.scale[2], 1.0))
    return T @ R @ S

def _vfov_from_xfov_and_aspect(xfov_deg: float, aspect: float) -> float:
    if not aspect or aspect <= 0.0:
        return math.radians(xfov_deg)
    x = math.radians(xfov_deg)
    return 2.0 * math.atan(math.tan(x * 0.5) / aspect)

def build_cameras(sc, context: bpy.types.Context, col: bpy.types.Collection):
    cam_by_name = {c.name: c for c in sc.cams}
    created = []
    CAM_FIX = Matrix.Rotation(math.radians(90.0), 4, 'X')
    for n in sc.nodes:
        if not n.has_target or n.target_type != "CAME":
            continue
        camdef = cam_by_name.get(n.target_name)
        if not camdef:
            continue
        camd = bpy.data.cameras.new(safe_name(camdef.name))
        camd.type = 'PERSP'
        camd.clip_start = max(0.001, camdef.znear if camdef.znear else 0.1)
        camd.clip_end = max(camd.clip_start + 0.1, camdef.zfar if camdef.zfar else 1000.0)
        camd.lens_unit = 'FOV'
        camd.angle = _vfov_from_xfov_and_aspect(getattr(camdef, "xfov_deg", 0.0) or 0.0,
                                                 getattr(camdef, "aspect", 0.0) or 0.0)
        try:
            camd["scw_aspect"] = float(camdef.aspect)
        except Exception:
            pass
        obj = bpy.data.objects.new(safe_name(camdef.name), camd)
        col.objects.link(obj)
        if n.frames:
            fr = n.frames[0]
            M_sc = _mat_local_sc(fr)
            M_bl = convert_m4_sc_to_blender(M_sc) @ CAM_FIX
            obj.matrix_world = M_bl
        created.append(obj)
    return created

def _rest_local_map(arm_obj):
    m = {}
    for pb in arm_obj.pose.bones:
        b = pb.bone
        if b.parent:
            R = b.parent.matrix_local.inverted() @ b.matrix_local
        else:
            R = b.matrix_local
        m[pb.name] = R
    return m

def apply_base_cams(context: bpy.types.Context,
                    col: bpy.types.Collection,
                    scene_objects: list[bpy.types.Object],
                    cam_paths: list[str]) -> list[bpy.types.Object]:
    created = []
    arm = None
    for o in scene_objects:
        if o.type == 'ARMATURE':
            arm = o
            break
    if arm and not arm.animation_data:
        arm.animation_data_create()
    rest_locals = _rest_local_map(arm) if arm else {}
    cam_map = {o.name: o for o in scene_objects if o.type in {'CAMERA', 'EMPTY'}}
    CAM_FIX = Matrix.Rotation(math.radians(90.0), 4, 'X')
    scene_fps = context.scene.render.fps or 30

    for path in cam_paths:
        try:
            with open(path, "rb") as f:
                sc = parse_sc3d(f.read())
        except Exception:
            continue

        fps_src = sc.head.frame_rate if sc.head and getattr(sc.head, "frame_rate", None) else 30
        camdefs = {c.name: c for c in sc.cams}

        for n in sc.nodes:
            bname = safe_name(n.name)

            if n.has_target and n.target_type == "CAME":
                cdef = camdefs.get(n.target_name)
                if not cdef:
                    continue
                cname = safe_name(cdef.name)
                obj = cam_map.get(cname)
                if obj is None:
                    camd = bpy.data.cameras.new(cname)
                    camd.type = 'PERSP'
                    camd.clip_start = max(0.001, cdef.znear if cdef.znear else 0.1)
                    camd.clip_end = max(camd.clip_start + 0.1, cdef.zfar if cdef.zfar else 1000.0)
                    camd.lens_unit = 'FOV'
                    camd.angle = _vfov_from_xfov_and_aspect(getattr(cdef, "xfov_deg", 0.0) or 0.0,
                                                             getattr(cdef, "aspect", 0.0) or 0.0)
                    try:
                        camd["scw_aspect"] = float(cdef.aspect)
                    except Exception:
                        pass
                    obj = bpy.data.objects.new(cname, camd)
                    obj.rotation_mode = 'QUATERNION'
                    col.objects.link(obj)
                    created.append(obj)
                    cam_map[cname] = obj
                obj.rotation_mode = 'QUATERNION'
                for fr in n.frames:
                    t = int(round(fr.index * scene_fps / fps_src))
                    M_sc = _mat_local_sc(fr)
                    M_bl = convert_m4_sc_to_blender(M_sc) @ CAM_FIX
                    loc, rot, scl = M_bl.decompose()
                    obj.location = loc
                    obj.keyframe_insert(data_path="location", frame=t)
                    obj.rotation_quaternion = rot
                    obj.keyframe_insert(data_path="rotation_quaternion", frame=t)
                    obj.scale = scl
                    obj.keyframe_insert(data_path="scale", frame=t)
                continue

            if arm and bname == "CHARACTER":
                arm.rotation_mode = 'QUATERNION'
                if arm.animation_data and arm.animation_data.action is None:
                    arm.animation_data.action = bpy.data.actions.new("base_cam_pose")
                for fr in n.frames:
                    t = int(round(fr.index * scene_fps / fps_src))
                    M_sc = _mat_local_sc(fr)
                    M_bl = convert_m4_sc_to_blender(M_sc)
                    loc, rot, scl = M_bl.decompose()
                    arm.location = loc
                    arm.keyframe_insert(data_path="location", frame=t)
                    arm.rotation_quaternion = rot
                    arm.keyframe_insert(data_path="rotation_quaternion", frame=t)
                    arm.scale = scl
                    arm.keyframe_insert(data_path="scale", frame=t)
                continue

            if arm and bname in arm.pose.bones and bname in rest_locals:
                pb = arm.pose.bones[bname]
                R_rest = rest_locals[bname]
                pb.rotation_mode = 'QUATERNION'
                for fr in n.frames:
                    t = int(round(fr.index * scene_fps / fps_src))
                    M_sc = _mat_local_sc(fr)
                    M_bl = convert_m4_sc_to_blender(M_sc)
                    Delta = R_rest.inverted() @ M_bl
                    loc, rot, scl = Delta.decompose()
                    pb.location = loc
                    pb.keyframe_insert(data_path="location", frame=t)
                    pb.rotation_quaternion = rot
                    pb.keyframe_insert(data_path="rotation_quaternion", frame=t)
                    pb.scale = scl
                    pb.keyframe_insert(data_path="scale", frame=t)

    return created
