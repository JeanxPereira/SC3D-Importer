import os
import logging
import bpy
from mathutils import Matrix, Quaternion, Vector
from .sc3d_core import parse_sc3d
from .utils import safe_name, convert_m4_sc_to_blender

logger = logging.getLogger("io_brawlstars.sc3d")

def _mat_local_sc(fr):
    q = Quaternion((fr.rot[3], fr.rot[0], fr.rot[1], fr.rot[2]))
    T = Matrix.Translation(Vector(fr.pos))
    R = q.to_matrix().to_4x4()
    S = Matrix.Diagonal((fr.scale[0], fr.scale[1], fr.scale[2], 1.0))
    return T @ R @ S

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

def apply_animations(scene_objects, anim_files):
    if not anim_files:
        return
    arm = None
    for o in scene_objects:
        if o.type == 'ARMATURE':
            arm = o
            break
    cam_map = {o.name: o for o in scene_objects if o.type in {'CAMERA', 'EMPTY'}}
    if not arm and not cam_map:
        return
    if arm and not arm.animation_data:
        arm.animation_data_create()
    scene_fps = bpy.context.scene.render.fps or 30
    rest_locals = _rest_local_map(arm) if arm else {}
    for path in anim_files:
        try:
            with open(path, "rb") as f:
                sc = parse_sc3d(f.read())
        except Exception:
            continue
        fps_src = 30
        if sc.head and getattr(sc.head, "frame_rate", None):
            fps_src = sc.head.frame_rate
        act_name = os.path.splitext(os.path.basename(path))[0]
        action = bpy.data.actions.new(act_name)
        if arm:
            arm.animation_data.action = action
            arm.rotation_mode = 'QUATERNION'
        bone_map = {pb.name: pb for pb in arm.pose.bones} if arm else {}
        for n in sc.nodes:
            bname = safe_name(n.name)
            if bname in cam_map:
                obj = cam_map[bname]
                obj.rotation_mode = 'QUATERNION'
                for fr in n.frames:
                    t = int(round(fr.index * scene_fps / fps_src))
                    M_sc = _mat_local_sc(fr)
                    M_bl = convert_m4_sc_to_blender(M_sc)
                    loc, rot, scl = M_bl.decompose()
                    obj.location = loc
                    obj.keyframe_insert(data_path="location", frame=t)
                    obj.rotation_quaternion = rot
                    obj.keyframe_insert(data_path="rotation_quaternion", frame=t)
                    obj.scale = scl
                    obj.keyframe_insert(data_path="scale", frame=t)
                continue
            if arm and bname == "CHARACTER":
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
            if arm and bname in bone_map and bname in rest_locals:
                pb = bone_map[bname]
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
        for fc in action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = 'LINEAR'
        try:
            logger.info(f"ANIM action={act_name} fps_src={fps_src} nodes={len(sc.nodes)}")
        except Exception:
            pass
