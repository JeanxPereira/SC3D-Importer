import bpy
from mathutils import Vector
from .sc3d_core import decode_positions, decode_texcoords, decode_normals, SCFile
from .utils import axis_pos, axis_normal, uv_adjust, m4_mul_v3, safe_name

def build_meshes(sc: SCFile, context: bpy.types.Context, col: bpy.types.Collection, mat_map: dict | None = None, arm_obj: bpy.types.Object | None = None):
    for g in sc.geoms:
        pos = decode_positions(g)
        if not pos:
            continue
        if g.has_shape_matrix and g.shape_matrix:
            pos = [m4_mul_v3(g.shape_matrix, v) for v in pos]
        verts = [axis_pos(v) for v in pos]
        faces = []
        poly_mats = []
        all_uv_buffers = {}
        loop_count = 0
        nrm_prop_list = g.props.get("NORMAL", []) or []
        pos_prop_list = g.props.get("POSITION", []) or g.props.get("VERTEX", []) or []
        uv_prop_list = g.props.get("TEXCOORD", []) or []
        pos_off = pos_prop_list[0].offset if pos_prop_list and pos_prop_list[0] else 0
        nrm_off = None
        nrm_set_idx = None
        for i, p in enumerate(nrm_prop_list):
            if p:
                nrm_off = p.offset
                nrm_set_idx = i
                break
        nrm_data = decode_normals(g, nrm_set_idx) if nrm_set_idx is not None else []
        uv_sets = []
        for i, p in enumerate(uv_prop_list):
            if p:
                uv_sets.append((i, p.offset))
                all_uv_buffers[i] = []
        for m in g.meshes:
            tri_cols = m.tri_mode
            if tri_cols <= 0:
                continue
            if pos_off >= tri_cols:
                continue
            for tri in m.triangles:
                ai = tri.ai[pos_off] if pos_off < len(tri.ai) else 0
                bi = tri.bi[pos_off] if pos_off < len(tri.bi) else 0
                ci = tri.ci[pos_off] if pos_off < len(tri.ci) else 0
                if ai >= len(verts) or bi >= len(verts) or ci >= len(verts):
                    continue
                faces.append((ai, bi, ci))
                for set_idx, uv_off in uv_sets:
                    if uv_off >= tri_cols:
                        all_uv_buffers[set_idx].extend([(0.0, 0.0), (0.0, 0.0), (0.0, 0.0)])
                    else:
                        uvs = decode_texcoords(g, set_idx)
                        ua = tri.ai[uv_off] if uv_off < len(tri.ai) else 0
                        ub = tri.bi[uv_off] if uv_off < len(tri.bi) else 0
                        uc = tri.ci[uv_off] if uv_off < len(tri.ci) else 0
                        ta = uv_adjust(uvs[ua]) if ua < len(uvs) else (0.0, 0.0)
                        tb = uv_adjust(uvs[ub]) if ub < len(uvs) else (0.0, 0.0)
                        tc = uv_adjust(uvs[uc]) if uc < len(uvs) else (0.0, 0.0)
                        all_uv_buffers[set_idx].extend([ta, tb, tc])
                if nrm_off is not None and nrm_off < tri_cols and nrm_data:
                    na = tri.ai[nrm_off] if nrm_off < len(tri.ai) else 0
                    nb = tri.bi[nrm_off] if nrm_off < len(tri.bi) else 0
                    nc = tri.ci[nrm_off] if nrm_off < len(tri.ci) else 0
                else:
                    na = nb = nc = None
                loop_count += 3
                poly_mats.append(m.material or "")
        if not faces:
            continue
        mesh = bpy.data.meshes.new(g.name or "SC3D_GEO")
        mesh.from_pydata(verts, [], faces)
        mesh.validate(clean_customdata=False)
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
        obj = bpy.data.objects.new(g.name or "SC3D_OBJ", mesh)
        col.objects.link(obj)
        if all_uv_buffers:
            for idx, buf in sorted(all_uv_buffers.items(), key=lambda x: x[0]):
                uv_layer = mesh.uv_layers.new(name=("UVMap" if idx == 0 else f"UVMap.{idx:02d}"))
                flat = []
                for uv in buf[: len(mesh.loops)]:
                    flat.extend([uv[0], uv[1]])
                try:
                    uv_layer.data.foreach_set("uv", flat[: len(mesh.loops) * 2])
                except:
                    pass
        nrm_loops = []
        if nrm_data and nrm_off is not None:
            for m in g.meshes:
                tri_cols = m.tri_mode
                if tri_cols <= 0:
                    continue
                if nrm_off >= tri_cols:
                    for _ in m.triangles:
                        nrm_loops.extend([(0.0, 0.0, 1.0), (0.0, 0.0, 1.0), (0.0, 0.0, 1.0)])
                    continue
                for tri in m.triangles:
                    na = tri.ai[nrm_off] if nrm_off < len(tri.ai) else 0
                    nb = tri.bi[nrm_off] if nrm_off < len(tri.bi) else 0
                    nc = tri.ci[nrm_off] if nrm_off < len(tri.ci) else 0
                    ra = axis_normal(nrm_data[na]) if na < len(nrm_data) else (0.0, 0.0, 1.0)
                    rb = axis_normal(nrm_data[nb]) if nb < len(nrm_data) else (0.0, 0.0, 1.0)
                    rc = axis_normal(nrm_data[nc]) if nc < len(nrm_data) else (0.0, 0.0, 1.0)
                    nrm_loops.extend([ra, rb, rc])
        if nrm_loops and len(nrm_loops) >= len(mesh.loops):
            try:
                mesh.use_auto_smooth = True
                mesh.normals_split_custom_set([Vector(x) for x in nrm_loops[:len(mesh.loops)]])
            except:
                try:
                    mesh.use_auto_smooth = True
                    mesh.calc_normals_split()
                except:
                    pass
        else:
            try:
                mesh.use_auto_smooth = True
                mesh.calc_normals_split()
            except:
                pass
        if mat_map:
            names = []
            for n in poly_mats:
                if n not in names:
                    names.append(n)
            for n in names:
                if n in mat_map:
                    obj.data.materials.append(mat_map[n])
                else:
                    mat = bpy.data.materials.get(n) or bpy.data.materials.new(n or "Material")
                    obj.data.materials.append(mat)
            idx_map = {n: i for i, n in enumerate(names)}
            for i, p in enumerate(mesh.polygons):
                n = poly_mats[i] if i < len(poly_mats) else ""
                p.material_index = idx_map.get(n, 0)
        if arm_obj and g.joints and g.weights:
            obj.parent = arm_obj
            mod = obj.modifiers.new(name="Armature", type='ARMATURE')
            mod.object = arm_obj
            vgmap = {}
            for jname in g.joints:
                s = safe_name(jname)
                if s not in vgmap:
                    vgmap[s] = obj.vertex_groups.new(name=s)
            for vidx, wset in enumerate(g.weights):
                total = sum(w for _, w in wset)
                total = total if total > 1e-8 else 1.0
                for jid, w in wset:
                    w = w / total
                    if w <= 0.0:
                        continue
                    jname = safe_name(g.joints[jid]) if jid < len(g.joints) else None
                    if not jname or jname not in vgmap:
                        continue
                    vgmap[jname].add([vidx], w, 'ADD')
