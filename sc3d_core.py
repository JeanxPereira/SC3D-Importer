from dataclasses import dataclass
import struct
import binascii
from typing import List, Dict, Optional

MAGIC = b"SC3D"

def be_u8(b, o): return b[o]
def be_i16(b, o): return struct.unpack_from(">h", b, o)[0]
def be_u16(b, o): return struct.unpack_from(">H", b, o)[0]
def be_u32(b, o): return struct.unpack_from(">I", b, o)[0]
def be_i32(b, o): return struct.unpack_from(">i", b, o)[0]
def be_f32(b, o): return struct.unpack_from(">f", b, o)[0]

def crc32_name_data(name: bytes, data: bytes) -> int:
    c = binascii.crc32(name) & 0xFFFFFFFF
    c = binascii.crc32(data, c) & 0xFFFFFFFF
    return c

@dataclass
class SCHead:
    version: int
    frame_rate: int
    unknown2: int
    anim_end: int
    lib_name: str
    unknownB: Optional[int]

@dataclass
class SCCamera:
    name: str
    v1: float
    xfov_deg: float
    aspect: float
    znear: float
    zfar: float

@dataclass
class SCProp:
    name: str
    idx: int
    elem_count: int
    scale: float
    count: int
    data: bytes
    offset: int

@dataclass
class SCTriIdx:
    ai: List[int]
    bi: List[int]
    ci: List[int]

@dataclass
class SCMesh:
    material: str
    tag: str
    tri_mode: int
    tri_size: int
    triangles: List[SCTriIdx]

@dataclass
class SCGeom:
    name: str
    group: str
    props: Dict[str, List[Optional[SCProp]]]
    has_shape_matrix: bool
    shape_matrix: List[float]
    joints: List[str]
    joint_matrices: List[float]
    weights: List[tuple]
    meshes: List[SCMesh]

@dataclass
class SCMate:
    name: str
    shader: str
    amb_tex: Optional[str]
    amb_col: Optional[int]
    dif_tex: Optional[str]
    dif_col: Optional[int]
    sten_tex: Optional[str]
    sten_col: Optional[int]
    str1: str
    str2: str
    col_tex: Optional[str]
    col_col: Optional[int]
    emi_tex: Optional[str]
    emi_col: Optional[int]
    alpha_tex: str
    v2: float
    v3: float
    lm_diff: str
    lm_spec: str
    v4: float
    v5: int

@dataclass
class SCFrame:
    index: int
    pos: tuple
    rot: tuple
    scale: tuple

@dataclass
class SCNode:
    name: str
    parent: str
    has_target: bool
    target_type: str
    target_name: str
    bindings: List[tuple]
    frames: List[SCFrame]

@dataclass
class SCFile:
    head: Optional[SCHead]
    geoms: List[SCGeom]
    mates: List[SCMate]
    nodes: List[SCNode]
    cams: List[SCCamera]

def parse_string(b: bytes, o: int):
    n = be_u16(b, o); o += 2
    s = b[o:o+n].decode("utf-8") if n else ""
    o += n
    return s, o

def parse_head(data: bytes) -> SCHead:
    o = 0
    v = be_i16(data, o); o += 2
    fr = be_i16(data, o); o += 2
    u2 = be_i16(data, o); o += 2
    aend = be_i16(data, o); o += 2
    n = be_u16(data, o); o += 2
    lib = data[o:o+n].decode("utf-8") if n else ""
    o += n
    unknownB = None
    if o < len(data):
        unknownB = be_u8(data, o); o += 1
    return SCHead(v, fr, u2, aend, lib, unknownB)

def parse_came(data: bytes) -> SCCamera:
    o = 0
    name, o = parse_string(data, o)
    v1 = be_f32(data, o); o += 4
    v2 = be_f32(data, o); o += 4
    v3 = be_f32(data, o); o += 4
    zn = be_f32(data, o); o += 4
    zf = be_f32(data, o); o += 4
    return SCCamera(name, v1, v2, v3, zn, zf)

