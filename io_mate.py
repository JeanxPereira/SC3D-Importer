import os
import bpy
from .sc3d_core import SCFile

def _rgba_from_argb(argb: int):
    a = (argb >> 24) & 0xFF
    r = (argb >> 16) & 0xFF
    g = (argb >> 8) & 0xFF
    b = argb & 0xFF
    return (r/255.0, g/255.0, b/255.0, a/255.0)

def _ensure_image(path: str):
    if not path:
        return None
    if not os.path.isfile(path):
        return None
    img = bpy.data.images.get(os.path.basename(path))
    if img:
        return img
    try:
        return bpy.data.images.load(path)
    except:
        return None

def _find_input(node, *names):
    for n in names:
        if n in node.inputs:
            return node.inputs[n]
    return None

def _to_grayscale(nt, texnode):
    sep = nt.nodes.new("ShaderNodeSeparateRGB")
    sep.location = (texnode.location.x + 200, texnode.location.y - 20)
    nt.links.new(texnode.outputs["Color"], sep.inputs["Image"])
    comb = nt.nodes.new("ShaderNodeCombineRGB")
    comb.location = (sep.location.x + 200, sep.location.y)
    nt.links.new(sep.outputs["R"], comb.inputs["R"])
    nt.links.new(sep.outputs["R"], comb.inputs["G"])
    nt.links.new(sep.outputs["R"], comb.inputs["B"])
    return comb

def create_materials(sc: SCFile, base_dir: str) -> dict:
    out = {}
    for m in sc.mates:
        name = m.name or "Material"
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        outn = nt.nodes.new("ShaderNodeOutputMaterial")
        princ = nt.nodes.new("ShaderNodeBsdfPrincipled")
        outn.location = (500, 0)
        princ.location = (0, 0)
        nt.links.new(princ.outputs["BSDF"], outn.inputs["Surface"])
        base_col = (1.0, 1.0, 1.0, 1.0)
        if m.dif_col is not None:
            base_col = _rgba_from_argb(m.dif_col)
        elif m.amb_col is not None:
            base_col = _rgba_from_argb(m.amb_col)
        bcol_in = _find_input(princ, "Base Color")
        if bcol_in:
            bcol_in.default_value = base_col
        ein = _find_input(princ, "Emission")
        estr = _find_input(princ, "Emission Strength")
        if m.emi_col is not None and ein:
            ein.default_value = _rgba_from_argb(m.emi_col)
            if estr:
                estr.default_value = 1.0
        tex_color = None
        if m.dif_tex and m.dif_tex != ".":
            texp = os.path.join(base_dir, m.dif_tex)
            img = _ensure_image(texp)
            if img:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.location = (-300, 0)
                tex.image = img
                tex_color = tex
                nt.links.new(tex.outputs["Color"], princ.inputs.get("Base Color", bcol_in))
        if m.lm_diff:
            lmp = os.path.join(base_dir, m.lm_diff)
            img = _ensure_image(lmp)
            if img:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.location = (-300, -250)
                tex.image = img
                mix = nt.nodes.new("ShaderNodeMixRGB")
                mix.location = (-50, -150)
                mix.blend_type = 'MULTIPLY'
                mix.inputs["Fac"].default_value = 1.0
                bcin = princ.inputs.get("Base Color", bcol_in)
                if bcin:
                    nt.links.new(mix.outputs["Color"], bcin)
                    if tex_color:
                        nt.links.new(tex_color.outputs["Color"], mix.inputs[1])
                    else:
                        col_in = nt.nodes.new("ShaderNodeRGB")
                        col_in.location = (-300, -100)
                        col_in.outputs[0].default_value = base_col
                        nt.links.new(col_in.outputs[0], mix.inputs[1])
                    nt.links.new(tex.outputs["Color"], mix.inputs[2])
        alpha_name = getattr(m, "alpha_tex", None) or getattr(m, "alpha", None)
        if alpha_name and alpha_name != ".":
            ap = os.path.join(base_dir, alpha_name)
            img = _ensure_image(ap)
            if img and "Alpha" in princ.inputs:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.location = (-300, -500)
                tex.image = img
                nt.links.new(tex.outputs.get("Color", tex.outputs[0]), princ.inputs["Alpha"])
                mat.blend_method = 'CLIP'
                mat.shadow_method = 'CLIP'
                mat.alpha_threshold = 0.5
        if m.lm_spec:
            sp = os.path.join(base_dir, m.lm_spec)
            img = _ensure_image(sp)
            if img:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.location = (-300, -750)
                tex.image = img
                gray = _to_grayscale(nt, tex)
                if "Specular" in princ.inputs:
                    nt.links.new(gray.outputs["Image"], princ.inputs["Specular"])
        if m.emi_tex and m.emi_tex != ".":
            ep = os.path.join(base_dir, m.emi_tex)
            img = _ensure_image(ep)
            if img and ein:
                tex = nt.nodes.new("ShaderNodeTexImage")
                tex.location = (-300, -1000)
                tex.image = img
                nt.links.new(tex.outputs["Color"], ein)
                if estr:
                    estr.default_value = max(1.0, estr.default_value)
        out[name] = mat
    return out
