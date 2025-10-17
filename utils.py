from math import sqrt
from mathutils import Matrix, Vector

SCALE_DIV = 32512.0
UV_V_FLIP = True

def axis_pos(v):
    x, y, z = v
    return (x, -z, y)

def axis_normal(v):
    x, y, z = v
    nx, ny, nz = x, -z, y
    m = sqrt(nx*nx + ny*ny + nz*nz) or 1.0
    return (nx/m, ny/m, nz/m)

def axis_quat(q):
    x, y, z, w = q
    return (x, -z, y, w)

def uv_adjust(uv):
    u, v = uv
    return (u, 1.0 - v) if UV_V_FLIP else (u, v)

def m4_mul_v3(m, v):
    x, y, z = v
    x2 = m[0]*x + m[1]*y + m[2]*z + m[3]
    y2 = m[4]*x + m[5]*y + m[6]*z + m[7]
    z2 = m[8]*x + m[9]*y + m[10]*z + m[11]
    w  = m[12]*x + m[13]*y + m[14]*z + m[15]
    if w and w != 1.0:
        inv = 1.0 / w
        return (x2*inv, y2*inv, z2*inv)
    return (x2, y2, z2)

def safe_name(s):
    if s is None:
        return "unnamed"
    if isinstance(s, bytes):
        s = s.decode("utf-8", "surrogateescape")
    else:
        s = str(s).encode("utf-8", "surrogateescape").decode("utf-8", "surrogateescape")
    s = s.replace("\x00", "")
    s = "".join(ch if ch.isprintable() else "_" for ch in s)
    return s or "unnamed"

def _m_from_list_rowmajor(m16):
    return Matrix((
        (m16[0],  m16[1],  m16[2],  m16[3]),
        (m16[4],  m16[5],  m16[6],  m16[7]),
        (m16[8],  m16[9],  m16[10], m16[11]),
        (m16[12], m16[13], m16[14], m16[15]),
    ))

def axis_change_matrix():
    return Matrix((
        (1.0, 0.0,  0.0, 0.0),
        (0.0, 0.0, -1.0, 0.0),
        (0.0, 1.0,  0.0, 0.0),
        (0.0, 0.0,  0.0, 1.0),
    ))

def convert_m4_sc_to_blender(M_sc: Matrix) -> Matrix:
    C = axis_change_matrix()
    return C @ M_sc @ C.inverted()