def parse_prop(blob: bytes, o: int):
    n = be_u16(blob, o); o += 2
    name = blob[o:o+n].decode("utf-8"); o += n
    t = be_u8(blob, o); o += 1
    idx = be_u8(blob, o); o += 1
    elem = be_u8(blob, o); o += 1
    scale = be_f32(blob, o); o += 4
    cnt = be_u32(blob, o); o += 4
    size = cnt * (elem * 2)
    data = blob[o:o+size]; o += size
    return SCProp(name, idx, elem, scale, cnt, data, t), o

def parse_triangles(data: bytes, tri_count: int, mode: int) -> List[SCTriIdx]:
    tri_size = mode & 0xFF
    tri_mode = mode >> 8
    rd = {1: lambda b, o: b[o], 2: lambda b, o: be_u16(b, o), 4: lambda b, o: be_u32(b, o)}[tri_size]
    step = tri_mode * tri_size
    out = []
    o = 0
    for _ in range(tri_count):
        ai = [rd(data, o + k * tri_size) for k in range(tri_mode)]
        bi = [rd(data, o + step + k * tri_size) for k in range(tri_mode)]
        ci = [rd(data, o + 2 * step + k * tri_size) for k in range(tri_mode)]
        out.append(SCTriIdx(ai, bi, ci))
        o += 3 * step
    return out

def parse_geom(data: bytes) -> SCGeom:
    o = 0
    name, o = parse_string(data, o)
    group, o = parse_string(data, o)
    propc = be_u8(data, o); o += 1
    props: Dict[str, List[Optional[SCProp]]] = {}
    for _ in range(propc):
        p, o = parse_prop(data, o)
        if p.name not in props: props[p.name] = []
        if len(props[p.name]) <= p.idx:
            props[p.name] += [None] * (p.idx - len(props[p.name]) + 1)
        props[p.name][p.idx] = p
    has_mat = bool(be_u8(data, o)); o += 1
    shape = []
    if has_mat:
        shape = [be_f32(data, o + i * 4) for i in range(16)]
    o += 64 if has_mat else 0
    jc = be_u8(data, o); o += 1
    joints = []
    j_mats = []
    for _ in range(jc):
        jn, o = parse_string(data, o)
        joints.append(jn)
        j_mats.extend([be_f32(data, o + i * 4) for i in range(16)])
        o += 64
    vwc = be_u32(data, o); o += 4
    weights = []
    for _ in range(vwc):
        ja = be_u8(data, o); jb = be_u8(data, o+1); jc2 = be_u8(data, o+2); jd = be_u8(data, o+3); o += 4
        wa = be_u16(data, o) / 65535.0; wb = be_u16(data, o+2) / 65535.0; wc = be_u16(data, o+4) / 65535.0; wd = be_u16(data, o+6) / 65535.0; o += 8
        weights.append(((ja, wa), (jb, wb), (jc2, wc), (jd, wd)))
    mc = be_u8(data, o); o += 1
    meshes = []
    for _ in range(mc):
        mat, o = parse_string(data, o)
        tag, o = parse_string(data, o)
        tc = be_u16(data, o); o += 2
        mode = be_u16(data, o); o += 2
        tris_blob = data[o:o + 3 * (mode >> 8) * (mode & 0xFF) * tc]
        tris = parse_triangles(tris_blob, tc, mode)
        o += len(tris_blob)
        meshes.append(SCMesh(mat, tag, mode >> 8, mode & 0xFF, tris))
    return SCGeom(name, group, props, has_shape_matrix=has_mat, shape_matrix=shape, joints=joints, joint_matrices=j_mats, weights=weights, meshes=meshes)

