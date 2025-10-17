import bpy
import logging
from mathutils import Vector, Matrix, Quaternion
from .utils import axis_pos, axis_quat, safe_name, _m_from_list_rowmajor, convert_m4_sc_to_blender

logger = logging.getLogger("io_brawlstars.sc3d")

def _head_tail_from_matrix(M: Matrix, length: float = 0.05):
    head = Vector((M[0][3], M[1][3], M[2][3]))
    y_dir = (M.to_3x3() @ Vector((0.0, 1.0, 0.0))).normalized()
    if y_dir.length_squared == 0.0:
        y_dir = Vector((0.0, 1.0, 0.0))
    tail = head + y_dir * length
    return head, tail

def build_armature(sc, context: bpy.types.Context, col: bpy.types.Collection):
    bind_map = {}
    for g in sc.geoms:
        if not g.joints or not g.joint_matrices or len(g.joint_matrices) < 16 * len(g.joints):
            continue
        for i, jn in enumerate(g.joints):
            name = safe_name(jn)
            if name in bind_map:
                continue
            jm = g.joint_matrices[i * 16:(i + 1) * 16]
            bind_map[name] = jm
    if not bind_map:
        bones_src = [n for n in sc.nodes if not n.has_target]
        if not bones_src:
            return None, {}
        arm = bpy.data.armatures.new("SC3D_Armature")
        obj = bpy.data.objects.new("SC3D_Armature", arm)
        col.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode='EDIT')
        ebones = {}
        for n in bones_src:
            nname = safe_name(n.name)
            f0 = n.frames[0] if n.frames else None
            pos = axis_pos(f0.pos if f0 else (0.0, 0.0, 0.0))
            rot = axis_quat(f0.rot if f0 else (0.0, 0.0, 0.0, 1.0))
            q = Quaternion((rot[3], rot[0], rot[1], rot[2]))
            M = Matrix.Translation(Vector(pos)) @ q.to_matrix().to_4x4()
            head, tail = _head_tail_from_matrix(M)
            b = arm.edit_bones.new(nname)
            b.head = head
            b.tail = tail
            z_dir = (M.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
            if z_dir.length_squared == 0.0:
                z_dir = Vector((0.0, 0.0, 1.0))
            b.align_roll(z_dir)
            ebones[nname] = b
        for n in bones_src:
            nname = safe_name(n.name)
            pname = safe_name(n.parent) if n.parent else ""
            if pname in ebones and nname in ebones:
                ebones[nname].parent = ebones[pname]
                ebones[nname].use_connect = False
        bpy.ops.object.mode_set(mode='OBJECT')
        return obj, {}
    arm = bpy.data.armatures.new("SC3D_Armature")
    obj = bpy.data.objects.new("SC3D_Armature", arm)
    col.objects.link(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.mode_set(mode='EDIT')
    parent_map = {}
    if sc.nodes:
        for n in sc.nodes:
            jn = safe_name(n.name)
            parent_map[jn] = safe_name(n.parent) if n.parent else None
    ebones = {}
    for name, jm in bind_map.items():
        M_inv = _m_from_list_rowmajor(jm)
        try:
            M = M_inv.inverted()
        except:
            M = Matrix.Identity(4)
        M = convert_m4_sc_to_blender(M)
        head, tail = _head_tail_from_matrix(M)
        b = arm.edit_bones.new(name)
        b.head = head
        b.tail = tail
        z_dir = (M.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
        if z_dir.length_squared == 0.0:
            z_dir = Vector((0.0, 0.0, 1.0))
        b.align_roll(z_dir)
        ebones[name] = b
    for name, b in ebones.items():
        pname = parent_map.get(name)
        if pname and pname in ebones:
            b.parent = ebones[pname]
            b.use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    try:
        logger.info(f"ARM joints={len(ebones)} nodes={len(sc.nodes)}")
    except Exception:
        pass
    return obj, {}