def parse_mate(data: bytes) -> SCMate:
    o = 0
    n, o = parse_string(data, o)
    sh, o = parse_string(data, o)
    v1 = be_u8(data, o); o += 1
    ud = bool(be_u8(data, o)); o += 1
    dif_tex = dif_col = None
    if ud:
        dif_tex, o = parse_string(data, o)
    else:
        dif_col = be_u32(data, o); o += 4
    ua = bool(be_u8(data, o)); o += 1
    amb_tex = amb_col = None
    if ua:
        amb_tex, o = parse_string(data, o)
    else:
        amb_col = be_u32(data, o); o += 4
    us = bool(be_u8(data, o)); o += 1
    sten_tex = sten_col = None
    if us:
        sten_tex, o = parse_string(data, o)
    else:
        sten_col = be_u32(data, o); o += 4
    s1, o = parse_string(data, o)
    s2, o = parse_string(data, o)
    uc = bool(be_u8(data, o)); o += 1
    col_tex = col_col = None
    if uc:
        col_tex, o = parse_string(data, o)
    else:
        col_col = be_u32(data, o); o += 4
    ue = bool(be_u8(data, o)); o += 1
    emi_tex = emi_col = None
    if ue:
        emi_tex, o = parse_string(data, o)
    else:
        emi_col = be_u32(data, o); o += 4
    alpha, o = parse_string(data, o)
    v2 = be_f32(data, o); o += 4
    v3 = be_f32(data, o); o += 4
    lm_diff, o = parse_string(data, o)
    lm_spec, o = parse_string(data, o)
    v4 = be_f32(data, o); o += 4
    v5 = be_u16(data, o); o += 2
    return SCMate(n, sh, amb_tex, amb_col, dif_tex, dif_col, sten_tex, sten_col, s1, s2, col_tex, col_col, emi_tex, emi_col, alpha, v2, v3, lm_diff, lm_spec, v4, v5)

def parse_node(data: bytes) -> List[SCNode]:
    out = []
    o = 0
    ncount = be_u16(data, o); o += 2
    for _ in range(ncount):
        name, o = parse_string(data, o)
        parent, o = parse_string(data, o)
        has_t = bool(be_u16(data, o)); o += 2
        ttype = ""
        tname = ""
        binds = []
        if has_t:
            ttype = data[o:o+4].decode("utf-8"); o += 4
            tname, o = parse_string(data, o)
            bc = be_u16(data, o); o += 2
            for _ in range(bc):
                sym, o = parse_string(data, o)
                tgt, o = parse_string(data, o)
                binds.append((sym, tgt))
        fcount = be_u16(data, o); o += 2
        frames = []
        if fcount:
            flags = be_u8(data, o); o += 1
            has_sx = bool(flags & (1 << 6))
            has_sy = bool(flags & (1 << 5))
            has_sz = bool(flags & (1 << 4))
            has_px = bool(flags & (1 << 3))
            has_py = bool(flags & (1 << 2))
            has_pz = bool(flags & (1 << 1))
            has_r = bool(flags & (1 << 0))
            last_pos = (0.0, 0.0, 0.0)
            last_rot = (0.0, 0.0, 0.0, 1.0)
            last_scl = (1.0, 1.0, 1.0)
            for i in range(fcount):
                fid = be_u16(data, o); o += 2
                rot = last_rot
                pos = last_pos
                scl = last_scl
                if has_r or i == 0:
                    rx = be_i16(data, o); ry = be_i16(data, o+2); rz = be_i16(data, o+4); rw = be_i16(data, o+6); o += 8
                    rot = (rx/32512.0, ry/32512.0, rz/32512.0, rw/32512.0)
                ps = []
                sc = []
                pc = (1 if has_px else 0) + (1 if has_py else 0) + (1 if has_pz else 0)
                scn = (1 if has_sx else 0) + (1 if has_sy else 0) + (1 if has_sz else 0)
                for _ in range(3 if i == 0 else pc):
                    ps.append(be_f32(data, o)); o += 4
                for _ in range(3 if i == 0 else scn):
                    sc.append(be_f32(data, o)); o += 4
                if i == 0:
                    pos = (ps[0], ps[1], ps[2]) if len(ps) >= 3 else (0.0, 0.0, 0.0)
                    scl = (sc[0], sc[1], sc[2]) if len(sc) >= 3 else (1.0, 1.0, 1.0)
                else:
                    px = ps.pop(0) if has_px else last_pos[0]
                    py = ps.pop(0) if has_py else last_pos[1]
                    pz = ps.pop(0) if has_pz else last_pos[2]
                    pos = (px, py, pz)
                    sx = sc.pop(0) if has_sx else last_scl[0]
                    sy = sc.pop(0) if has_sy else last_scl[1]
                    sz = sc.pop(0) if has_sz else last_scl[2]
                    scl = (sx, sy, sz)
                frames.append(SCFrame(fid, pos, rot, scl))
                last_pos, last_rot, last_scl = pos, rot, scl
        out.append(SCNode(name, parent, has_t, ttype, tname, binds, frames))
    return out

def parse_sc3d(raw: bytes) -> SCFile:
    if not raw.startswith(MAGIC): raise ValueError("Invalid magic")
    o = len(MAGIC)
    head = None
    geoms: List[SCGeom] = []
    mates: List[SCMate] = []
    nodes: List[SCNode] = []
    cams: List[SCCamera] = []
    while o < len(raw):
        if o + 12 > len(raw): break
        length = be_u32(raw, o); o += 4
        name = raw[o:o+4]; o += 4
        data = raw[o:o+length]; o += length
        crc = be_u32(raw, o); o += 4
        tag = name.decode("ascii")
        if tag == "HEAD":
            head = parse_head(data)
        elif tag == "GEOM":
            geoms.append(parse_geom(data))
        elif tag == "MATE":
            mates.append(parse_mate(data))
        elif tag == "CAME":
            cams.append(parse_came(data))
        elif tag == "NODE":
            nodes.extend(parse_node(data))
        elif tag == "WEND":
            break
    return SCFile(head, geoms, mates, nodes, cams)

def decode_positions(geom: SCGeom):
    pset = geom.props.get("POSITION", []) or geom.props.get("VERTEX", [])
    if not pset or pset[0] is None: return []
    p = pset[0]
    out = []
    s = p.scale / 32512.0
    es = p.elem_count * 2
    for i in range(0, len(p.data), es):
        x = be_i16(p.data, i) * s
        y = be_i16(p.data, i + 2) * s if p.elem_count > 1 else 0.0
        z = be_i16(p.data, i + 4) * s if p.elem_count > 2 else 0.0
        out.append((x, y, z))
    return out

def decode_texcoords(geom: SCGeom, set_idx: int):
    tset = geom.props.get("TEXCOORD", [])
    if not tset or set_idx >= len(tset) or tset[set_idx] is None: return []
    t = tset[set_idx]
    out = []
    s = t.scale / 32512.0
    es = t.elem_count * 2
    for i in range(0, len(t.data), es):
        u = be_i16(t.data, i) * s
        v = be_i16(t.data, i + 2) * s if t.elem_count > 1 else 0.0
        out.append((u, v))
    return out

def decode_normals(geom: SCGeom, set_idx: int = 0):
    nset = geom.props.get("NORMAL", [])
    if not nset or set_idx >= len(nset) or nset[set_idx] is None: return []
    n = nset[set_idx]
    out = []
    s = n.scale / 32512.0
    es = n.elem_count * 2
    for i in range(0, len(n.data), es):
        x = be_i16(n.data, i) * s
        y = be_i16(n.data, i + 2) * s if n.elem_count > 1 else 0.0
        z = be_i16(n.data, i + 4) * s if n.elem_count > 2 else 0.0
        out.append((x, y, z))
    return out
